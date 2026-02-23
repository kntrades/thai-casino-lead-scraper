"""
merge_contacts.py — Deduplicate and merge contacts from all scrapers.

Reads raw JSON from all platform scrapers, deduplicates by:
  - Normalized phone number (E.164)
  - Lowercase email
  - Lowercase LINE ID
  - Lowercase WeChat ID
  - WhatsApp number (E.164)

Output: .tmp/merged_contacts.json
"""

import json
from pathlib import Path
from datetime import datetime, timezone

TMP_DIR = Path(__file__).parent.parent / '.tmp'
OUTPUT_FILE = TMP_DIR / 'merged_contacts.json'

SOURCE_FILES = {
    'telegram':        TMP_DIR / 'telegram_raw.json',
    'telegram_casino': TMP_DIR / 'telegram_casino_raw.json',
    'line':            TMP_DIR / 'line_raw.json',
    'facebook':        TMP_DIR / 'facebook_raw.json',
    'google':          TMP_DIR / 'google_raw.json',
    'website':         TMP_DIR / 'website_raw.json',
    'tiktok':          TMP_DIR / 'tiktok_raw.json',
    'instagram':       TMP_DIR / 'instagram_raw.json',
    'whatsapp':        TMP_DIR / 'whatsapp_raw.json',
    'wechat':          TMP_DIR / 'wechat_raw.json',
}


def load_raw(path: Path) -> list[dict]:
    if not path.exists():
        print(f"  [Skip] {path.name} not found")
        return []
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    print(f"  Loaded {len(data)} records from {path.name}")
    return data


def _source_meta(record: dict) -> dict:
    return {
        'source_platform': record.get('source_platform', ''),
        'source_url':      record.get('source_url', ''),
        'profile_url':     record.get('profile_url', ''),
        'scraped_at':      record.get('scraped_at', ''),
        'name':            record.get('name'),
        'emails':          record.get('emails', []),
        'phones':          record.get('phones', []),
        'line_ids':        record.get('line_ids', []),
        'wechat_ids':      record.get('wechat_ids', []),
        'whatsapp_numbers': record.get('whatsapp_numbers', []),
    }


def _add_to_index(index: dict, key: str, entry_init: dict, source: dict):
    if not key:
        return
    if key not in index:
        index[key] = {**entry_init, 'sources': [], 'contact_count': 0,
                      'first_seen': source.get('scraped_at', '')}
    entry = index[key]
    entry['sources'].append(source)
    entry['contact_count'] += 1
    # best name: prefer longer non-null
    existing_name = entry.get('name')
    new_name = source.get('name')
    if new_name and (not existing_name or len(new_name) > len(existing_name)):
        entry['name'] = new_name


def build_phone_index(index: dict, phones: list[dict], source: dict):
    for phone in phones:
        key = phone['normalized']
        _add_to_index(index, key, {
            'type': 'phone', 'normalized': key,
            'raw_variants': set(), 'emails': set(), 'line_ids': set(),
            'wechat_ids': set(), 'name': source.get('name'),
        }, source)
        if key in index:
            index[key]['raw_variants'].add(phone['raw'])
            for e in source.get('emails', []):
                index[key]['emails'].add(e)
            for l in source.get('line_ids', []):
                index[key]['line_ids'].add(l)
            for w in source.get('wechat_ids', []):
                index[key]['wechat_ids'].add(w)


def build_email_index(index: dict, emails: list[str], source: dict):
    for email in emails:
        key = email.lower().strip()
        _add_to_index(index, key, {
            'type': 'email', 'email': key,
            'phones': set(), 'line_ids': set(), 'name': source.get('name'),
        }, source)
        if key in index:
            for p in source.get('phones', []):
                if p.get('normalized'):
                    index[key]['phones'].add(p['normalized'])
            for l in source.get('line_ids', []):
                index[key]['line_ids'].add(l)


def build_line_id_index(index: dict, line_ids: list[str], source: dict):
    for lid in line_ids:
        key = lid.lower().strip()
        _add_to_index(index, key, {
            'type': 'line_id', 'line_id': lid,
            'phones': set(), 'emails': set(), 'name': source.get('name'),
        }, source)
        if key in index:
            for p in source.get('phones', []):
                if p.get('normalized'):
                    index[key]['phones'].add(p['normalized'])
            for e in source.get('emails', []):
                index[key]['emails'].add(e)


def build_wechat_index(index: dict, wechat_ids: list[str], source: dict):
    for wid in wechat_ids:
        key = wid.lower().strip()
        _add_to_index(index, key, {
            'type': 'wechat_id', 'wechat_id': wid, 'name': source.get('name'),
        }, source)


def build_whatsapp_index(index: dict, wa_numbers: list[str], source: dict):
    for num in wa_numbers:
        key = num.strip()
        _add_to_index(index, key, {
            'type': 'whatsapp', 'normalized': key, 'name': source.get('name'),
        }, source)


def serialize_entry(entry: dict) -> dict:
    result = dict(entry)
    for field in ('raw_variants', 'emails', 'phones', 'line_ids', 'wechat_ids'):
        if field in result and isinstance(result[field], set):
            result[field] = sorted(result[field])
    # Deduplicate sources by (platform, url)
    seen_sources = set()
    unique_sources = []
    for s in result['sources']:
        key = (s.get('source_platform', ''), s.get('source_url', ''))
        if key not in seen_sources:
            seen_sources.add(key)
            unique_sources.append(s)
    result['sources'] = unique_sources
    result['platforms'] = sorted({s.get('source_platform', '') for s in unique_sources})
    return result


def main():
    TMP_DIR.mkdir(exist_ok=True)
    print("=== Merge Contacts ===\n")

    all_records = []
    for platform, path in SOURCE_FILES.items():
        records = load_raw(path)
        all_records.extend(records)

    print(f"\nTotal raw records: {len(all_records)}")

    phone_index:    dict[str, dict] = {}
    email_index:    dict[str, dict] = {}
    line_id_index:  dict[str, dict] = {}
    wechat_index:   dict[str, dict] = {}
    whatsapp_index: dict[str, dict] = {}

    for record in all_records:
        source = _source_meta(record)
        build_phone_index(phone_index, record.get('phones', []), source)
        build_email_index(email_index, record.get('emails', []), source)
        build_line_id_index(line_id_index, record.get('line_ids', []), source)
        build_wechat_index(wechat_index, record.get('wechat_ids', []), source)
        build_whatsapp_index(whatsapp_index, record.get('whatsapp_numbers', []), source)

    phone_contacts    = sorted([serialize_entry(e) for e in phone_index.values()],
                                key=lambda x: x['contact_count'], reverse=True)
    email_contacts    = sorted([serialize_entry(e) for e in email_index.values()],
                                key=lambda x: x['contact_count'], reverse=True)
    line_id_contacts  = sorted([serialize_entry(e) for e in line_id_index.values()],
                                key=lambda x: x['contact_count'], reverse=True)
    wechat_contacts   = sorted([serialize_entry(e) for e in wechat_index.values()],
                                key=lambda x: x['contact_count'], reverse=True)
    whatsapp_contacts = sorted([serialize_entry(e) for e in whatsapp_index.values()],
                                key=lambda x: x['contact_count'], reverse=True)

    output = {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'stats': {
            'total_raw_records':  len(all_records),
            'unique_phones':      len(phone_contacts),
            'unique_emails':      len(email_contacts),
            'unique_line_ids':    len(line_id_contacts),
            'unique_wechat_ids':  len(wechat_contacts),
            'unique_whatsapp':    len(whatsapp_contacts),
        },
        'phones':    phone_contacts,
        'emails':    email_contacts,
        'line_ids':  line_id_contacts,
        'wechat_ids': wechat_contacts,
        'whatsapp':  whatsapp_contacts,
    }

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\nResults:")
    print(f"  Unique phones:      {len(phone_contacts)}")
    print(f"  Unique emails:      {len(email_contacts)}")
    print(f"  Unique LINE IDs:    {len(line_id_contacts)}")
    print(f"  Unique WeChat IDs:  {len(wechat_contacts)}")
    print(f"  Unique WhatsApp:    {len(whatsapp_contacts)}")
    print(f"  Multi-platform:     "
          f"{sum(1 for p in phone_contacts if len(p['platforms']) > 1)} phones")
    print(f"\nSaved to: {OUTPUT_FILE}")


if __name__ == '__main__':
    main()
