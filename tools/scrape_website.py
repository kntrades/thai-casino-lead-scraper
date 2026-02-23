"""
scrape_website.py — Crawl curated Thai gambling domains with Firecrawl.

Uses Firecrawl's crawl API to deeply scrape contact and about pages
of known Thai casino/sports betting sites.

Output: .tmp/website_raw.json
"""

import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all

load_dotenv()

FIRECRAWL_API_KEY = os.getenv('FIRECRAWL_API_KEY', '')
OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'website_raw.json'

# Curated Thai gambling seed domains — high-value known sites
SEED_SITES = [
    {'url': 'https://www.gclub.co',              'name': 'gclub.co'},
    {'url': 'https://thaicasinosonline.net',      'name': 'thaicasinosonline'},
    {'url': 'https://thaisaim.co',               'name': 'thaisaim'},
    {'url': 'https://betflixwin666.com',          'name': 'betflixwin666'},
    {'url': 'https://ufa.us.org',                'name': 'ufa.us.org'},
    {'url': 'https://www.dafabet.com/th',        'name': 'dafabet'},
    {'url': 'https://www.joker123.net',          'name': 'joker123'},
    {'url': 'https://www.ambbet.net',            'name': 'ambbet'},
    {'url': 'https://www.vegus168.com',          'name': 'vegus168'},
    {'url': 'https://lsm99.com',                 'name': 'lsm99'},
    {'url': 'https://www.pgslot.net',            'name': 'pgslot'},
    {'url': 'https://www.w88thailand.com/th',    'name': 'w88'},
]

GAMBLING_KEYWORDS = [
    'casino', 'คาสิโน', 'slot', 'สล็อต', 'baccarat', 'บาคาร่า',
    'ufabet', 'gclub', 'bet', 'พนัน', 'gambling', 'แทงบอล',
    'pgslot', 'joker', 'เครดิตฟรี', 'สมัคร',
]


def main():
    if not FIRECRAWL_API_KEY:
        print("ERROR: FIRECRAWL_API_KEY not set in .env")
        sys.exit(1)

    try:
        from firecrawl import FirecrawlApp
    except ImportError:
        print("ERROR: firecrawl-py not installed. Run: pip install firecrawl-py")
        sys.exit(1)

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)
    records = []

    print("=== Website Firecrawl Scraper ===")
    print(f"Sites: {len(SEED_SITES)}\n")

    for site in SEED_SITES:
        print(f"\n[{site['name']}] {site['url']}")
        time.sleep(2.0)
        try:
            # Try crawl (up to 5 pages: homepage + contact + about)
            result = app.crawl_url(
                site['url'],
                limit=5,
                allow_backward_links=False,
                scrape_options={'formats': ['markdown']},
            )
            if hasattr(result, '__dict__'):
                result = result.__dict__

            pages = result.get('data', []) or []
            if not pages:
                # Fallback: single scrape
                sr = app.scrape_url(site['url'], formats=['markdown'])
                if hasattr(sr, '__dict__'):
                    sr = sr.__dict__
                pages = [sr]

            print(f"  {len(pages)} pages crawled")
            for page in pages:
                markdown = page.get('markdown', '') or page.get('content', '') or ''
                page_url = page.get('url', site['url'])
                meta = page.get('metadata', {}) or {}
                page_title = meta.get('title', '') or site['name']

                if not markdown.strip():
                    continue
                text_lower = markdown.lower()
                if not any(kw in text_lower for kw in GAMBLING_KEYWORDS):
                    continue

                contact = extract_all(markdown, source_url=page_url,
                                      platform='website', page_title=page_title)
                n = (len(contact['phones']) + len(contact['line_ids']) +
                     len(contact['emails']) + len(contact['whatsapp_numbers']))
                if not n:
                    continue

                contact['site_name'] = site['name']
                records.append(contact)
                print(f"    {page_url} → phones:{len(contact['phones'])}, "
                      f"LINE:{len(contact['line_ids'])}, WA:{len(contact['whatsapp_numbers'])}, "
                      f"email:{len(contact['emails'])}")

        except Exception as e:
            err = str(e)
            if '401' in err or '403' in err:
                print(f"  [Auth error] {err[:60]} — check FIRECRAWL_API_KEY")
                break
            print(f"  [Error] {err[:80]}")

    print(f"\nSaving {len(records)} records → {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    main()
