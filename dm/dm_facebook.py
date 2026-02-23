"""
dm_facebook.py — Send Facebook Messenger DMs to scraped page contacts.

⚠️ HIGH BAN RISK — Use a secondary Facebook account.
⚠️ Max 5 DMs/day.

Method: Playwright + Facebook session. Login once, session saved.

Usage:
    python -X utf8 dm/dm_facebook.py               # send DMs
    python -X utf8 dm/dm_facebook.py --dry-run
    python -X utf8 dm/dm_facebook.py --limit 5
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

MAX_DMS  = int(os.getenv('DM_MAX_FACEBOOK', '5'))
DM_DELAY = float(os.getenv('DM_DELAY_FACEBOOK', '120'))

TMP_DIR      = Path(__file__).parent.parent / '.tmp'
DM_LOG       = TMP_DIR / 'dm_facebook_log.json'
MERGED       = TMP_DIR / 'merged_contacts.json'
SESSION_FILE = TMP_DIR / 'facebook_session'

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


def load_fb_pages() -> list[dict]:
    """Load Facebook page URLs from merged_contacts."""
    if not MERGED.exists():
        return []
    with open(MERGED, encoding='utf-8') as f:
        data = json.load(f)
    pages = []
    seen = set()
    for contact_list in [data.get('phones', []), data.get('emails', [])]:
        for rec in contact_list:
            for src in rec.get('sources', []):
                if src.get('source_platform') == 'facebook':
                    url = src.get('profile_url') or src.get('source_url', '')
                    name = src.get('name', '')
                    if url and url not in seen:
                        seen.add(url)
                        # Convert page about URL to messenger URL
                        page_path = url.split('facebook.com/')[-1].split('/')[0]
                        pages.append({'url': url, 'page': page_path, 'name': name})
    return pages


def send_fb_dm(page_info: dict, message: str, dry_run: bool, playwright_page) -> str:
    if dry_run:
        print(f"  [DRY RUN] Would FB DM: {page_info.get('page', page_info['url'])}")
        return 'dry_run'

    try:
        # Navigate to the page first
        playwright_page.goto(page_info['url'], timeout=25000)
        playwright_page.wait_for_timeout(3000)

        # Look for "Send Message" button on the page
        msg_btn = playwright_page.locator(
            'a[href*="/messages/"], '
            'div[aria-label="Send Message"], '
            'a:has-text("Send Message"), '
            'a:has-text("ส่งข้อความ")'
        ).first

        if msg_btn.count() == 0:
            # Try Messenger direct URL
            page_name = page_info.get('page', '')
            if page_name:
                playwright_page.goto(
                    f'https://www.messenger.com/t/{page_name}',
                    timeout=20000
                )
                playwright_page.wait_for_timeout(4000)
            else:
                print(f"  [Skip] No message button for {page_info['url']}")
                return 'skipped'
        else:
            msg_btn.click()
            playwright_page.wait_for_timeout(3000)

        # Type in message box
        msg_input = playwright_page.locator(
            'div[aria-label*="message"], div[contenteditable="true"]'
        ).first
        if msg_input.count() == 0:
            print(f"  [Skip] No message input found")
            return 'skipped'

        msg_input.fill(message)
        playwright_page.keyboard.press('Enter')
        playwright_page.wait_for_timeout(2000)
        print(f"  ✓ FB Messenger sent to: {page_info.get('name') or page_info['url']}")
        return 'sent'

    except Exception as e:
        print(f"  [Error] {page_info['url']}: {e}")
        return 'skipped'


def main():
    parser = argparse.ArgumentParser(description='Facebook Messenger DM Bot')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=MAX_DMS)
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: playwright not installed")
        sys.exit(1)

    pages    = load_fb_pages()
    dm_log   = load_dm_log()
    new_pages = [p for p in pages if p['url'] not in dm_log]

    print("=== Facebook DM Bot ===")
    print(f"⚠️  HIGH BAN RISK — use a secondary Facebook account!")
    print(f"Mode:   {'DRY RUN' if args.dry_run else 'LIVE'}")
    print(f"Limit:  {args.limit} (recommended: ≤5/day)")
    print(f"Pages:  {len(new_pages)} new\n")

    if not new_pages:
        print("No new Facebook pages to DM.")
        return

    sent = skipped = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        if SESSION_FILE.exists():
            try:
                context = browser.new_context(storage_state=str(SESSION_FILE))
                print("Facebook session loaded.\n")
            except Exception:
                context = browser.new_context()
        else:
            context = browser.new_context()

        playwright_page = context.new_page()

        if not args.dry_run:
            print("Opening Facebook — login if prompted...\n")
            playwright_page.goto('https://www.facebook.com/', timeout=30000)
            playwright_page.wait_for_timeout(8000)

        for page_info in new_pages[:args.limit]:
            status = send_fb_dm(page_info, DEFAULT_MESSAGE, args.dry_run, playwright_page)
            if status in ('sent', 'dry_run'):
                sent += 1
                dm_log[page_info['url']] = {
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
