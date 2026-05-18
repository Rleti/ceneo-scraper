import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
import config
from logger import setup

log = setup()

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


class SheetsUploader:
    def __init__(self):
        self.worksheet = None
        self.existing_links: set[str] = set()
        self.start_row: int = config.MIN_START_ROW

    def _connect(self):
        creds = Credentials.from_service_account_file(config.SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        client = gspread.authorize(creds)
        self.worksheet = client.open_by_key(config.SPREADSHEET_KEY).worksheet(config.WORKSHEET_NAME)

    def _load_sheet_state(self):
        col_b = self.worksheet.col_values(2)
        self.existing_links = {link.strip() for link in col_b[1:] if link.strip()}

        self.start_row = len(col_b) + 1
        for i in range(config.MIN_START_ROW - 1, len(col_b)):
            if not col_b[i].strip():
                self.start_row = i + 1
                break

        log.info("Вставка начнётся со строки: %d", self.start_row)

    def _build_rows(self, df: pd.DataFrame) -> list[list]:
        def safe(val):
            return "" if (isinstance(val, float) and val != val) else val

        return [
            [
                "",
                str(row[config.EXCEL_LINK_COL]).strip(),
                safe(row[config.EXCEL_NAME_PL_COL]),
                "",
                safe(row[config.EXCEL_MODEL_COL]),
                "",
                safe(row[config.EXCEL_PRICE_COL]),
                "",
                "",
            ]
            for _, row in df.iterrows()
            if str(row[config.EXCEL_LINK_COL]).strip() not in self.existing_links
        ]

    def _upload(self, rows: list[list]):
        chunk_size = 500
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i: i + chunk_size]
            row_from = self.start_row + i
            row_to   = row_from + len(chunk) - 1
            self.worksheet.update(f"A{row_from}:I{row_to}", chunk, value_input_option="USER_ENTERED")
            log.info("Вставлено строк %d–%d (%d шт.)", row_from, row_to, len(chunk))

    def run(self, df: pd.DataFrame):
        self._connect()
        self._load_sheet_state()

        df = df[df[config.EXCEL_LINK_COL].notna()].copy()
        df = df.fillna("")
        if config.EXCEL_MODEL_COL not in df.columns:
            df[config.EXCEL_MODEL_COL] = ""

        log.info("Строк для загрузки: %d | Уже в таблице: %d", len(df), len(self.existing_links))

        rows = self._build_rows(df)
        log.info("Новых строк для вставки: %d", len(rows))

        if not rows:
            log.info("Нечего вставлять — все ссылки уже есть в таблице")
            return

        self._upload(rows)
        log.info("Итого добавлено: %d строк", len(rows))


def run(df: pd.DataFrame):
    SheetsUploader().run(df)


if __name__ == "__main__":
    df = pd.read_excel(config.CLEAN_OUTPUT_PATH)
    run(df)
