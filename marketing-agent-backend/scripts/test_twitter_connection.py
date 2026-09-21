"""Manual connection/auth check for the X (Twitter) integration.

Run from marketing-agent-backend/, with the venv active:

    python -m scripts.test_twitter_connection

Checks whichever credential set(s) are set in .env (see .env.example):
  - X_BEARER_TOKEN                                          -> read access
  - X_API_KEY / X_API_SECRET / X_ACCESS_TOKEN / X_ACCESS_TOKEN_SECRET -> write access
Either side can be configured independently; this reports both without
crashing if only one is set, and never prints a credential value.
"""
import asyncio
import logging
import sys

from app.integrations import twitter_client


async def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    report = await twitter_client.verify_connection()

    all_ok = True
    for side, result in report.items():
        status = "OK" if result["ok"] else "FAILED"
        if not result["ok"]:
            all_ok = False
        print(f"[{status}] {side}: {result['detail']}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
