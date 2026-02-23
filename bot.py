"""
bot.py — Thai Casino Lead Scraper Bot

Runs all scrapers → merge → export to Google Sheets.

Usage:
    python -X utf8 bot.py                     # Run everything
    python -X utf8 bot.py --skip-tiktok       # Skip TikTok
    python -X utf8 bot.py --skip-instagram    # Skip Instagram
    python -X utf8 bot.py --only-merge        # Merge + export only
    python -X utf8 bot.py --only-dm           # DM all leads (skips scraping)
"""

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TOOLS_DIR = Path(__file__).parent / 'tools'
DM_DIR    = Path(__file__).parent / 'dm'
TMP_DIR   = Path(__file__).parent / '.tmp'

SCRAPER_STEPS = [
    {
        'name': 'Telegram Sports',
        'script': TOOLS_DIR / 'scrape_telegram.py',
        'env_check': ['TELEGRAM_API_ID', 'TELEGRAM_API_HASH', 'TELEGRAM_PHONE'],
        'skip_flag': 'skip_telegram',
        'output': TMP_DIR / 'telegram_raw.json',
    },
    {
        'name': 'Telegram Casino',
        'script': TOOLS_DIR / 'scrape_telegram_casino.py',
        'env_check': ['TELEGRAM_API_ID', 'TELEGRAM_API_HASH', 'TELEGRAM_PHONE'],
        'skip_flag': 'skip_casino',
        'output': TMP_DIR / 'telegram_casino_raw.json',
    },
    {
        'name': 'LINE',
        'script': TOOLS_DIR / 'scrape_line.py',
        'env_check': [],
        'skip_flag': 'skip_line',
        'output': TMP_DIR / 'line_raw.json',
    },
    {
        'name': 'Facebook',
        'script': TOOLS_DIR / 'scrape_facebook.py',
        'env_check': [],
        'skip_flag': 'skip_fb',
        'output': TMP_DIR / 'facebook_raw.json',
    },
    {
        'name': 'Google (Firecrawl)',
        'script': TOOLS_DIR / 'scrape_google.py',
        'env_check': ['FIRECRAWL_API_KEY'],
        'skip_flag': 'skip_google',
        'output': TMP_DIR / 'google_raw.json',
    },
    {
        'name': 'Website (Firecrawl)',
        'script': TOOLS_DIR / 'scrape_website.py',
        'env_check': ['FIRECRAWL_API_KEY'],
        'skip_flag': 'skip_website',
        'output': TMP_DIR / 'website_raw.json',
    },
    {
        'name': 'TikTok',
        'script': TOOLS_DIR / 'scrape_tiktok.py',
        'env_check': [],
        'skip_flag': 'skip_tiktok',
        'output': TMP_DIR / 'tiktok_raw.json',
    },
    {
        'name': 'Instagram',
        'script': TOOLS_DIR / 'scrape_instagram.py',
        'env_check': [],
        'skip_flag': 'skip_instagram',
        'output': TMP_DIR / 'instagram_raw.json',
    },
    {
        'name': 'WhatsApp',
        'script': TOOLS_DIR / 'scrape_whatsapp.py',
        'env_check': [],
        'skip_flag': 'skip_whatsapp',
        'output': TMP_DIR / 'whatsapp_raw.json',
    },
    {
        'name': 'WeChat',
        'script': TOOLS_DIR / 'scrape_wechat.py',
        'env_check': [],
        'skip_flag': 'skip_wechat',
        'output': TMP_DIR / 'wechat_raw.json',
    },
]

POST_STEPS = [
    {
        'name': 'Merge & Deduplicate',
        'script': TOOLS_DIR / 'merge_contacts.py',
        'env_check': [],
    },
    {
        'name': 'Export to Excel + Google Sheets',
        'script': TOOLS_DIR / 'export_contacts.py',
        'env_check': [],
    },
]


def banner(text: str, char: str = '=', width: int = 65):
    line = char * width
    print(f"\n{line}\n  {text}\n{line}")


def step_header(n: int, total: int, name: str):
    print(f"\n{'─' * 65}\n  Step {n}/{total}: {name}\n{'─' * 65}")


def check_env(var_names: list[str]) -> list[str]:
    from dotenv import load_dotenv
    load_dotenv()
    return [v for v in var_names if not os.getenv(v)]


def run_script(script_path: Path) -> bool:
    start = time.time()
    env = os.environ.copy()
    env['PYTHONUTF8'] = '1'
    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(Path(__file__).parent),
        env=env,
    )
    elapsed = time.time() - start
    print(f"\n  Finished in {elapsed:.1f}s — exit code: {result.returncode}")
    return result.returncode == 0


def parse_args():
    parser = argparse.ArgumentParser(
        description='Thai Casino Lead Scraper Bot',
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument('--skip-telegram',  action='store_true', help='Skip Telegram sports')
    parser.add_argument('--skip-casino',    action='store_true', help='Skip Telegram casino')
    parser.add_argument('--skip-line',      action='store_true', help='Skip LINE scraper')
    parser.add_argument('--skip-fb',        action='store_true', help='Skip Facebook scraper')
    parser.add_argument('--skip-google',    action='store_true', help='Skip Google/Firecrawl search')
    parser.add_argument('--skip-website',   action='store_true', help='Skip website Firecrawl crawl')
    parser.add_argument('--skip-tiktok',    action='store_true', help='Skip TikTok scraper')
    parser.add_argument('--skip-instagram', action='store_true', help='Skip Instagram scraper')
    parser.add_argument('--skip-whatsapp',  action='store_true', help='Skip WhatsApp scraper')
    parser.add_argument('--skip-wechat',    action='store_true', help='Skip WeChat scraper')
    parser.add_argument('--only-merge',     action='store_true', help='Skip all scrapers, just merge + export')
    parser.add_argument('--only-dm',        action='store_true', help='Skip scraping, run DM bot only')
    return parser.parse_args()


def main():
    args = parse_args()
    TMP_DIR.mkdir(exist_ok=True)

    banner(f"Thai Casino Lead Scraper — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("\nPlatforms: Telegram, LINE, Facebook, Google, Website, TikTok, Instagram, WhatsApp, WeChat")
    print("Output:    Google Sheets + Excel (.xlsx)\n")

    skipped = []
    failed = []
    succeeded = []

    if args.only_dm:
        print("  [--only-dm] Running DM bot only.")
        dm_script = Path(__file__).parent / 'dm_bot.py'
        if dm_script.exists():
            run_script(dm_script)
        else:
            print(f"  ERROR: {dm_script} not found")
        return

    # ── Scraper steps ─────────────────────────────────────────────────────
    if not args.only_merge:
        total_scrapers = len(SCRAPER_STEPS)
        for i, step in enumerate(SCRAPER_STEPS, 1):
            step_header(i, total_scrapers + len(POST_STEPS), f"Scrape {step['name']}")

            flag = step['skip_flag'].replace('-', '_')
            if getattr(args, flag, False):
                print(f"  [Skipped] --{step['skip_flag']} flag set")
                skipped.append(step['name'])
                continue

            missing = check_env(step['env_check'])
            if missing:
                print(f"  [Skipped] Missing .env vars: {', '.join(missing)}")
                skipped.append(step['name'])
                continue

            ok = run_script(step['script'])
            if ok:
                succeeded.append(step['name'])
            else:
                print(f"  [Warning] {step['name']} failed — continuing")
                failed.append(step['name'])
    else:
        print("  [--only-merge] Skipping all scrapers.\n")

    # ── Post-processing ───────────────────────────────────────────────────
    offset = 0 if args.only_merge else len(SCRAPER_STEPS)
    for j, step in enumerate(POST_STEPS, offset + 1):
        step_header(j, offset + len(POST_STEPS), step['name'])
        ok = run_script(step['script'])
        if ok:
            succeeded.append(step['name'])
        else:
            print(f"  [Error] {step['name']} failed")
            failed.append(step['name'])

    # ── Summary ───────────────────────────────────────────────────────────
    banner("Bot Complete — Summary")
    if succeeded:
        print(f"\n  Completed: {', '.join(succeeded)}")
    if skipped:
        print(f"  Skipped:   {', '.join(skipped)}")
    if failed:
        print(f"  Failed:    {', '.join(failed)}")

    excel_files = sorted(TMP_DIR.glob('leads_*.xlsx'), reverse=True)
    if excel_files:
        print(f"\n  Excel: {excel_files[0]}")
    print()


if __name__ == '__main__':
    main()
