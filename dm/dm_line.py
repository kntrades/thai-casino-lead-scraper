"""
dm_line.py — Send LINE messages to collected LINE IDs.

Method: Opens LINE Web (line.me/ti/p/~LINE_ID), adds friend,
then sends message via LINE Web chat session.

⚠️ Requires LINE account login on first run (scan QR).
Safe limit: 20 messages/day.

Usage:
    python -X utf8 dm/dm_line.py               # send DMs
    python -X utf8 dm/dm_line.py --dry-run     # preview only
    python -X utf8 dm/dm_line.py --limit 10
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

MAX_DMS  = int(os.getenv('DM_MAX_LINE', '20'))
DM_DELAY = float(os.getenv('DM_DELAY_LINE', '30'))

TMP_DIR      = Path(__file__).parent.parent / '.tmp'
DM_LOG       = TMP_DIR / 'dm_line_log.json'
MERGED       = TMP_DIR / 'merged_contacts.json'
SESSION_FILE = TMP_DIR / 'line_session'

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


def load_line_leads() -> list[str]:
    if not MERGED.exists():
        return []
    with open(MERGED, encoding='utf-8') as f:
        data = json.load(f)
    return [rec.get('line_id', '') for rec in data.get('line_ids', []) if rec.get('line_id')]


def send_line_dm(line_id: str, message: str, dry_run: bool, page) -> str:
    if dry_run:
        print(f"  [DRY RUN] Would LINE DM: @{line_id}")
        return 'dry_run'

    try:
        url = f"https://line.me/ti/p/~{line_id}"
        page.goto(url, timeout=25000)
        page.wait_for_timeout(3000)

        # Check if page loaded properly
        body = page.locator('body').inner_text()
        if 'ไม่พบ' in body or 'not found' in body.lower() or '404' in body:
            print(f"  [Skip] LINE ID not found: @{line_id}")
            return 'skipped'

        # Try to find "Add Friend" or "Send Message" button
        add_btn = page.locator('a[href*="line://"], button:has-text("Add Friend"), '
                               'button:has-text("เพิ่มเพื่อน")').first
        if add_btn.count() > 0:
            add_btn.click()
            page.wait_for_timeout(2000)

        # Look for message input (LINE Web chat)
        msg_input = page.locator('textarea, [contenteditable="true"]').first
        if msg_input.count() > 0:
            msg_input.fill(message)
            page.keyboard.press('Enter')
            page.wait_for_timeout(1000)
            print(f"  ✓ LINE message sent to: @{line_id}")
            return 'sent'
        else:
            print(f"  [Skip] No message input found for @{line_id} — may need manual login")
            return 'skipped'

    except Exception as e:
        print(f"  [Error] @{line_id}: {e}")
        return 'skipped'


def main():
    parser = argparse.ArgumentParser(description='LINE DM Bot')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=MAX_DMS)
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: playwright not installed")
        sys.exit(1)

    line_ids = load_line_leads()
    dm_log   = load_dm_log()
    new_ids  = [l for l in line_ids if l not in dm_log]

    print("=== LINE DM Bot ===")
    print(f"Mode:   {'DRY RUN' if args.dry_run else 'LIVE'}")
    print(f"Limit:  {args.limit}")
    print(f"Leads:  {len(new_ids)} new LINE IDs\n")

    if not new_ids:
        print("No new LINE IDs to DM.")
        return

    sent = skipped = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        if SESSION_FILE.exists():
            try:
                context = browser.new_context(storage_state=str(SESSION_FILE))
                print("LINE session loaded.\n")
            except Exception:
                context = browser.new_context()
        else:
            context = browser.new_context()

        page = context.new_page()

        if not args.dry_run:
            print("Opening LINE Web — login if prompted (scan QR)...\n")
            page.goto('https://account.line.biz', timeout=30000)
            page.wait_for_timeout(6000)

        for line_id in new_ids[:args.limit]:
            status = send_line_dm(line_id, DEFAULT_MESSAGE, args.dry_run, page)
            if status in ('sent', 'dry_run'):
                sent += 1
                dm_log[line_id] = {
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
