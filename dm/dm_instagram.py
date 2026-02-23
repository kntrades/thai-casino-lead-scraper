"""
dm_instagram.py — Send Instagram DMs to scraped profiles.

⚠️ HIGH BAN RISK — Use a secondary Instagram account.
⚠️ Max 5 DMs/day. TikTok may restrict DMs to followers only.

Method: Playwright + Instagram Web session.
First run: login manually. Session saved to .tmp/instagram_session.

Usage:
    python -X utf8 dm/dm_instagram.py               # send DMs
    python -X utf8 dm/dm_instagram.py --dry-run
    python -X utf8 dm/dm_instagram.py --limit 5
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

MAX_DMS  = int(os.getenv('DM_MAX_INSTAGRAM', '5'))
DM_DELAY = float(os.getenv('DM_DELAY_INSTAGRAM', '120'))

TMP_DIR      = Path(__file__).parent.parent / '.tmp'
DM_LOG       = TMP_DIR / 'dm_instagram_log.json'
MERGED       = TMP_DIR / 'merged_contacts.json'
SESSION_FILE = TMP_DIR / 'instagram_session'

DEFAULT_MESSAGE = os.getenv('DM_MESSAGE', (
    "Hi! We're looking for casino affiliate partners. "
    "Commission up to 40%, paid weekly. Interested? 🙏"
))


def load_dm_log() -> dict:
    if DM_LOG.exists():
        try:
            with open(DM_LOG, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_dm_log(log: dict):
    TMP_DIR.mkdir(exist_ok=True)
    with open(DM_LOG, 'w', encoding='utf-8') as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def load_ig_profiles() -> list[str]:
    """Extract Instagram profile URLs from merged_contacts.json."""
    if not MERGED.exists():
        return []
    with open(MERGED, encoding='utf-8') as f:
        data = json.load(f)
    profiles = []
    for contact_list in [data.get('phones', []), data.get('emails', []), data.get('line_ids', [])]:
        for rec in contact_list:
            for src in rec.get('sources', []):
                if src.get('source_platform') == 'instagram':
                    url = src.get('profile_url') or src.get('source_url', '')
                    if 'instagram.com/' in url and url not in profiles:
                        profiles.append(url)
    return profiles


def send_ig_dm(profile_url: str, message: str, dry_run: bool, page) -> str:
    if dry_run:
        print(f"  [DRY RUN] Would IG DM: {profile_url}")
        return 'dry_run'

    try:
        page.goto(profile_url, timeout=25000)
        page.wait_for_timeout(3000)

        # Click Message button
        msg_btn = page.locator('div[role="button"]:has-text("Message"), '
                               'button:has-text("Message")').first
        if msg_btn.count() == 0:
            print(f"  [Skip] No Message button at {profile_url}")
            return 'skipped'

        msg_btn.click()
        page.wait_for_timeout(3000)

        # Type message
        msg_input = page.locator('textarea[placeholder*="Message"], '
                                 'div[aria-label*="Message"]').first
        if msg_input.count() == 0:
            print(f"  [Skip] No message input found")
            return 'skipped'

        msg_input.fill(message)
        page.keyboard.press('Enter')
        page.wait_for_timeout(2000)
        print(f"  ✓ Instagram DM sent to: {profile_url}")
        return 'sent'

    except Exception as e:
        print(f"  [Error] {profile_url}: {e}")
        return 'skipped'


def main():
    parser = argparse.ArgumentParser(description='Instagram DM Bot')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=MAX_DMS)
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: playwright not installed")
        sys.exit(1)

    profiles = load_ig_profiles()
    dm_log   = load_dm_log()
    new_profiles = [p for p in profiles if p not in dm_log]

    print("=== Instagram DM Bot ===")
    print(f"⚠️  HIGH BAN RISK — use a secondary Instagram account!")
    print(f"Mode:     {'DRY RUN' if args.dry_run else 'LIVE'}")
    print(f"Limit:    {args.limit} (recommended: ≤5/day)")
    print(f"Profiles: {len(new_profiles)} new\n")

    if not new_profiles:
        print("No new Instagram profiles to DM.")
        return

    sent = skipped = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        if SESSION_FILE.exists():
            try:
                context = browser.new_context(storage_state=str(SESSION_FILE))
                print("Instagram session loaded.\n")
            except Exception:
                context = browser.new_context()
        else:
            context = browser.new_context()

        page = context.new_page()

        if not args.dry_run:
            print("Opening Instagram — login if prompted...\n")
            page.goto('https://www.instagram.com/', timeout=30000)
            page.wait_for_timeout(8000)

        for profile_url in new_profiles[:args.limit]:
            status = send_ig_dm(profile_url, DEFAULT_MESSAGE, args.dry_run, page)
            if status in ('sent', 'dry_run'):
                sent += 1
                dm_log[profile_url] = {
                    'sent_at': datetime.now(timezone.utc).isoformat(),
                    'status': status,
                }
                if not args.dry_run and sent < args.limit:
                    print(f"  [wait] {DM_DELAY}s...")
                    time.sleep(DM_DELAY)
            else:
                skipped += 1

        if not args.dry_run:
            context.storage_state(path=str(SESSION_FILE))

        browser.close()

    save_dm_log(dm_log)
    print(f"\nSent: {sent} | Skipped: {skipped}")


if __name__ == '__main__':
    main()
