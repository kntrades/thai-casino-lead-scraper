"""
export_contacts.py — Export merged contacts to Excel, CSV, and Google Sheets.

Reads .tmp/merged_contacts.json and exports to:
  1. .tmp/leads_YYYY-MM-DD.xlsx  (Excel, always created)
  2. .tmp/leads_YYYY-MM-DD.csv   (CSV)
  3. Google Sheets (optional — requires credentials.json + GOOGLE_SHEET_ID in .env)

Excel sheets: All Leads | Phones | Emails | LINE IDs | WeChat | WhatsApp | Stats
"""

import csv
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TMP_DIR    = Path(__file__).parent.parent / '.tmp'
INPUT_FILE = TMP_DIR / 'merged_contacts.json'
DATE_STR   = date.today().isoformat()
OUTPUT_XLSX = TMP_DIR / f'leads_{DATE_STR}.xlsx'
OUTPUT_CSV  = TMP_DIR / f'leads_{DATE_STR}.csv'

GOOGLE_SHEET_ID        = os.getenv('GOOGLE_SHEET_ID', '')
GOOGLE_CREDENTIALS_FILE = os.getenv('GOOGLE_CREDENTIALS_FILE', 'credentials.json')

# Column headers for the "All Leads" sheet
HEADERS = [
    'Name',
    'Type',
    'Phone (E.164)',
    'Phone (raw)',
    'Email',
    'LINE ID',
    'WeChat ID',
    'WhatsApp',
    'Profile URL',
    'Cross-linked',
    'Platforms',
    'Source URLs',
    'Times Found',
    'First Seen',
]


# ── Row flatteners ────────────────────────────────────────────────────────────

def flatten_phone(rec: dict) -> list:
    name = rec.get('name') or ''
    cross = ' | '.join(filter(None, [
        *rec.get('emails', []),
        *rec.get('line_ids', []),
    ]))
    return [
        name,
        'Phone',
        rec.get('normalized', ''),
        ' | '.join(rec.get('raw_variants', [])),
        '',
        '',
        '',
        '',
        _best_profile(rec),
        cross,
        ', '.join(rec.get('platforms', [])),
        ' | '.join(s.get('source_url', '') for s in rec.get('sources', [])),
        rec.get('contact_count', 1),
        rec.get('first_seen', ''),
    ]


def flatten_email(rec: dict) -> list:
    name = rec.get('name') or ''
    cross = ' | '.join(filter(None, [*rec.get('phones', []), *rec.get('line_ids', [])]))
    return [
        name,
        'Email',
        '',
        '',
        rec.get('email', ''),
        '',
        '',
        '',
        _best_profile(rec),
        cross,
        ', '.join(rec.get('platforms', [])),
        ' | '.join(s.get('source_url', '') for s in rec.get('sources', [])),
        rec.get('contact_count', 1),
        rec.get('first_seen', ''),
    ]


def flatten_line_id(rec: dict) -> list:
    name = rec.get('name') or ''
    cross = ' | '.join(filter(None, [*rec.get('phones', []), *rec.get('emails', [])]))
    return [
        name,
        'LINE ID',
        '',
        '',
        '',
        rec.get('line_id', ''),
        '',
        '',
        _best_profile(rec),
        cross,
        ', '.join(rec.get('platforms', [])),
        ' | '.join(s.get('source_url', '') for s in rec.get('sources', [])),
        rec.get('contact_count', 1),
        rec.get('first_seen', ''),
    ]


def flatten_wechat(rec: dict) -> list:
    name = rec.get('name') or ''
    return [
        name,
        'WeChat',
        '',
        '',
        '',
        '',
        rec.get('wechat_id', ''),
        '',
        _best_profile(rec),
        '',
        ', '.join(rec.get('platforms', [])),
        ' | '.join(s.get('source_url', '') for s in rec.get('sources', [])),
        rec.get('contact_count', 1),
        rec.get('first_seen', ''),
    ]


def flatten_whatsapp(rec: dict) -> list:
    name = rec.get('name') or ''
    return [
        name,
        'WhatsApp',
        rec.get('normalized', ''),
        '',
        '',
        '',
        '',
        rec.get('normalized', ''),
        _best_profile(rec),
        '',
        ', '.join(rec.get('platforms', [])),
        ' | '.join(s.get('source_url', '') for s in rec.get('sources', [])),
        rec.get('contact_count', 1),
        rec.get('first_seen', ''),
    ]


def _best_profile(rec: dict) -> str:
    """Return the best profile URL from sources."""
    for s in rec.get('sources', []):
        url = s.get('profile_url') or s.get('source_url', '')
        if url:
            return url
    return ''


# ── Excel export ──────────────────────────────────────────────────────────────

def export_excel(data: dict, phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        print("[Excel] openpyxl not installed")
        return

    wb = Workbook()

    HEADER_FONT  = Font(bold=True, color='FFFFFF', size=11)
    HEADER_FILL  = PatternFill('solid', fgColor='1F4E79')
    PHONE_FILL   = PatternFill('solid', fgColor='E2EFDA')
    EMAIL_FILL   = PatternFill('solid', fgColor='DDEBF7')
    LINE_FILL    = PatternFill('solid', fgColor='FFF2CC')
    WECHAT_FILL  = PatternFill('solid', fgColor='FFE4B5')
    WA_FILL      = PatternFill('solid', fgColor='D5F5E3')
    ALT_FILL     = PatternFill('solid', fgColor='F2F2F2')
    THIN = Side(style='thin', color='CCCCCC')
    BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

    TYPE_FILL = {
        'Phone': PHONE_FILL, 'Email': EMAIL_FILL, 'LINE ID': LINE_FILL,
        'WeChat': WECHAT_FILL, 'WhatsApp': WA_FILL,
    }

    def style_ws(ws, rows_with_type, headers):
        ws.append(headers)
        for col in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = BORDER
        ws.row_dimensions[1].height = 22

        for i, row in enumerate(rows_with_type, 2):
            ws.append(row)
            row_type = row[1] if len(row) > 1 else ''
            fill = TYPE_FILL.get(row_type, ALT_FILL if i % 2 == 0 else None)
            for col in range(1, len(headers) + 1):
                cell = ws.cell(row=i, column=col)
                if fill:
                    cell.fill = fill
                cell.border = BORDER
                cell.alignment = Alignment(vertical='center', wrap_text=False)

        for col_cells in ws.columns:
            max_len = max((len(str(c.value or '')) for c in col_cells), default=10)
            ws.column_dimensions[get_column_letter(col_cells[0].column)].width = max(10, min(max_len + 2, 50))
        ws.freeze_panes = 'A2'

    # All Leads
    ws_all = wb.active
    ws_all.title = 'All Leads'
    all_rows = phone_rows + email_rows + line_id_rows + wechat_rows + wa_rows
    style_ws(ws_all, all_rows, HEADERS)

    # Phones
    ws_phones = wb.create_sheet('Phones')
    ph_headers = ['Name', 'Phone (E.164)', 'Phone (raw)', 'Cross-linked',
                  'Profile URL', 'Platforms', 'Source URLs', 'Times Found', 'First Seen']
    phone_slim = [[r[0], r[2], r[3], r[9], r[8], r[10], r[11], r[12], r[13]] for r in phone_rows]
    style_ws(ws_phones, [[*row[:1], 'Phone', *row[1:]] for row in phone_slim], ['Name', 'Type'] + ph_headers[1:])

    # Emails
    ws_emails = wb.create_sheet('Emails')
    em_headers = ['Name', 'Email', 'Cross-linked', 'Profile URL',
                  'Platforms', 'Source URLs', 'Times Found', 'First Seen']
    email_slim = [[r[0], r[4], r[9], r[8], r[10], r[11], r[12], r[13]] for r in email_rows]
    style_ws(ws_emails, [[*row[:1], 'Email', *row[1:]] for row in email_slim], ['Name', 'Type'] + em_headers[1:])

    # LINE IDs
    ws_line = wb.create_sheet('LINE IDs')
    line_headers = ['Name', 'LINE ID', 'Cross-linked', 'Profile URL',
                    'Platforms', 'Source URLs', 'Times Found', 'First Seen']
    line_slim = [[r[0], r[5], r[9], r[8], r[10], r[11], r[12], r[13]] for r in line_id_rows]
    style_ws(ws_line, [[*row[:1], 'LINE ID', *row[1:]] for row in line_slim], ['Name', 'Type'] + line_headers[1:])

    # WeChat
    ws_wechat = wb.create_sheet('WeChat')
    wechat_headers = ['Name', 'WeChat ID', 'Profile URL',
                      'Platforms', 'Source URLs', 'Times Found', 'First Seen']
    wechat_slim = [[r[0], r[6], r[8], r[10], r[11], r[12], r[13]] for r in wechat_rows]
    style_ws(ws_wechat, [[*row[:1], 'WeChat', *row[1:]] for row in wechat_slim], ['Name', 'Type'] + wechat_headers[1:])

    # WhatsApp
    ws_wa = wb.create_sheet('WhatsApp')
    wa_headers = ['Name', 'WhatsApp Number', 'Profile URL',
                  'Platforms', 'Source URLs', 'Times Found', 'First Seen']
    wa_slim = [[r[0], r[7], r[8], r[10], r[11], r[12], r[13]] for r in wa_rows]
    style_ws(ws_wa, [[*row[:1], 'WhatsApp', *row[1:]] for row in wa_slim], ['Name', 'Type'] + wa_headers[1:])

    # Stats
    ws_stats = wb.create_sheet('Stats')
    ws_stats.column_dimensions['A'].width = 35
    ws_stats.column_dimensions['B'].width = 20
    stats = data.get('stats', {})
    stat_rows = [
        ['Thai Casino & Sports Lead Scraper — Summary', ''],
        ['', ''],
        ['Generated at', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
        ['', ''],
        ['Metric', 'Value'],
        ['Total raw records',   stats.get('total_raw_records', 0)],
        ['Unique phones',       stats.get('unique_phones', 0)],
        ['Unique emails',       stats.get('unique_emails', 0)],
        ['Unique LINE IDs',     stats.get('unique_line_ids', 0)],
        ['Unique WeChat IDs',   stats.get('unique_wechat_ids', 0)],
        ['Unique WhatsApp',     stats.get('unique_whatsapp', 0)],
        ['Total unique leads',  sum(len(x) for x in [phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows])],
        ['', ''],
        ['Platform Breakdown', ''],
    ]
    platform_counts: dict[str, int] = {}
    for row in all_rows:
        for p in row[10].split(', '):
            p = p.strip()
            if p:
                platform_counts[p] = platform_counts.get(p, 0) + 1
    for platform, count in sorted(platform_counts.items(), key=lambda x: -x[1]):
        stat_rows.append([f'  {platform.capitalize()}', count])

    for r_idx, row in enumerate(stat_rows, 1):
        ws_stats.append(row)
        if row[0] in ('Thai Casino & Sports Lead Scraper — Summary', 'Metric', 'Platform Breakdown'):
            ws_stats.cell(row=r_idx, column=1).font = Font(bold=True, size=11)

    wb.save(OUTPUT_XLSX)
    print(f"Excel saved: {OUTPUT_XLSX}")
    total = len(all_rows)
    print(f"  Sheets: All Leads ({total}), Phones ({len(phone_rows)}), "
          f"Emails ({len(email_rows)}), LINE IDs ({len(line_id_rows)}), "
          f"WeChat ({len(wechat_rows)}), WhatsApp ({len(wa_rows)}), Stats")


# ── CSV export ────────────────────────────────────────────────────────────────

def export_csv(phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows):
    all_rows = phone_rows + email_rows + line_id_rows + wechat_rows + wa_rows
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(HEADERS)
        for row in all_rows:
            writer.writerow(row)
    print(f"CSV saved:   {OUTPUT_CSV}")


# ── Google Sheets export ──────────────────────────────────────────────────────

def export_google_sheets(phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows):
    if not GOOGLE_SHEET_ID:
        print("[Google Sheets] Skipped — GOOGLE_SHEET_ID not set in .env")
        return
    creds_path = Path(GOOGLE_CREDENTIALS_FILE)
    if not creds_path.exists():
        print(f"[Google Sheets] Skipped — {GOOGLE_CREDENTIALS_FILE} not found")
        return
    try:
        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ['https://www.googleapis.com/auth/spreadsheets',
                  'https://www.googleapis.com/auth/drive']
        creds = Credentials.from_service_account_file(str(creds_path), scopes=scopes)
        gc = gspread.authorize(creds)
        sh = gc.open_by_key(GOOGLE_SHEET_ID)

        try:
            ws = sh.worksheet('Leads')
        except Exception:
            ws = sh.add_worksheet(title='Leads', rows='5000', cols='20')

        all_rows = phone_rows + email_rows + line_id_rows + wechat_rows + wa_rows
        ws.clear()
        ws.update([HEADERS] + all_rows)
        print(f"Google Sheet updated: https://docs.google.com/spreadsheets/d/{GOOGLE_SHEET_ID}")

    except ImportError:
        print("[Google Sheets] gspread not installed")
    except Exception as e:
        print(f"[Google Sheets] Error: {e}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    if not INPUT_FILE.exists():
        print(f"ERROR: {INPUT_FILE} not found. Run merge_contacts.py first.")
        sys.exit(1)

    print("=== Export Contacts ===\n")
    TMP_DIR.mkdir(exist_ok=True)

    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)

    stats = data.get('stats', {})
    print(f"Input:")
    print(f"  Raw records:    {stats.get('total_raw_records', '?')}")
    print(f"  Unique phones:  {stats.get('unique_phones', '?')}")
    print(f"  Unique emails:  {stats.get('unique_emails', '?')}")
    print(f"  Unique LINE:    {stats.get('unique_line_ids', '?')}")
    print(f"  Unique WeChat:  {stats.get('unique_wechat_ids', '?')}")
    print(f"  Unique WA:      {stats.get('unique_whatsapp', '?')}\n")

    phone_rows   = [flatten_phone(r)    for r in data.get('phones', [])]
    email_rows   = [flatten_email(r)    for r in data.get('emails', [])]
    line_id_rows = [flatten_line_id(r)  for r in data.get('line_ids', [])]
    wechat_rows  = [flatten_wechat(r)   for r in data.get('wechat_ids', [])]
    wa_rows      = [flatten_whatsapp(r) for r in data.get('whatsapp', [])]

    total = len(phone_rows) + len(email_rows) + len(line_id_rows) + len(wechat_rows) + len(wa_rows)
    print(f"Total rows: {total}\n")

    export_excel(data, phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows)
    export_csv(phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows)
    export_google_sheets(phone_rows, email_rows, line_id_rows, wechat_rows, wa_rows)

    print("\nDone.")


if __name__ == '__main__':
    main()
