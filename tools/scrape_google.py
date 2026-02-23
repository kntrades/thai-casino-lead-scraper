"""
scrape_google.py — Discover Thai casino leads via Firecrawl search + scrape.

Phase 1: Firecrawl search API with Thai casino/sports queries.
Phase 2: Firecrawl scrape each result URL for contacts.

Output: .tmp/google_raw.json

Config (.env):
  FIRECRAWL_API_KEY          — required
  GOOGLE_RESULTS_PER_QUERY   — results per query (default: 8)
  GOOGLE_SCRAPE_DELAY        — seconds between scrapes (default: 2.0)
  GOOGLE_MAX_URLS            — cap on total URLs to scrape (default: 80)
"""

import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all

load_dotenv()

FIRECRAWL_API_KEY   = os.getenv('FIRECRAWL_API_KEY', '')
RESULTS_PER_QUERY   = int(os.getenv('GOOGLE_RESULTS_PER_QUERY', '8'))
SCRAPE_DELAY        = float(os.getenv('GOOGLE_SCRAPE_DELAY', '2.0'))
MAX_URLS            = int(os.getenv('GOOGLE_MAX_URLS', '80'))

OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'google_raw.json'

SEARCH_QUERIES = [
    "thai casino online ติดต่อ line id โทร",
    "thai slot online สมัคร line เบอร์",
    "บาคาร่าออนไลน์ สมัคร line เบอร์",
    "คาสิโน ฝากถอน line @ ติดต่อ",
    "แทงบอล online เอเย่นต์ line ติดต่อ",
    "ufabet line id ติดต่อ เบอร์โทร",
    "gclub casino ติดต่อ line สมัคร",
    "pgslot joker เครดิตฟรี line โทร",
    "รับสมัครเอเย่นต์ casino line",
    "เว็บพนัน thai ติดต่อ line เบอร์",
    "thai sports betting line id contact",
    "thai gambling agent contact line phone",
]

SKIP_DOMAINS = {
    'facebook.com', 'youtube.com', 'instagram.com', 'twitter.com', 'tiktok.com',
    'wikipedia.org', 'google.com', 'line.me', 'reddit.com', 'pantip.com',
}

GAMBLING_KEYWORDS = [
    'casino', 'คาสิโน', 'slot', 'สล็อต', 'baccarat', 'บาคาร่า',
    'ufabet', 'gclub', 'bet', 'พนัน', 'gambling', 'แทงบอล',
    'pgslot', 'joker', 'เครดิตฟรี', 'สมัคร', 'ฝากถอน',
]


def get_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().replace('www.', '', 1)
    except Exception:
        return ''


def should_skip(url: str) -> bool:
    domain = get_domain(url)
    return any(s in domain for s in SKIP_DOMAINS)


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

    print("=== Google/Firecrawl Search Scraper ===")
    print(f"Queries: {len(SEARCH_QUERIES)} | Results/query: {RESULTS_PER_QUERY} | "
          f"Delay: {SCRAPE_DELAY}s | Max URLs: {MAX_URLS}\n")

    # Phase 1: Search
    print("Phase 1: Firecrawl search...")
    seen_urls: set[str] = set()
    url_queue: list[dict] = []

    for query in SEARCH_QUERIES:
        print(f"  Searching: \"{query}\"")
        try:
            results = app.search(query, limit=RESULTS_PER_QUERY)
            items = results if isinstance(results, list) else results.get('data', [])
            count = 0
            for item in items:
                url = item.get('url') or item.get('link', '')
                if not url or should_skip(url):
                    continue
                if url not in seen_urls:
                    seen_urls.add(url)
                    url_queue.append({
                        'url': url,
                        'title': item.get('title', ''),
                        'query': query,
                    })
                    count += 1
            print(f"    {len(items)} results → {count} new URLs")
        except Exception as e:
            print(f"    [Error] {e}")
        time.sleep(1.0)

    if len(url_queue) > MAX_URLS:
        print(f"\nCapping at {MAX_URLS} URLs (found {len(url_queue)})")
        url_queue = url_queue[:MAX_URLS]
    else:
        print(f"\nTotal URLs to scrape: {len(url_queue)}")

    # Phase 2: Scrape each URL
    print("\nPhase 2: Firecrawl scraping...")
    records = []
    total = len(url_queue)

    for i, entry in enumerate(url_queue, 1):
        url = entry['url']
        print(f"\n  [{i}/{total}] {url}")
        time.sleep(SCRAPE_DELAY)

        try:
            result = app.scrape_url(url, formats=['markdown'])
            if hasattr(result, '__dict__'):
                result = result.__dict__
            markdown = result.get('markdown', '') or result.get('content', '') or ''
            page_title = (result.get('metadata', {}) or {}).get('title', '') or entry.get('title', '')

            if not markdown.strip():
                print("  [Empty]")
                continue

            text_lower = markdown.lower()
            if not any(kw in text_lower for kw in GAMBLING_KEYWORDS):
                print("  [Skip] No gambling keywords")
                continue

            contact = extract_all(markdown, source_url=url, platform='google',
                                  page_title=page_title)
            contact['search_query'] = entry.get('query', '')

            n = len(contact['phones']) + len(contact['line_ids']) + len(contact['emails'])
            if not n:
                print("  [No contacts]")
                continue

            print(f"  Found: {len(contact['phones'])} phones, {len(contact['line_ids'])} LINE, "
                  f"{len(contact['emails'])} emails, name={contact.get('name')}")
            records.append(contact)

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
