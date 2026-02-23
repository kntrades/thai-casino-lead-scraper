"""
scrape_facebook.py — Scrape public Thai casino/sports Facebook Pages.

Playwright browser automation on PUBLIC pages only — no login required.
Extracts: phone, email, LINE ID, name (from page title).

Output: .tmp/facebook_raw.json
"""

import asyncio
import json
import os
import random
import sys
from pathlib import Path

from dotenv import load_dotenv
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all

load_dotenv()

HEADLESS       = os.getenv('FACEBOOK_HEADLESS', 'false').lower() == 'true'
REQUEST_DELAY  = float(os.getenv('FACEBOOK_REQUEST_DELAY', '5.0'))
OUTPUT_FILE    = Path(__file__).parent.parent / '.tmp' / 'facebook_raw.json'

# Public Thai casino/sports Facebook pages (add more as discovered)
SEED_PAGES = [
    "https://www.facebook.com/thaisportofficial/about",
    "https://www.facebook.com/TrueVisionsSport/about",
    "https://www.facebook.com/UfabetOfficial/about",
    "https://www.facebook.com/GclubCasino/about",
    "https://www.facebook.com/Betflix.official/about",
]

VIEWPORT = {"width": 1280, "height": 800}

ABOUT_SELECTORS = [
    'div[data-key="tab_about"]',
    'div[data-pagelet="ProfileAboutRootTile"]',
    'div[data-pagelet="ProfileAppSection_0"]',
    'div.__fb-light-mode',
]

POST_SELECTORS = [
    'div[data-pagelet^="FeedUnit_"]',
    'div[role="article"]',
]


async def random_delay():
    delay = max(2.0, REQUEST_DELAY + random.uniform(-1.0, 2.0))
    await asyncio.sleep(delay)


async def extract_page_text(page, selectors: list[str]) -> str:
    for sel in selectors:
        try:
            el = page.locator(sel).first
            if await el.count() > 0:
                return await el.inner_text()
        except Exception:
            continue
    try:
        return await page.locator('body').inner_text()
    except Exception:
        return ''


async def scrape_page(browser, page_url: str, results: list):
    print(f"\n  Scraping: {page_url}")
    context = await browser.new_context(
        viewport=VIEWPORT,
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
        locale='th-TH',
    )
    page = await context.new_page()

    try:
        await page.goto(page_url, wait_until='domcontentloaded', timeout=30000)
        await random_delay()

        page_title = await page.title()
        about_text = await extract_page_text(page, ABOUT_SELECTORS)
        if about_text:
            contact = extract_all(about_text, source_url=page_url,
                                  platform='facebook', page_title=page_title)
            if contact['emails'] or contact['phones'] or contact['line_ids']:
                contact['content_type'] = 'page_about'
                results.append(contact)
                print(f"    About: {len(contact['phones'])} phones, "
                      f"{len(contact['emails'])} emails, name={contact.get('name')}")

        posts_url = page_url.replace('/about', '')
        if posts_url != page_url:
            await page.goto(posts_url, wait_until='domcontentloaded', timeout=30000)
            await random_delay()
            await page.evaluate("window.scrollBy(0, 1500)")
            await asyncio.sleep(2)

        for sel in POST_SELECTORS:
            try:
                elements = await page.locator(sel).all()
                for el in elements[:10]:
                    text = await el.inner_text()
                    if text:
                        contact = extract_all(text, source_url=posts_url, platform='facebook')
                        if contact['emails'] or contact['phones'] or contact['line_ids']:
                            contact['content_type'] = 'post'
                            results.append(contact)
                if elements:
                    break
            except Exception:
                continue

    except PlaywrightTimeout:
        print("    [Timeout]")
    except Exception as e:
        print(f"    [Error] {e}")
    finally:
        await context.close()


async def main():
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    results = []

    print("=== Facebook Scraper ===")
    print(f"Mode: {'headless' if HEADLESS else 'visible'} | Pages: {len(SEED_PAGES)}\n")

    if not SEED_PAGES:
        print("No SEED_PAGES configured.")
        return

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=HEADLESS, slow_mo=500)
        for page_url in SEED_PAGES:
            await scrape_page(browser, page_url, results)
            await random_delay()
        await browser.close()

    print(f"\nSaving {len(results)} records to {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    asyncio.run(main())
