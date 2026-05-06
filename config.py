import os
from dotenv import load_dotenv

load_dotenv()

# === Парсер ===
START_URL = "https://www.ceneo.pl/producenci/thrustmaster;m200;n2200;basket.htm" # === ссылка на сенео с фильтрами ===
MAX_PRODUCTS = 100000
WAIT_TIMEOUT = 15
NEXT_PAGE_DELAY = 3
SCROLL_COUNT = 5
SCROLL_PIXELS = 900
SCROLL_DELAY = 1
HEADLESS = False       # True — браузер без окна
PAGE_RETRIES = 3       # попыток загрузить страницу при таймауте
SAVE_EVERY = 50        # сохранять прогресс каждые N товаров

# === Очистка ===
OUTPUT_FILE      = "Gardena_filtered.xlsx"  # только для автономного запуска main.py
CLEAN_INPUT_FILE = OUTPUT_FILE              # только для автономного запуска clean.py
CLEAN_OUTPUT_FILE = "Clean.xlsx"
MIN_URL_LENGTH = 40

# === Google Sheets ===
SERVICE_ACCOUNT_FILE = "homework51393-6e123456fd18.json"
SPREADSHEET_KEY = os.getenv("SPREADSHEET_KEY", "")
WORKSHEET_NAME = "Thrustmaster" #=== название листа в таблице ===
MIN_START_ROW = 86 # === строка с которой начнеться ввод ===
EXCEL_LINK_COL = "Ссылка"
EXCEL_NAME_PL_COL = "Название"
EXCEL_MODEL_COL = "Модель"
EXCEL_PRICE_COL = "Цена (PLN)"

SAVE_DIR = "save"
CLEAN_OUTPUT_PATH = os.path.join(SAVE_DIR, WORKSHEET_NAME, CLEAN_OUTPUT_FILE)

# === Groq AI ===
GROQ_API_KEY  = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL    = "llama-3.3-70b-versatile"  # или "llama-3.1-8b-instant"
USE_AI_MODELS = True   # True — модели через Groq, False — через код (регулярки)


def validate() -> bool:
    errors = []
    if not GROQ_API_KEY and USE_AI_MODELS:
        errors.append("GROQ_API_KEY не задан в .env")
    if not SPREADSHEET_KEY:
        errors.append("SPREADSHEET_KEY не задан в .env")
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        errors.append(f"Файл сервисного аккаунта не найден: {SERVICE_ACCOUNT_FILE}")
    if not WORKSHEET_NAME:
        errors.append("WORKSHEET_NAME не задан")
    if errors:
        print("Ошибки конфигурации:")
        for e in errors:
            print(f"  - {e}")
        return False
    return True


if __name__ == "__main__":
    import sys
    import pandas as pd
    from main import run as run_scraper
    from clean import run as run_clean
    from sec import run as run_upload

    print("=== Проверка конфигурации ===")
    if not validate():
        sys.exit(1)
    print("  Конфигурация в порядке\n")

    print("=== Шаг 1: Парсинг ===")
    products = run_scraper()

    if not products:
        print("\nПарсер не нашёл товаров — пайплайн остановлен")
        sys.exit(1)

    df = pd.DataFrame(products)

    print("\n=== Шаг 2: Очистка ===")
    df = run_clean(df)

    if USE_AI_MODELS:
        print("\n=== Шаг 3: Модели через Groq AI ===")
        from ai_models import run as run_ai
        df = run_ai(df)
    else:
        print("\n=== Шаг 3: Модели через код (регулярки) ===")

    os.makedirs(os.path.join(SAVE_DIR, WORKSHEET_NAME), exist_ok=True)
    df.to_excel(CLEAN_OUTPUT_PATH, index=False)
    print(f"\nФайл сохранён: {CLEAN_OUTPUT_PATH}")

    print("\n=== Шаг 4: Загрузка в Google Sheets ===")
    run_upload(df)

    print("\n=== Всё готово ===")
