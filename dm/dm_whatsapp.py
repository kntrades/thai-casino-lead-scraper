"""
dm_whatsapp.py — Send WhatsApp messages via WhatsApp Web automation.

Method: Opens WhatsApp Web, scans QR code on first run (session saved),
then sends pre-filled messages to each phone number.

⚠️ WARNING: Use a secondary WhatsApp number — automation can result in ban.
Safe limit: 20 messages/day, 30s+ between each.

Usage:
    python -X utf8 dm/dm_whatsapp.py               # send DMs
    python -X utf8 dm/dm_whatsapp.py --dry-run     # preview only
    python -X utf8 dm/dm_whatsapp.py --limit 10    # max 10 DMs
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

MAX_DMS   = int(os.getenv('DM_MAX_WHATSAPP', '20'))
DM_DELAY  = float(os.getenv('DM_DELAY_WHATSAPP', '30'))

TMP_DIR   = Path(__file__).parent.parent / '.tmp'
DM_LOG    = TMP_DIR / 'dm_whatsapp_log.json'
MERGED    = TMP_DIR / 'merged_contacts.json'
SESSION_FILE = TMP_DIR / 'whatsapp_session'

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


def load_phone_leads() -> list[str]:
    """Load all phone numbers from merged_contacts.json."""
    if not MERGED.exists():
        return []
    with open(MERGED, encoding='utf-8') as f:
        data = json.load(f)
    phones = []
    for rec in data.get('phones', []):
        normalized = rec.get('normalized', '')
        if normalized and normalized.startswith('+'):
            phones.append(normalized)
    # Also include whatsapp-specific numbers
    for rec in data.get('whatsapp', []):
        normalized = rec.get('normalized', '')
        if normalized and normalized not in phones:
            phones.append(normalized)
    return phones


def send_whatsapp_dm(phone: str, message: str, dry_run: bool, page) -> str:
    """Send a WhatsApp message to a phone number via WhatsApp Web."""
    if dry_run:
        print(f"  [DRY RUN] Would WhatsApp: {phone}")
        return 'dry_run'

    try:
        # Format: +66812345678 → 66812345678 (strip +)
        digits = phone.lstrip('+')
        encoded_msg = urllib.parse.quote(message)
        wa_url = f"https://web.whatsapp.com/send?phone={digits}&text={encoded_msg}"

        page.goto(wa_url, timeout=30000)
        page.wait_for_timeout(5000)

        # Check if chat loaded (send button visible)
        send_btn = page.locator('button[data-testid="compose-btn-send"]')
        if send_btn.count() == 0:
            # Try alternative selector
            send_btn = page.locator('span[data-icon="send"]').first
        if send_btn.count() == 0:
            print(f"  [Skip] Send button not found for {phone}")
            return 'skipped'

        send_btn.click()
        page.wait_for_timeout(2000)
        print(f"  ✓ WhatsApp sent to: {phone}")
        return 'sent'

    except Exception as e:
        print(f"  [Error] {phone}: {e}")
        return 'skipped'


def main():
    parser = argparse.ArgumentParser(description='WhatsApp DM Bot')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=MAX_DMS)
    args = parser.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("ERROR: playwright not installed")
        sys.exit(1)

    phones = load_phone_leads()
    dm_log = load_dm_log()
    new_phones = [p for p in phones if p not in dm_log]

    print("=== WhatsApp DM Bot ===")
    print(f"Mode:   {'DRY RUN' if args.dry_run else 'LIVE — ⚠️ use secondary number!'}")
    print(f"Limit:  {args.limit}")
    print(f"Leads:  {len(new_phones)} new (of {len(phones)} total)")
    print(f"Delay:  {DM_DELAY}s between messages\n")

    if not new_phones:
        print("No new phone leads to DM.")
        return

    sent = skipped = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # non-headless for QR scan
        context = browser.new_context()

        # Load saved session if exists
        if SESSION_FILE.exists():
            try:
                context = browser.new_context(storage_state=str(SESSION_FILE))
                print("Session loaded from file.\n")
            except Exception:
                context = browser.new_context()

        page = context.new_page()

        if not args.dry_run:
            # Open WhatsApp Web to trigger QR scan if needed
            print("Opening WhatsApp Web — scan QR code if prompted...\n")
            page.goto('https://web.whatsapp.com', timeout=60000)
            page.wait_for_timeout(8000)

        for phone in new_phones[:args.limit]:
            status = send_whatsapp_dm(phone, DEFAULT_MESSAGE, args.dry_run, page)
            if status in ('sent', 'dry_run'):
                sent += 1
                dm_log[phone] = {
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
            print(f"\nSession saved to {SESSION_FILE}")

        browser.close()

    save_dm_log(dm_log)
    print(f"\nSent: {sent} | Skipped: {skipped}")


if __name__ == '__main__':
    main()
