"""
dm_telegram.py — Auto DM Telegram channel members.

Reads leads from merged_contacts.json and sends DMs via Telethon.
Rate limit: 30 DMs/run, 60s between each (safe limit).

Usage:
    python -X utf8 dm/dm_telegram.py               # send DMs
    python -X utf8 dm/dm_telegram.py --dry-run     # preview only
    python -X utf8 dm/dm_telegram.py --limit 10    # max 10 DMs
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError, PeerFloodError, UserPrivacyRestrictedError,
    UserBotError, InputUserDeactivatedError, UserIsBlockedError,
)
from telethon.tl.functions.channels import GetParticipantsRequest
from telethon.tl.types import (
    ChannelParticipantsSearch, User,
    UserStatusRecently, UserStatusOnline, UserStatusLastWeek,
)

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent.parent / 'tools'))

API_ID       = int(os.getenv('TELEGRAM_API_ID', '0'))
API_HASH     = os.getenv('TELEGRAM_API_HASH', '')
PHONE        = os.getenv('TELEGRAM_PHONE', '')
SESSION_NAME = os.getenv('TELEGRAM_SESSION_NAME', 'thai_lead_session')
MAX_DMS      = int(os.getenv('DM_MAX_TELEGRAM', '30'))
DM_DELAY     = float(os.getenv('DM_DELAY_TELEGRAM', '60'))

TMP_DIR   = Path(__file__).parent.parent / '.tmp'
DM_LOG    = TMP_DIR / 'dm_telegram_log.json'
MERGED    = TMP_DIR / 'merged_contacts.json'

DEFAULT_MESSAGE = (
    "สวัสดีครับ 👋\n\n"
    "เห็นว่าคุณสนใจคาสิโนออนไลน์ เรากำลังรับสมัครพาร์ทเนอร์/ตัวแทน\n\n"
    "✅ ค่าคอมมิชชั่นสูงสุด 40%\n"
    "✅ จ่ายทุกสัปดาห์\n"
    "✅ ไม่ต้องลงทุน ไม่มีความเสี่ยง\n"
    "✅ ซัพพอร์ต 24 ชั่วโมง\n\n"
    "สนใจสอบถามได้เลยครับ 🙏"
)

FALLBACK_CHANNELS = ["ufabetth", "gclubth", "sagaming_th"]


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


def load_target_channels() -> list[str]:
    if MERGED.exists():
        try:
            with open(MERGED, encoding='utf-8') as f:
                data = json.load(f)
            channels = set()
            for rec in data.get('phones', []):
                for src in rec.get('sources', []):
                    url = src.get('source_url', '')
                    if 't.me/' in url:
                        ch = url.split('t.me/')[-1].strip('/')
                        if ch and ch != 'unknown':
                            channels.add(ch)
            return list(channels) if channels else FALLBACK_CHANNELS
        except Exception:
            pass
    return FALLBACK_CHANNELS


def user_is_good_target(user) -> bool:
    if not isinstance(user, User):
        return False
    return not user.bot and not user.deleted and bool(user.first_name)


def user_score(user) -> int:
    score = 0
    if isinstance(user.status, (UserStatusOnline, UserStatusRecently, UserStatusLastWeek)):
        score += 10
    bio = getattr(user, 'about', '') or ''
    if any('\u0e00' <= c <= '\u0e7f' for c in bio):
        score += 5
    if getattr(user, 'username', None):
        score += 2
    return score


async def get_members(client, channel_username: str) -> list:
    members = []
    try:
        entity = await client.get_entity(channel_username)
        offset = 0
        while True:
            result = await client(GetParticipantsRequest(
                channel=entity,
                filter=ChannelParticipantsSearch(''),
                offset=offset, limit=100, hash=0,
            ))
            if not result.users:
                break
            members.extend(result.users)
            offset += len(result.users)
            if len(result.users) < 100 or offset >= 200:
                break
            await asyncio.sleep(2)
        print(f"  {channel_username}: {len(members)} members")
    except FloodWaitError as e:
        await asyncio.sleep(e.seconds + 5)
    except Exception as e:
        print(f"  [Skip] {channel_username}: {e}")
    return members


async def send_dm(client, user, message: str, dm_log: dict, dry_run: bool) -> str:
    user_id = str(user.id)
    username = getattr(user, 'username', None) or f"id:{user.id}"
    display = f"{user.first_name or ''} {user.last_name or ''}".strip() or username

    if dry_run:
        print(f"  [DRY RUN] Would DM: {display} (@{username})")
        return 'dry_run'

    try:
        await client.send_message(user, message)
        dm_log[user_id] = {
            'username': username, 'display': display,
            'sent_at': datetime.now(timezone.utc).isoformat(), 'status': 'sent',
        }
        print(f"  ✓ Sent to: {display} (@{username})")
        return 'sent'

    except PeerFloodError:
        print("  [PeerFlood] Account flagged — stopping!")
        return 'flood_stop'
    except UserPrivacyRestrictedError:
        dm_log[user_id] = {'username': username, 'status': 'privacy_restricted',
                           'sent_at': datetime.now(timezone.utc).isoformat()}
        return 'skipped'
    except (UserBotError, InputUserDeactivatedError, UserIsBlockedError):
        return 'skipped'
    except FloodWaitError as e:
        await asyncio.sleep(e.seconds + 5)
        return 'skipped'
    except Exception as e:
        print(f"  [Error] {display}: {e}")
        return 'skipped'


async def main():
    parser = argparse.ArgumentParser(description='Telegram DM Bot')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--limit', type=int, default=MAX_DMS)
    parser.add_argument('--channel', type=str, default=None)
    args = parser.parse_args()

    if not API_ID or not API_HASH or not PHONE:
        print("ERROR: Set TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE in .env")
        sys.exit(1)

    message = os.getenv('DM_MESSAGE', '') or DEFAULT_MESSAGE
    dm_log = load_dm_log()
    channels = [args.channel] if args.channel else load_target_channels()

    print("=== Telegram DM Bot ===")
    print(f"Mode:     {'DRY RUN' if args.dry_run else 'LIVE'}")
    print(f"Limit:    {args.limit}")
    print(f"Channels: {channels}\n")

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start(phone=PHONE)
    print("Authenticated.\n")

    all_candidates: dict[int, User] = {}
    for ch in channels:
        for user in await get_members(client, ch):
            if user_is_good_target(user):
                all_candidates[user.id] = user
        await asyncio.sleep(3)

    new_candidates = [u for uid, u in all_candidates.items() if str(uid) not in dm_log]
    new_candidates.sort(key=user_score, reverse=True)
    print(f"Candidates: {len(new_candidates)} (not yet contacted)")

    sent = skipped = 0
    try:
        for user in new_candidates:
            if sent >= args.limit:
                break
            status = await send_dm(client, user, message, dm_log, args.dry_run)
            if status == 'flood_stop':
                break
            elif status in ('sent', 'dry_run'):
                sent += 1
                if not args.dry_run and sent < args.limit:
                    print(f"  [wait] {DM_DELAY:.0f}s...")
                    await asyncio.sleep(DM_DELAY)
            else:
                skipped += 1
    finally:
        await client.disconnect()
        if not args.dry_run:
            save_dm_log(dm_log)

    print(f"\nSent: {sent} | Skipped: {skipped}")


if __name__ == '__main__':
    asyncio.run(main())
