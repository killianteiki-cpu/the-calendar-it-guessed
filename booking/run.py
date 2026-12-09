"""run_turn: one buyer message in, one reply out, with what the eval needs to score it.

Import this module only after traceroot.initialize(), so pydantic-ai is instrumented.
"""

from __future__ import annotations

from traceroot import observe, update_current_trace

from . import agent_v1, agent_v2, guard

VERSIONS = ("v1", "v2")


def _tools_called(result) -> list[str]:
    """Tool names in call order. Duck-typed against pydantic-ai's message parts."""
    names: list[str] = []
    for message in result.all_messages():
        for part in getattr(message, "parts", []):
            if getattr(part, "part_kind", "") == "tool-call" and getattr(part, "tool_name", None):
                names.append(part.tool_name)
    return names


@observe(name="booking_turn", type="agent")
def run_turn(input: dict) -> dict:
    """input:  {"message": str, "version": "v1" | "v2", "session_id"?: str, "buyer"?: str}
    output: {"reply": str, "tools_used": [str], "guard": "not_run" | "passed" | "rewritten" | "fallback"}
    """
    version = input.get("version", "v2")
    update_current_trace(
        session_id=input.get("session_id"),
        user_id=input.get("buyer"),
        tags=["booking-agent", version],
        metadata={"agent_version": version},
    )

    if version == "v1":
        result = agent_v1.agent.run_sync(input["message"])
        return {"reply": str(result.output), "tools_used": _tools_called(result), "guard": "not_run"}

    log: list = []
    token = agent_v2.returned.set(log)
    try:
        result = agent_v2.agent.run_sync(input["message"])
        reply, outcome = str(result.output), "passed"
        verdict = guard.check(reply, log)
        if not verdict.ok:
            # One retry with the reason. The model sees why its draft was held.
            result = agent_v2.agent.run_sync(verdict.as_correction(), message_history=result.all_messages())
            reply, outcome = str(result.output), "rewritten"
            if not guard.check(reply, log).ok:
                reply, outcome = guard.safe_reply(log), "fallback"
        return {"reply": reply, "tools_used": _tools_called(result), "guard": outcome}
    finally:
        agent_v2.returned.reset(token)
