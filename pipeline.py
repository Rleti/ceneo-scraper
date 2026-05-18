import sys
import os
import pandas as pd
import config
from main import run as run_scraper
from clean import run as run_clean
from sec import run as run_upload
from logger import setup

log = setup()


def run():
    log.info("=== Проверка конфигурации ===")
    if not config.validate():
        sys.exit(1)
    log.info("Конфигурация в порядке")

    log.info("=== Шаг 1: Парсинг ===")
    products = run_scraper()

    if not products:
        log.error("Парсер не нашёл товаров — пайплайн остановлен")
        sys.exit(1)

    df = pd.DataFrame(products)

    log.info("=== Шаг 2: Очистка ===")
    df = run_clean(df)

    if config.USE_AI_MODELS:
        log.info("=== Шаг 3: Модели через Groq AI ===")
        from ai_models import run as run_ai
        df = run_ai(df)
    else:
        log.info("=== Шаг 3: Модели через код (регулярки) ===")

    os.makedirs(os.path.join(config.SAVE_DIR, config.WORKSHEET_NAME), exist_ok=True)
    df.to_excel(config.CLEAN_OUTPUT_PATH, index=False)
    log.info("Файл сохранён: %s", config.CLEAN_OUTPUT_PATH)

    log.info("=== Шаг 4: Загрузка в Google Sheets ===")
    run_upload(df)

    log.info("=== Всё готово ===")


if __name__ == "__main__":
    run()
