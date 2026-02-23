"""
scrape_line.py — Scrape LINE OpenChat and Thai casino websites for contacts.

Phase 1: LINE OpenChat search (Playwright)
Phase 2: Thai casino site scraping (Playwright)

Output: .tmp/line_raw.json
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all

OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'line_raw.json'
REQUEST_DELAY = 2.0

LINE_KEYWORDS = [
    "ufabet", "gclub", "sa gaming", "พนัน", "เดิมพัน",
    "บอลออนไลน์", "สมัครรับโบนัส", "เครดิตฟรี",
]

CASINO_SITES = [
    {'url': 'https://www.ufabet.com/th/',         'name': 'ufabet'},
    {'url': 'https://gclub.casino/th/',           'name': 'gclub'},
    {'url': 'https://www.betflix99.com/',         'name': 'betflix99'},
    {'url': 'https://www.vegus168.com/',          'name': 'vegus168'},
    {'url': 'https://lsm99.com/',                 'name': 'lsm99'},
    {'url': 'https://www.ambbet.net/',            'name': 'ambbet'},
    {'url': 'https://www.pgslot.net/contact/',    'name': 'pgslot'},
    {'url': 'https://www.joker123.net/',          'name': 'joker123'},
    {'url': 'https://www.w88thailand.com/th/',    'name': 'w88'},
    {'url': 'https://www.dafabet.com/th/contact-us', 'name': 'dafabet'},
    {'url': 'https://www.777ww.com/th/',          'name': '777ww'},
    {'url': 'https://www.gclub.co/',              'name': 'gclub.co'},
    {'url': 'https://thaicasinosonline.net/',     'name': 'thaicasinosonline'},
    {'url': 'https://thaisaim.co/contact/',       'name': 'thaisaim'},
    {'url': 'https://betflixwin666.com/',         'name': 'betflixwin666'},
]


def scrape_line_openchat(results: list):
    print("\nPhase 1: LINE OpenChat...")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  [Skip] playwright not installed")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for keyword in LINE_KEYWORDS:
            print(f"  Keyword: '{keyword}'")
            try:
                page.goto('https://openchat.line.me/th', timeout=20000)
                page.wait_for_timeout(2000)
                page.evaluate("document.querySelector('.button_search').click()")
                page.wait_for_timeout(1000)
                page.fill('input[type=search]', keyword)
                page.keyboard.press('Enter')
                page.wait_for_timeout(4000)

                body_text = page.locator('body').inner_text()
                if 'ไม่พบรายการ' in body_text:
                    print(f"    [Blocked] No results")
                    continue

                cards = page.query_selector_all('.list_link')
                print(f"    {len(cards)} chats found")
                for card in cards:
                    text = card.inner_text()
                    if not text.strip():
                        continue
                    contact = extract_all(text, source_url='https://openchat.line.me/th',
                                         platform='line_openchat')
                    if contact['emails'] or contact['phones'] or contact['line_ids']:
                        contact['keyword'] = keyword
                        results.append(contact)

                contact = extract_all(body_text, source_url='https://openchat.line.me/th',
                                      platform='line_openchat')
                if contact['emails'] or contact['phones'] or contact['line_ids']:
                    contact['keyword'] = keyword
                    results.append(contact)

            except Exception as e:
                print(f"    [Error] {e}")

        browser.close()
    print(f"  LINE OpenChat done. {len(results)} records.")


def scrape_casino_sites(results: list):
    print("\nPhase 2: Casino websites...")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  [Skip] playwright not installed")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_extra_http_headers({'Accept-Language': 'th-TH,th;q=0.9,en-US;q=0.8'})

        for site in CASINO_SITES:
            print(f"\n  [{site['name']}] {site['url']}")
            try:
                page.goto(site['url'], timeout=25000, wait_until='domcontentloaded')
                page.wait_for_timeout(2500)
                body_text = page.locator('body').inner_text()
                page_title = page.title()

                try:
                    line_hrefs = page.eval_on_selector_all(
                        'a[href*="line.me"], a[href*="line.naver"]',
                        'els => els.map(e => e.href)'
                    )
                except Exception:
                    line_hrefs = []

                wa_hrefs = []
                try:
                    wa_hrefs = page.eval_on_selector_all(
                        'a[href*="wa.me"], a[href*="api.whatsapp.com"]',
                        'els => els.map(e => e.href)'
                    )
                except Exception:
                    pass

                combined = body_text + ' ' + ' '.join(line_hrefs) + ' ' + ' '.join(wa_hrefs)
                contact = extract_all(combined, source_url=site['url'],
                                      platform='line_casino_site', page_title=page_title)
                if contact['emails'] or contact['phones'] or contact['line_ids'] or contact['whatsapp_numbers']:
                    contact['site_name'] = site['name']
                    results.append(contact)
                    print(f"    Phones: {len(contact['phones'])}, LINE: {len(contact['line_ids'])}, "
                          f"WA: {len(contact['whatsapp_numbers'])}, Email: {len(contact['emails'])}")
                else:
                    print("    No contacts")

            except Exception as e:
                print(f"    [Error] {site['name']}: {e}")
            time.sleep(REQUEST_DELAY)

        browser.close()
    print(f"\n  Casino sites done. {len(results)} records total.")


def main():
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    results = []
    print("=== LINE Scraper ===")
    print(f"LINE keywords: {len(LINE_KEYWORDS)} | Casino sites: {len(CASINO_SITES)}\n")
    scrape_line_openchat(results)
    scrape_casino_sites(results)
    print(f"\nSaving {len(results)} records to {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    main()
