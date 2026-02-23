"""
extract_contacts.py — Shared contact extraction utility.

Extracts from raw text: Thai phone numbers, emails, LINE IDs, WeChat IDs,
WhatsApp numbers (from wa.me links), and display names.

Used by all scraper tools as a common dependency.
"""

import re
from datetime import datetime, timezone


# ── Email ─────────────────────────────────────────────────────────────────────

EMAIL_PATTERN = re.compile(
    r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}',
    re.IGNORECASE
)


# ── LINE ID ───────────────────────────────────────────────────────────────────

LINE_ID_PATTERNS = [
    # line.me/ti/p/~username or line.me/R/ti/p/@username
    re.compile(r'line\.me/(?:R/)?ti/p/[~@]?([\w.\-]{4,30})', re.IGNORECASE),
    # "Line: @username" / "ไลน์: @username" / "LINE ID: @username"
    re.compile(r'(?:line|ไลน์|ไลน์ไอดี|line\s*id)\s*[:\s]*@([a-zA-Z0-9._\-]{4,30})', re.IGNORECASE),
    # Add friend "@username" near line keyword (@ required)
    re.compile(r'(?:add|เพิ่มเพื่อน|ติดต่อ|contact)\s*[:\s]*@([a-zA-Z0-9._\-]{4,30})', re.IGNORECASE),
]

LINE_ID_BLOCKLIST = {
    'openchat', 'tiktokth', 'line', 'lineapp', 'lineid', 'line_id',
    'facebook', 'instagram', 'youtube', 'twitter', 'tiktok',
    'official', 'support', 'addline', 'addfriend',
}


# ── WeChat ID ─────────────────────────────────────────────────────────────────

WECHAT_PATTERNS = [
    re.compile(r'微信号?\s*[：:]\s*([\w\-\.]{4,30})', re.IGNORECASE),
    re.compile(r'(?:wechat|微信)\s*(?:id|ID)?\s*[：:\s]+([a-zA-Z0-9_\-\.]{4,30})', re.IGNORECASE),
    re.compile(r'wx\s*[：:]\s*([\w\-\.]{4,30})', re.IGNORECASE),
]

WECHAT_BLOCKLIST = {'wechat', 'wechatid', 'id', 'com', 'org', 'app', 'line'}


# ── WhatsApp ──────────────────────────────────────────────────────────────────

# wa.me/66812345678 or api.whatsapp.com/send?phone=66812345678
WHATSAPP_URL_PATTERN = re.compile(
    r'(?:wa\.me|api\.whatsapp\.com/send\?phone=)[/]?(\d{7,15})',
    re.IGNORECASE
)


# ── Thai phone ────────────────────────────────────────────────────────────────

THAI_PHONE_PATTERNS = [
    # +66 international format
    re.compile(r'\+66[\s\-\.]?[0-9]{1,2}[\s\-\.]?\d{3,4}[\s\-\.]?\d{4}'),
    # 0066 international format
    re.compile(r'0066[\s\-\.]?[0-9]{1,2}[\s\-\.]?\d{3,4}[\s\-\.]?\d{4}'),
    # Local 10-digit mobile: 06x, 08x, 09x
    re.compile(r'0[689]\d[\s\-\.]?\d{3,4}[\s\-\.]?\d{4}'),
    # Bangkok landline 9-digit: 02-xxx-xxxx
    re.compile(r'02[\s\-\.]?\d{3}[\s\-\.]?\d{4}'),
    # Provincial landline: 03x-07x
    re.compile(r'0[3-7]\d[\s\-\.]?\d{3}[\s\-\.]?\d{3,4}'),
]


# ── Name extraction ───────────────────────────────────────────────────────────

# Suffixes to strip from social media page titles
TITLE_SUFFIXES = [
    r'\s*[|\-–—•]\s*TikTok$',
    r'\s*[|\-–—•]\s*Instagram$',
    r'\s*[|\-–—•]\s*Facebook$',
    r'\s*[|\-–—•]\s*YouTube$',
    r'\s*[|\-–—•]\s*Twitter$',
    r'\s*[|\-–—•]\s*LINE$',
    r'\s*•\s*Instagram photos and videos$',
    r'\s*\(@\w+\).*$',     # strip (@handle) and everything after
    r'\s*-\s*Overview$',
    r'\s*\| Profile$',
]

TITLE_SUFFIX_RE = re.compile('|'.join(TITLE_SUFFIXES), re.IGNORECASE)

# Thai name patterns in body text
THAI_NAME_PATTERNS = [
    re.compile(r'(?:ชื่อ|name)\s*[:\s]+([^\n\|,]{2,40})', re.IGNORECASE),
    re.compile(r'(?:ผู้ติดต่อ|contact person)\s*[:\s]+([^\n\|,]{2,40})', re.IGNORECASE),
]


def extract_name_from_title(title: str) -> str | None:
    """Strip platform suffixes from page title to get a display name."""
    if not title:
        return None
    name = TITLE_SUFFIX_RE.sub('', title).strip()
    # Reject if too long, looks like a full sentence, or is just numbers
    if not name or len(name) > 60 or name.isdigit():
        return None
    return name


def extract_name_from_text(text: str) -> str | None:
    """Extract a name from body text using Thai/English name patterns."""
    for pat in THAI_NAME_PATTERNS:
        m = pat.search(text)
        if m:
            name = m.group(1).strip()
            if 2 <= len(name) <= 40:
                return name
    return None


# ── Core extractors ───────────────────────────────────────────────────────────

def extract_emails(text: str) -> list[str]:
    found = EMAIL_PATTERN.findall(text)
    return list({e.lower() for e in found})


def extract_thai_phones(text: str) -> list[dict]:
    results = []
    seen_normalized = set()
    for pattern in THAI_PHONE_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group()
            normalized = normalize_phone(raw)
            if normalized and normalized not in seen_normalized:
                seen_normalized.add(normalized)
                results.append({"raw": raw.strip(), "normalized": normalized})
    return results


def normalize_phone(raw: str) -> str:
    digits = re.sub(r'\D', '', raw)
    if not digits:
        return ''
    if digits.startswith('0066'):
        digits = digits[4:]
    elif digits.startswith('66') and len(digits) >= 11:
        digits = digits[2:]
    if digits.startswith('0'):
        digits = digits[1:]
    if len(digits) < 8 or len(digits) > 9:
        return ''
    return f'+66{digits}'


def extract_line_ids(text: str) -> list[str]:
    found = set()
    for pattern in LINE_ID_PATTERNS:
        for match in pattern.finditer(text):
            lid = match.group(1).strip().lstrip('@')
            if lid and lid.lower() not in LINE_ID_BLOCKLIST:
                found.add(lid)
    return sorted(found)


def extract_wechat_ids(text: str) -> list[str]:
    found = set()
    for pattern in WECHAT_PATTERNS:
        for match in pattern.finditer(text):
            wid = match.group(1).strip()
            if wid and wid.lower() not in WECHAT_BLOCKLIST:
                found.add(wid)
    return sorted(found)


def extract_whatsapp_numbers(text: str) -> list[str]:
    """Extract phone numbers from wa.me and api.whatsapp.com links."""
    found = set()
    for match in WHATSAPP_URL_PATTERN.finditer(text):
        digits = match.group(1)
        # Normalize: ensure +66 prefix
        if digits.startswith('66') and len(digits) >= 11:
            found.add(f'+{digits}')
        elif digits.startswith('0') and len(digits) >= 9:
            found.add(f'+66{digits[1:]}')
        elif len(digits) >= 8:
            found.add(f'+{digits}')
    return sorted(found)


def extract_all(
    text: str,
    source_url: str = '',
    platform: str = '',
    page_title: str = '',
) -> dict:
    """
    Extract all contacts from text.

    Returns:
        {
            "name": str | None,
            "emails": [...],
            "phones": [{"raw": ..., "normalized": ...}],
            "line_ids": [...],
            "wechat_ids": [...],
            "whatsapp_numbers": [...],
            "profile_url": source_url,
            "source_url": ...,
            "source_platform": ...,
            "scraped_at": ISO8601
        }
    """
    name = extract_name_from_title(page_title) or extract_name_from_text(text)

    return {
        "name": name,
        "emails": extract_emails(text),
        "phones": extract_thai_phones(text),
        "line_ids": extract_line_ids(text),
        "wechat_ids": extract_wechat_ids(text),
        "whatsapp_numbers": extract_whatsapp_numbers(text),
        "profile_url": source_url,
        "source_url": source_url,
        "source_platform": platform,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }


# ── CLI test ──────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    samples = [
        ("ติดต่อได้ที่ contact@thaisport.co.th หรือโทร 081-234-5678", ""),
        ("Line: @thaisport | Tel: +66 89 123 4567 | Email: admin@ballsod.com", ""),
        ("WeChat: thaisport888 | 微信: casino_agent99", ""),
        ("wa.me/66812345678 หรือ WhatsApp: api.whatsapp.com/send?phone=66891234567", ""),
        ("ชื่อ: สมชาย ใจดี | เบอร์: 0921234567", ""),
        ("ดูบอลสดฟรีทุกแมตช์ ไม่มีโฆษณา", "สมชาย | TikTok"),
    ]

    print("=== extract_contacts.py test ===\n")
    for text, title in samples:
        r = extract_all(text, source_url="https://example.com", platform="test", page_title=title)
        print(f"Text:    {text[:60]}")
        print(f"Title:   {title}")
        print(f"Name:    {r['name']}")
        print(f"Phones:  {r['phones']}")
        print(f"Emails:  {r['emails']}")
        print(f"LINE:    {r['line_ids']}")
        print(f"WeChat:  {r['wechat_ids']}")
        print(f"WA:      {r['whatsapp_numbers']}")
        print()
