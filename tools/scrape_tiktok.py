"""
scrape_tiktok.py — Find Thai casino TikTok profiles and extract contact info.

Phase 1: DDG search for TikTok profiles with Thai casino keywords.
Phase 2: Firecrawl scrape each tiktok.com/@username profile bio.

Extracts: display name, phone, email, LINE ID from bios.

Output: .tmp/tiktok_raw.json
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

FIRECRAWL_API_KEY = os.getenv('FIRECRAWL_API_KEY', '')
OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'tiktok_raw.json'

SEARCH_QUERIES = [
    "tiktok thai casino สล็อต site:tiktok.com",
    "tiktok ufabet gclub site:tiktok.com",
    "tiktok คาสิโนออนไลน์ line id site:tiktok.com",
    "tiktok thai slot บาคาร่า site:tiktok.com",
    "tiktok เดิมพัน ติดต่อ line site:tiktok.com",
    "site:tiktok.com thai casino affiliate line",
    "site:tiktok.com สล็อต เครดิตฟรี ติดต่อ",
]

GAMBLING_KEYWORDS = [
    'casino', 'คาสิโน', 'slot', 'สล็อต', 'baccarat', 'บาคาร่า',
    'ufabet', 'gclub', 'bet', 'พนัน', 'gambling', 'pgslot', 'joker',
]

MAX_PROFILES = 40


def get_tiktok_profiles_ddg(queries: list[str]) -> list[dict]:
    """Search DDG for TikTok profile URLs."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            print("ERROR: ddgs not installed. Run: pip install ddgs")
            return []

    seen: set[str] = set()
    profiles: list[dict] = []

    for query in queries:
        print(f"  DDG: \"{query}\"")
        try:
            time.sleep(3.0)
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=8))
        except Exception as e:
            print(f"    [Error] {e}")
            continue

        count = 0
        for r in results:
            url = r.get('href', '')
            if 'tiktok.com/@' not in url:
                continue
            # Normalize to profile page (strip video paths)
            try:
                parsed = urlparse(url)
                parts = parsed.path.split('/')
                username_part = next((p for p in parts if p.startswith('@')), None)
                if not username_part:
                    continue
                profile_url = f"https://www.tiktok.com/{username_part}"
            except Exception:
                profile_url = url

            if profile_url not in seen:
                seen.add(profile_url)
                profiles.append({
                    'url': profile_url,
                    'title': r.get('title', ''),
                    'query': query,
                })
                count += 1

        print(f"    {len(results)} results → {count} TikTok profiles")

    return profiles


def scrape_profiles_firecrawl(profiles: list[dict]) -> list[dict]:
    """Firecrawl scrape each TikTok profile bio."""
    if not FIRECRAWL_API_KEY:
        print("\n[Skip] FIRECRAWL_API_KEY not set — cannot scrape TikTok profiles")
        return []

    try:
        from firecrawl import FirecrawlApp
    except ImportError:
        print("ERROR: firecrawl-py not installed")
        return []

    app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)
    records = []
    total = len(profiles)

    print(f"\nPhase 2: Firecrawl scraping {total} TikTok profiles...")
    for i, entry in enumerate(profiles, 1):
        url = entry['url']
        print(f"\n  [{i}/{total}] {url}")
        time.sleep(2.0)
        try:
            result = app.scrape_url(url, formats=['markdown'])
            if hasattr(result, '__dict__'):
                result = result.__dict__

            markdown = result.get('markdown', '') or result.get('content', '') or ''
            meta = result.get('metadata', {}) or {}
            page_title = meta.get('title', '') or meta.get('og:title', '') or entry.get('title', '')

            if not markdown.strip():
                print("  [Empty]")
                continue

            text_lower = markdown.lower()
            if not any(kw in text_lower for kw in GAMBLING_KEYWORDS):
                print("  [Skip] No gambling keywords")
                continue

            contact = extract_all(markdown, source_url=url, platform='tiktok',
                                  page_title=page_title)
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
                print(f"  [Auth error] — check FIRECRAWL_API_KEY")
                break
            print(f"  [Error] {err[:80]}")

    return records


def main():
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    print("=== TikTok Scraper (DDG + Firecrawl) ===\n")

    print("Phase 1: DDG profile discovery...")
    profiles = get_tiktok_profiles_ddg(SEARCH_QUERIES)
    if len(profiles) > MAX_PROFILES:
        profiles = profiles[:MAX_PROFILES]
    print(f"\nTotal TikTok profiles found: {len(profiles)}")

    records = scrape_profiles_firecrawl(profiles)

    print(f"\nSaving {len(records)} records → {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    main()
