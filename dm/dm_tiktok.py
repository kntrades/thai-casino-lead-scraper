"""
dm_tiktok.py — Send TikTok DMs to scraped profile contacts.

⚠️ HIGH BAN RISK — Use a secondary TikTok account.
⚠️ Max 5 DMs/day.
⚠️ TikTok requires mutual follow to send DMs — only followers can be messaged.

Method: Playwright + TikTok session. Login once, session saved.

Usage:
    python -X utf8 dm/dm_tiktok.py               # send DMs
    python -X utf8 dm/dm_tiktok.py --dry-run
    python -X utf8 dm/dm_tiktok.py --limit 5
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

MAX_DMS  = int(os.getenv('DM_MAX_TIKTOK', '5'))
DM_DELAY = float(os.getenv('DM_DELAY_TIKTOK', '120'))

TMP_DIR      = Path(__file__).parent.parent / '.tmp'
DM_LOG       = TMP_DIR / 'dm_tiktok_log.json'
MERGED       = TMP_DIR / 'merged_contacts.json'
SESSION_FILE = TMP_DIR / 'tiktok_session'

DEFAULT_MESSAGE = os.getenv('DM_MESSAGE', (
    "สวัสดีครับ 👋 เรากำลังรับสมัครพาร์ทเนอร์คาสิโนออนไลน์ "
    "ค่าคอมมิชชั่นสูงสุด 40% สนใจสอบถามได้เลยครับ 🙏"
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


def load_tiktok_profiles() -> list[dict]:
    """Load TikTok profile URLs from merged_contacts."""
    if not MERGED.exists():
        return []
    with open(MERGED, encoding='utf-8') as f:
        data = json.load(f)
    profiles = []
    seen = set()
    for contact_list in [data.get('phones', []), data.get('emails', [])]:
        for rec in contact_list:
            for src in rec.get('sources', []):
                if src.get('source_platform') == 'tiktok':
                    url = src.get('profile_url') or src.get('source_url', '')
                    name = src.get('name', '')
                    if url and url not in seen:
                        seen.add(url)
                        # Extract @username from tiktok.com/@username
                        username = ''
                        if '/@' in url:
                            username = url.split('/@')[-1].split('/')[0].split('?')[0]
                        profiles.append({'url': url, 'username': username, 'name': name})
    return profiles


def send_tiktok_dm(profile: dict, message: str, dry_run: bool, playwright_page) -> str:
    if dry_run:
        print(f"  [DRY RUN] Would TikTok DM: @{profile.get('username') or profile['url']}")
        return 'dry_run'

    username = profile.get('username', '')
    if not username:
        print(f"  [Skip] Cannot parse username from: {profile['url']}")
        return 'skipped'

    try:
        # Navigate to the profile page
        profile_url = f'https://www.tiktok.com/@{username}'
        playwright_page.goto(profile_url, timeout=25000)
        playwright_page.wait_for_timeout(4000)

        # Look for Message button (only appears if mutual follow or allowed)
        msg_btn = playwright_page.locator(
            'button:has-text("Message"), '
            'button:has-text("ข้อความ"), '
            '[data-e2e="message-icon"], '
            'a[href*="/messages/"]'
        ).first

        if msg_btn.count() == 0:
            print(f"  [Skip] No DM button for @{username} (mutual follow required)")
            return 'skipped'

        msg_btn.click()
        playwright_page.wait_for_timeout(3000)

        # Type in message box
        msg_input = playwright_page.locator(
            'div[contenteditable="true"], '
            'textarea[placeholder*="message"], '
            'textarea[placeholder*="ข้อความ"]'
        ).first

        if msg_input.count() == 0:
            print(f"  [Skip] No message input found for @{username}")
            return 'skipped'

        msg_input.fill(message)
        playwright_page.wait_for_timeout(1000)
        playwright_page.keyboard.press('Enter')
        playwright_page.wait_for_timeout(2000)
        print(f"  ✓ TikTok DM sent to: @{username}")
        return 'sent'

    except Exception as e:
        print(f"  [Error] @{username}: {e}")
        return 'skipped'


def main():
    parser = argparse.ArgumentParser(description='TikTok DM Bot')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=MAX_DMS)
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: playwright not installed")
        sys.exit(1)

    profiles  = load_tiktok_profiles()
    dm_log    = load_dm_log()
    new_profs = [p for p in profiles if p['url'] not in dm_log]

    print("=== TikTok DM Bot ===")
    print(f"⚠️  HIGH BAN RISK — use a secondary TikTok account!")
    print(f"⚠️  DMs only work if recipient follows you (mutual follow required)")
    print(f"Mode:     {'DRY RUN' if args.dry_run else 'LIVE'}")
    print(f"Limit:    {args.limit} (recommended: ≤5/day)")
    print(f"Profiles: {len(new_profs)} new\n")

    if not new_profs:
        print("No new TikTok profiles to DM.")
        return

    sent = skipped = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        if SESSION_FILE.exists():
            try:
                context = browser.new_context(storage_state=str(SESSION_FILE))
                print("TikTok session loaded.\n")
            except Exception:
                context = browser.new_context()
        else:
            context = browser.new_context()

        playwright_page = context.new_page()

        if not args.dry_run:
            print("Opening TikTok — login if prompted...\n")
            playwright_page.goto('https://www.tiktok.com/', timeout=30000)
            playwright_page.wait_for_timeout(8000)

        for profile in new_profs[:args.limit]:
            status = send_tiktok_dm(profile, DEFAULT_MESSAGE, args.dry_run, playwright_page)
            if status in ('sent', 'dry_run'):
                sent += 1
                dm_log[profile['url']] = {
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
