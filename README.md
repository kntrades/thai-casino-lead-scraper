# Thai Casino Lead Scraper

Multi-platform lead scraper for Thai casino/sports betting affiliate contacts.

## Platforms

| Platform | Scraper | Contacts |
|---|---|---|
| Telegram groups/channels | `tools/scrape_telegram.py` + `scrape_telegram_casino.py` | Phone, Email, LINE ID |
| LINE OpenChat + casino sites | `tools/scrape_line.py` | Phone, Email, LINE ID |
| Facebook public pages | `tools/scrape_facebook.py` | Phone, Email, Name |
| Google / websites (Firecrawl) | `tools/scrape_google.py` + `scrape_website.py` | Phone, Email, LINE ID, Name |
| TikTok profiles | `tools/scrape_tiktok.py` | Phone, Email, LINE ID, Name |
| Instagram profiles | `tools/scrape_instagram.py` | Phone, Email, LINE ID, Name |
| WhatsApp (wa.me links) | `tools/scrape_whatsapp.py` | Phone |
| WeChat | `tools/scrape_wechat.py` | WeChat ID |

## Auto DM

| Platform | Module | Notes |
|---|---|---|
| Telegram | `dm/dm_telegram.py` | Safe — uses MTProto session |
| WhatsApp | `dm/dm_whatsapp.py` | Use secondary number — ban risk |
| LINE | `dm/dm_line.py` | Requires LINE login session |
| Instagram | `dm/dm_instagram.py` | HIGH BAN RISK — max 5/day |
| Facebook | `dm/dm_facebook.py` | HIGH BAN RISK — max 5/day |
| TikTok | `dm/dm_tiktok.py` | Requires mutual follow to DM |

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt
playwright install chromium

# 2. Configure credentials
cp .env.example .env
# Edit .env with your API keys

# 3. Copy your Google service account credentials
cp /path/to/credentials.json .
```

## Usage

```bash
# Run all scrapers → merge → export to Google Sheets
python -X utf8 bot.py

# Skip specific scrapers
python -X utf8 bot.py --skip-instagram --skip-tiktok

# Only merge + export existing raw data
python -X utf8 bot.py --only-merge

# Run DM bot
python -X utf8 dm_bot.py --platform telegram --dry-run   # preview
python -X utf8 dm_bot.py --platform telegram              # send
python -X utf8 dm_bot.py --platform all                   # all platforms
```

## Output

- `.tmp/leads_YYYY-MM-DD.xlsx` — Excel workbook (All Leads, Phones, Emails, LINE IDs, WeChat, Stats)
- `.tmp/leads_YYYY-MM-DD.csv` — CSV version
- Google Sheets — live updated after each run

## Important Notes

- Always run with `python -X utf8` on Windows for Thai character support
- First Telegram run will prompt for SMS verification code
- Instagram/Facebook/TikTok DM is HIGH BAN RISK — use secondary accounts
- WhatsApp DM requires QR code scan on first run
- WeChat scraping is limited (low yield expected)
