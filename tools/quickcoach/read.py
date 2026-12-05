"""Collect raw page text from the QuickCoach client link with headless Chromium.

Read-only: the only things ever clicked are "Completed Plans" (expands a list)
and "Open plan: ..." buttons (navigation). Everything else is off limits.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Page

OPEN_PLAN = re.compile(r"^Open plan: ")
PLAN_LOADED = re.compile(r"^(Back to home|Skip plan)$")
EXERCISE_LOADED = re.compile(r"^(Last:|Result:)")


async def _click(page: "Page", name: str) -> None:
    if name != "Completed Plans" and not name.startswith("Open plan: "):
        raise RuntimeError(f"refusing to click {name!r}")  # read-only guard
    await page.get_by_role("button", name=name, exact=True).first.click()


async def _open_home(page: "Page", url: str) -> None:
    await page.goto(url)
    await page.get_by_role("button", name=OPEN_PLAN).first.wait_for(timeout=20_000)
    if await page.get_by_role("button", name="Completed Plans").count():
        await _click(page, "Completed Plans")
        await page.wait_for_timeout(500)


async def read_raw(url: str) -> dict:
    from playwright.async_api import async_playwright  # only needed for real reads

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--disable-dev-shm-usage"])
        try:
            page = await browser.new_page()
            await _open_home(page, url)
            home = await page.locator("body").inner_text()
            labels = await page.get_by_role("button", name=OPEN_PLAN).evaluate_all(
                "els => els.map(e => e.getAttribute('aria-label'))")

            plans = {}
            for label in labels:
                await _open_home(page, url)
                await _click(page, label)
                await page.wait_for_url("**/plan/**")
                await page.get_by_text(PLAN_LOADED).first.wait_for(timeout=15_000)
                # The shell renders before the data arrives (title shows "Plan", no
                # exercises). Wait for real exercise content.
                try:
                    await page.get_by_text(EXERCISE_LOADED).first.wait_for(timeout=15_000)
                except Exception:
                    pass  # plan may genuinely have no exercises; looks_broken() decides
                plan_id = page.url.rstrip("/").rsplit("/", 1)[-1]
                plans[plan_id] = await page.locator("body").inner_text()
        finally:
            await browser.close()

    return {"taken_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), "home": home, "plans": plans}
