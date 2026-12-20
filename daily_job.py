"""Headless daily runner for Windows Task Scheduler.

Can be executed automatically by Windows every morning without opening a browser:
    .venv\\Scripts\\python.exe daily_job.py
"""

from __future__ import annotations

import asyncio

import database as db
from pipeline import run_full_daily_pipeline


async def main() -> None:
    db.init_db()
    result = await run_full_daily_pipeline(mark_today=True)
    print(result.get("message", "Done"))


if __name__ == "__main__":
    asyncio.run(main())
