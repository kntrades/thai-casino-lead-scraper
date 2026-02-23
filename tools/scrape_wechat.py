"""
scrape_wechat.py — Find WeChat IDs in Thai casino website content.

Searches Thai casino sites for WeChat ID mentions using regex patterns.
WeChat is rare in Thai casino context — expect low yield.

Output: .tmp/wechat_raw.json
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all

OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'wechat_raw.json'

# Sites to check for WeChat ID mentions
SEED_SITES = [
    'https://www.gclub.co/',
    'https://thaicasinosonline.net/',
    'https://thaisaim.co/contact/',
    'https://www.ambbet.net/',
    'https://lsm99.com/',
    'https://www.vegus168.com/',
    'https://www.dafabet.com/th/contact-us',
    'https://betflixwin666.com/',
    'https://www.joker123.net/',
    'https://www.w88thailand.com/th/',
]


def scrape_site(url: str) -> tuple[str, str]:
    """Scrape a site with Playwright. Returns (body_text, page_title)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return '', ''

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_extra_http_headers({'Accept-Language': 'th-TH,th;q=0.9'})
        try:
            page.goto(url, timeout=20000, wait_until='domcontentloaded')
            body = page.locator('body').inner_text()
            title = page.title()
        except Exception:
            body, title = '', ''
        finally:
            browser.close()
    return body, title


def main():
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    records = []

    print("=== WeChat Scraper ===")
    print(f"Sites to scan: {len(SEED_SITES)}\n")
    print("Note: WeChat is rare in Thai casino context — low yield expected.\n")

    for url in SEED_SITES:
        print(f"  {url}")
        body, title = scrape_site(url)
        if not body:
            print("    [Empty/Error]")
            time.sleep(2.0)
            continue

        contact = extract_all(body, source_url=url, platform='wechat', page_title=title)

        if contact['wechat_ids']:
            print(f"    WeChat IDs found: {contact['wechat_ids']}")
            records.append(contact)
        else:
            print("    No WeChat IDs found")

        time.sleep(2.0)

    print(f"\nSaving {len(records)} records → {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"Done. (WeChat yield: {sum(len(r.get('wechat_ids', [])) for r in records)} IDs)")


if __name__ == '__main__':
    main()
