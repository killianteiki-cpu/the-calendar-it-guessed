"""Send a week of buyer conversations through one version of the agent, as production traces.

    python -m production.simulate v1 --rounds 3

Each message is its own trace with a session and a buyer id, tagged with the
agent's version. This is what a detector reads. It prints nothing about right
or wrong on purpose: in production nobody tells you.
"""

from __future__ import annotations

import argparse
import uuid

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

import traceroot
from traceroot import Integration

traceroot.initialize(integrations=[Integration.PYDANTIC_AI])

from booking.run import VERSIONS, run_turn  # noqa: E402
from evals.dataset_cases import CASES  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", choices=VERSIONS)
    parser.add_argument("--rounds", type=int, default=1, help="how many times to send the fourteen messages")
    args = parser.parse_args()
    sent = 0
    try:
        for _ in range(args.rounds):
            for case_id, message, _why in CASES:
                run_turn({"message": message, "version": args.version, "session_id": f"chat-{uuid.uuid4().hex[:10]}", "buyer": f"buyer-{case_id}"})
                sent += 1
                print(f"sent {sent}: {message}")
    finally:
        traceroot.shutdown()
    print(f"\n{sent} traces sent as booking-agent {args.version}. Open your project's Traces page.")


if __name__ == "__main__":
    main()
