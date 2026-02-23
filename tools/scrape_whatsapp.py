"""
scrape_whatsapp.py — Find WhatsApp contact numbers from Thai casino websites.

Strategy: Find wa.me and api.whatsapp.com links embedded in Thai casino
site content. Phone numbers are extracted directly from the URLs.

Also uses Firecrawl search to discover pages mentioning WhatsApp + Thai casino.

Output: .tmp/whatsapp_raw.json
"""

import json
import os
import re
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all, extract_whatsapp_numbers

load_dotenv()

FIRECRAWL_API_KEY = os.getenv('FIRECRAWL_API_KEY', '')
OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'whatsapp_raw.json'

# Search for pages containing WhatsApp links + Thai casino content
SEARCH_QUERIES = [
    "thai casino wa.me whatsapp line ติดต่อ",
    "ufabet gclub whatsapp wa.me contact",
    "thai slot casino whatsapp number line",
    "เว็บพนัน whatsapp wa.me ติดต่อ",
    "casino thai wa.me 66 contact",
]

# Seed sites to scrape for wa.me links
SEED_SITES = [
    'https://www.gclub.co/',
    'https://thaicasinosonline.net/',
    'https://thaisaim.co/contact/',
    'https://betflixwin666.com/',
    'https://www.dafabet.com/th/contact-us',
    'https://www.ambbet.net/',
    'https://lsm99.com/',
]

GAMBLING_KEYWORDS = [
    'casino', 'คาสิโน', 'slot', 'สล็อต', 'bet', 'พนัน',
    'gclub', 'ufabet', 'pgslot', 'joker',
]

WA_LINK_RE = re.compile(
    r'(?:wa\.me|api\.whatsapp\.com/send[?]phone=)[/]?(\d{7,15})',
    re.IGNORECASE
)


def normalize_wa_phone(digits: str) -> str:
    if digits.startswith('66') and len(digits) >= 11:
        return f'+{digits}'
    if digits.startswith('0') and len(digits) >= 9:
        return f'+66{digits[1:]}'
    return f'+{digits}'


def scrape_with_playwright(url: str) -> tuple[str, list[str]]:
    """Scrape a page with Playwright, return (body_text, wa_hrefs)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return '', []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_extra_http_headers({'Accept-Language': 'th-TH,th;q=0.9'})
        try:
            page.goto(url, timeout=20000, wait_until='domcontentloaded')
            body = page.locator('body').inner_text()
            hrefs = page.eval_on_selector_all(
                'a[href*="wa.me"], a[href*="api.whatsapp.com"]',
                'els => els.map(e => e.href)'
            )
        except Exception:
            body, hrefs = '', []
        finally:
            browser.close()
    return body, hrefs


def main():
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    records = []
    seen_phones: set[str] = set()

    print("=== WhatsApp Scraper ===\n")

    # Phase 1: Firecrawl search for wa.me pages
    if FIRECRAWL_API_KEY:
        try:
            from firecrawl import FirecrawlApp
            app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)

            print("Phase 1: Firecrawl search for WhatsApp links...")
            for query in SEARCH_QUERIES:
                print(f"  Searching: \"{query}\"")
                time.sleep(1.0)
                try:
                    results = app.search(query, limit=8)
                    items = results if isinstance(results, list) else results.get('data', [])
                    for item in items:
                        url = item.get('url', '')
                        snippet = item.get('description', '') + ' ' + item.get('title', '')
                        wa_nums = extract_whatsapp_numbers(snippet + ' ' + url)
                        for num in wa_nums:
                            if num not in seen_phones:
                                seen_phones.add(num)
                                records.append({
                                    'name': None,
                                    'phones': [{'raw': num, 'normalized': num}],
                                    'whatsapp_numbers': [num],
                                    'emails': [],
                                    'line_ids': [],
                                    'wechat_ids': [],
                                    'source_url': url,
                                    'profile_url': url,
                                    'source_platform': 'whatsapp',
                                    'search_query': query,
                                })
                except Exception as e:
                    print(f"    [Error] {e}")
        except ImportError:
            print("  [Skip] firecrawl-py not installed")
    else:
        print("Phase 1: Skipped (FIRECRAWL_API_KEY not set)\n")

    # Phase 2: Playwright scrape seed sites for wa.me links
    print("\nPhase 2: Playwright scraping seed sites for WhatsApp links...")
    for url in SEED_SITES:
        print(f"  {url}")
        body, hrefs = scrape_with_playwright(url)
        combined = body + ' ' + ' '.join(hrefs)
        wa_nums = extract_whatsapp_numbers(combined)

        for num in wa_nums:
            if num not in seen_phones:
                seen_phones.add(num)
                # Also extract other contacts from the same page
                contact = extract_all(combined, source_url=url, platform='whatsapp')
                contact['whatsapp_numbers'] = [num]
                records.append(contact)
                print(f"    Found WhatsApp: {num}")

        time.sleep(2.0)

    print(f"\nSaving {len(records)} records → {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    main()
