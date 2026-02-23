"""
scrape_instagram.py — Find Thai casino Instagram profiles and extract contacts.

Phase 1: DDG search for Instagram profiles with Thai casino keywords.
Phase 2: Firecrawl scrape each instagram.com/username bio.

Extracts: display name, phone, email, LINE ID from bios.

Output: .tmp/instagram_raw.json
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
OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'instagram_raw.json'

SEARCH_QUERIES = [
    "instagram thai casino สล็อต site:instagram.com",
    "instagram ufabet gclub site:instagram.com",
    "instagram คาสิโนออนไลน์ line site:instagram.com",
    "instagram thai slot บาคาร่า site:instagram.com",
    "instagram เดิมพัน ติดต่อ line site:instagram.com",
    "site:instagram.com thai casino affiliate",
    "site:instagram.com สล็อต เครดิตฟรี",
]

GAMBLING_KEYWORDS = [
    'casino', 'คาสิโน', 'slot', 'สล็อต', 'baccarat', 'บาคาร่า',
    'ufabet', 'gclub', 'bet', 'พนัน', 'gambling', 'pgslot', 'joker',
]

MAX_PROFILES = 40


def get_ig_profiles_ddg(queries: list[str]) -> list[dict]:
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            print("ERROR: ddgs not installed")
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
            if 'instagram.com/' not in url:
                continue
            try:
                parsed = urlparse(url)
                # Get first path component as username (skip empty and reserved paths)
                parts = [p for p in parsed.path.split('/') if p]
                if not parts or parts[0] in ('p', 'explore', 'reel', 'stories', 'tv', 'accounts'):
                    continue
                profile_url = f"https://www.instagram.com/{parts[0]}/"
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

        print(f"    {len(results)} results → {count} IG profiles")

    return profiles


def scrape_profiles_firecrawl(profiles: list[dict]) -> list[dict]:
    if not FIRECRAWL_API_KEY:
        print("\n[Skip] FIRECRAWL_API_KEY not set")
        return []

    try:
        from firecrawl import FirecrawlApp
    except ImportError:
        print("ERROR: firecrawl-py not installed")
        return []

    app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)
    records = []
    total = len(profiles)
    print(f"\nPhase 2: Firecrawl scraping {total} Instagram profiles...")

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

            contact = extract_all(markdown, source_url=url, platform='instagram',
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
    print("=== Instagram Scraper (DDG + Firecrawl) ===\n")

    print("Phase 1: DDG profile discovery...")
    profiles = get_ig_profiles_ddg(SEARCH_QUERIES)
    if len(profiles) > MAX_PROFILES:
        profiles = profiles[:MAX_PROFILES]
    print(f"\nTotal IG profiles found: {len(profiles)}")

    records = scrape_profiles_firecrawl(profiles)

    print(f"\nSaving {len(records)} records → {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    main()
