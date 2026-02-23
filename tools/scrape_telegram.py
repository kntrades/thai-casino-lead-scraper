"""
scrape_telegram.py — Scrape Thai sports Telegram channels for contact info.

Uses Telethon (MTProto client) to access public channels and groups.
Requires credentials from https://my.telegram.org/apps

First run: interactive SMS code prompt. Subsequent runs use saved session.

Output: .tmp/telegram_raw.json
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import FloodWaitError, ChannelPrivateError, UsernameNotOccupiedError
from telethon.tl.functions.contacts import SearchRequest
from telethon.tl.types import Channel, Chat

sys.path.insert(0, str(Path(__file__).parent))
from extract_contacts import extract_all

load_dotenv()

API_ID       = int(os.getenv('TELEGRAM_API_ID', '0'))
API_HASH     = os.getenv('TELEGRAM_API_HASH', '')
PHONE        = os.getenv('TELEGRAM_PHONE', '')
SESSION_NAME = os.getenv('TELEGRAM_SESSION_NAME', 'thai_lead_session')

OUTPUT_FILE = Path(__file__).parent.parent / '.tmp' / 'telegram_raw.json'

MESSAGES_PER_CHANNEL = 500
CHANNEL_DELAY = 1.0
MESSAGE_DELAY = 0.3

SEARCH_KEYWORDS = [
    "ถ่ายทอดสด ฟุตบอล",
    "ดูบอลสด",
    "บอลสด ฟรี",
    "ถ่ายทอดสด กีฬา",
    "ลิ้งดูบอล",
    "sport live ไทย",
    "บอลไทย สด",
]

SEED_CHANNELS = [
    "thaisportlive",
    "ballhdth",
    "thaisportofficial",
    "ballstep99",
    "footballth168",
    "goal_in_th",
    "soccerthai99",
    "sportlivethai",
]


async def safe_sleep(seconds: float):
    print(f"  [wait] sleeping {seconds:.0f}s...")
    await asyncio.sleep(seconds)


async def fetch_channel_contacts(client: TelegramClient, entity, results: list):
    try:
        full = await client.get_entity(entity)
        channel_url = f"https://t.me/{getattr(full, 'username', 'unknown')}"
        channel_title = getattr(full, 'title', str(entity))
        print(f"  Scanning: {channel_title} ({channel_url})")

        bio = getattr(full, 'about', '') or ''
        if bio:
            contact = extract_all(bio, source_url=channel_url, platform='telegram',
                                  page_title=channel_title)
            if contact['emails'] or contact['phones'] or contact['line_ids']:
                contact['channel_title'] = channel_title
                contact['content_type'] = 'channel_bio'
                results.append(contact)

        message_count = 0
        async for message in client.iter_messages(entity, limit=MESSAGES_PER_CHANNEL):
            text = message.text or message.message or ''
            if not text:
                continue
            contact = extract_all(text, source_url=channel_url, platform='telegram')
            if contact['emails'] or contact['phones'] or contact['line_ids']:
                contact['channel_title'] = channel_title
                contact['content_type'] = 'message'
                contact['message_id'] = message.id
                results.append(contact)
            message_count += 1
            if message_count % 100 == 0:
                await asyncio.sleep(MESSAGE_DELAY)

        print(f"  Done: {message_count} msgs, {len(results)} contacts total")

    except FloodWaitError as e:
        print(f"  [FloodWait] {e.seconds}s")
        await safe_sleep(e.seconds + 5)
    except ChannelPrivateError:
        print("  [Skip] Private channel")
    except UsernameNotOccupiedError:
        print("  [Skip] Username not found")
    except Exception as e:
        print(f"  [Error] {e}")


async def search_channels(client: TelegramClient, keyword: str) -> list:
    try:
        result = await client(SearchRequest(q=keyword, limit=20))
        return [c for c in result.chats if isinstance(c, (Channel, Chat))]
    except FloodWaitError as e:
        await safe_sleep(e.seconds + 5)
        return []
    except Exception as e:
        print(f"  [Search error] {keyword}: {e}")
        return []


async def main():
    if not API_ID or not API_HASH or not PHONE:
        print("ERROR: Set TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE in .env")
        sys.exit(1)

    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    results = []
    seen_channels = set()

    print("=== Telegram Sports Scraper ===")
    print(f"Session: {SESSION_NAME}")
    print("Note: First run will prompt for SMS verification code.\n")

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start(phone=PHONE)
    print("Authenticated.\n")

    try:
        print("Phase 1: Scanning seed channels...")
        for username in SEED_CHANNELS:
            if username in seen_channels:
                continue
            seen_channels.add(username)
            try:
                entity = await client.get_entity(username)
                await fetch_channel_contacts(client, entity, results)
                await asyncio.sleep(CHANNEL_DELAY)
            except Exception as e:
                print(f"  [Skip] {username}: {e}")

        print("\nPhase 2: Keyword search...")
        for keyword in SEARCH_KEYWORDS:
            print(f"\nSearching: '{keyword}'")
            channels = await search_channels(client, keyword)
            print(f"  Found {len(channels)} channels")
            for channel in channels:
                username = getattr(channel, 'username', None) or str(channel.id)
                if username in seen_channels:
                    continue
                seen_channels.add(username)
                await fetch_channel_contacts(client, channel, results)
                await asyncio.sleep(CHANNEL_DELAY)
    finally:
        await client.disconnect()

    print(f"\nSaving {len(results)} records to {OUTPUT_FILE}")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("Done.")


if __name__ == '__main__':
    asyncio.run(main())
