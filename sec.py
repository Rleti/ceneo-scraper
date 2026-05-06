import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
import config


def run(df: pd.DataFrame):
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_file(config.SERVICE_ACCOUNT_FILE, scopes=scopes)
    client = gspread.authorize(creds)

    sheet = client.open_by_key(config.SPREADSHEET_KEY)
    worksheet = sheet.worksheet(config.WORKSHEET_NAME)

    # Загружаем только колонку B (ссылки) — намного быстрее чем get_all_values()
    col_b = worksheet.col_values(2)
    existing_links = {link.strip() for link in col_b[1:] if link.strip()}

    start_row = None
    for i in range(config.MIN_START_ROW - 1, len(col_b)):
        if not col_b[i].strip():
            start_row = i + 1
            break
    if start_row is None:
        start_row = len(col_b) + 1

    print(f"Вставка начнётся со строки: {start_row}")

    df = df[df[config.EXCEL_LINK_COL].notna()].copy()
    df = df.fillna("")

    if config.EXCEL_MODEL_COL not in df.columns:
        df[config.EXCEL_MODEL_COL] = ""

    print(f"Строк для загрузки: {len(df)} | Уже в таблице: {len(existing_links)}")

    def safe(val):
        return "" if (isinstance(val, float) and val != val) else val

    rows_to_insert = [
        [
            "",
            str(row[config.EXCEL_LINK_COL]).strip(),
            safe(row[config.EXCEL_NAME_PL_COL]),
            "",
            safe(row[config.EXCEL_MODEL_COL]),
            "",
            safe(row[config.EXCEL_PRICE_COL]),
            "",
            ""
        ]
        for _, row in df.iterrows()
        if str(row[config.EXCEL_LINK_COL]).strip() not in existing_links
    ]

    print(f"Новых строк для вставки: {len(rows_to_insert)}")
    if not rows_to_insert:
        print("Нечего вставлять — все ссылки уже есть в таблице")
        return

    chunk_size = 500
    for i in range(0, len(rows_to_insert), chunk_size):
        chunk = rows_to_insert[i: i + chunk_size]
        row_from = start_row + i
        row_to   = row_from + len(chunk) - 1
        worksheet.update(f"A{row_from}:I{row_to}", chunk, value_input_option="USER_ENTERED")
        print(f"  Вставлено строк {row_from}–{row_to} ({len(chunk)} шт.)")

    print(f"Итого добавлено: {len(rows_to_insert)} строк")


if __name__ == "__main__":
    df = pd.read_excel(config.CLEAN_OUTPUT_PATH)
    run(df)
