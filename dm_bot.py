"""
dm_bot.py — Multi-platform DM orchestrator.

Sends DMs to all scraped leads via one or more platforms.
Reads from .tmp/merged_contacts.json. Tracks sent status per-platform in .tmp/dm_*_log.json.

Usage:
    python -X utf8 dm_bot.py --platform telegram          # Telegram only
    python -X utf8 dm_bot.py --platform whatsapp          # WhatsApp only
    python -X utf8 dm_bot.py --platform line              # LINE only
    python -X utf8 dm_bot.py --platform instagram         # Instagram only
    python -X utf8 dm_bot.py --platform facebook          # Facebook only
    python -X utf8 dm_bot.py --platform tiktok            # TikTok only
    python -X utf8 dm_bot.py --platform all               # All platforms
    python -X utf8 dm_bot.py --platform all --dry-run     # Preview all
    python -X utf8 dm_bot.py --platform all --limit 3     # 3 DMs per platform
"""

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
DM_DIR     = SCRIPT_DIR / 'dm'

PLATFORMS = {
    'telegram':  DM_DIR / 'dm_telegram.py',
    'whatsapp':  DM_DIR / 'dm_whatsapp.py',
    'line':      DM_DIR / 'dm_line.py',
    'instagram': DM_DIR / 'dm_instagram.py',
    'facebook':  DM_DIR / 'dm_facebook.py',
    'tiktok':    DM_DIR / 'dm_tiktok.py',
}

BAN_RISK = {
    'telegram':  'LOW   — MTProto session, 30/day',
    'whatsapp':  'MED   — use secondary number, 20/day',
    'line':      'LOW   — LINE session, 20/day',
    'instagram': 'HIGH  — use secondary account, 5/day',
    'facebook':  'HIGH  — use secondary account, 5/day',
    'tiktok':    'HIGH  — mutual follow required, 5/day',
}


def run_dm_module(platform: str, dry_run: bool, limit: int | None) -> int:
    """Run a single DM module as subprocess. Returns exit code."""
    script = PLATFORMS[platform]
    if not script.exists():
        print(f"  [Error] DM module not found: {script}")
        return 1

    cmd = [sys.executable, '-X', 'utf8', str(script)]
    if dry_run:
        cmd.append('--dry-run')
    if limit is not None:
        cmd.extend(['--limit', str(limit)])

    print(f"\n{'='*50}")
    print(f"Platform: {platform.upper()}")
    print(f"Risk:     {BAN_RISK.get(platform, '?')}")
    print(f"{'='*50}")

    result = subprocess.run(cmd, cwd=str(SCRIPT_DIR))
    return result.returncode


def main():
    parser = argparse.ArgumentParser(
        description='Multi-platform DM Bot — sends leads messages across all platforms'
    )
    parser.add_argument(
        '--platform',
        required=True,
        choices=list(PLATFORMS.keys()) + ['all'],
        help='Platform to DM (or "all" for every platform)',
    )
    parser.add_argument('--dry-run', action='store_true', help='Preview without sending')
    parser.add_argument('--limit', type=int, default=None, help='Max DMs per platform')
    args = parser.parse_args()

    platforms = list(PLATFORMS.keys()) if args.platform == 'all' else [args.platform]

    print("=" * 60)
    print("  Multi-Platform DM Bot")
    print("=" * 60)
    print(f"Mode:      {'DRY RUN' if args.dry_run else 'LIVE ⚠️'}")
    print(f"Platforms: {', '.join(p.upper() for p in platforms)}")
    if args.limit:
        print(f"Limit:     {args.limit} per platform")
    print()

    if not args.dry_run and args.platform == 'all':
        print("⚠️  WARNING: You are about to DM leads on ALL platforms in LIVE mode.")
        print("    Instagram/Facebook/TikTok carry HIGH ban risk.")
        confirm = input("    Type 'yes' to confirm: ").strip().lower()
        if confirm != 'yes':
            print("Aborted.")
            return

    results = {}
    for platform in platforms:
        code = run_dm_module(platform, args.dry_run, args.limit)
        results[platform] = 'OK' if code == 0 else f'ERROR (exit {code})'

    print("\n" + "=" * 60)
    print("  Summary")
    print("=" * 60)
    for platform, status in results.items():
        print(f"  {platform:<12} {status}")
    print()


if __name__ == '__main__':
    main()
