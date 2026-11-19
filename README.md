# Ceneo Scraper

Парсер товаров с польского маркетплейса [Ceneo.pl](https://www.ceneo.pl): собирает карточки по ссылке с фильтрами, очищает данные, извлекает модели товаров с помощью LLM и выгружает результат в Google Sheets.

## Возможности

- Сбор товаров со страниц выдачи Ceneo с пагинацией и прокруткой (Selenium + undetected-chromedriver)
- Извлечение названия, модели, цены и ссылки на товар
- Повторные попытки при таймаутах и сохранение прогресса каждые N товаров — можно продолжить после остановки
- Очистка и нормализация данных (Pandas), выгрузка в Excel
- Определение модели товара через LLM (Groq, `llama-3.3-70b`) или через регулярные выражения — переключается в конфиге
- Загрузка в Google Sheets (gspread) с проверкой дублей по ссылке и поиском первой свободной строки
- Консольное меню для запуска отдельных этапов или всего пайплайна

## Стек

Python · Selenium · undetected-chromedriver · Pandas · openpyxl · gspread · Google Auth · OpenAI SDK (Groq API) · python-dotenv

## Структура

| Файл | Назначение |
|---|---|
| `pipeline.py` | Полный цикл: парсинг → очистка → выгрузка |
| `main.py` | Парсер страниц Ceneo |
| `utils.py` | Извлечение данных из карточек товаров |
| `clean.py` | Очистка и нормализация данных |
| `ai_models.py` | Извлечение моделей товаров через LLM пакетами с обработкой rate limit |
| `sec.py` | Выгрузка в Google Sheets |
| `menu.py` | Консольное меню |
| `config.py` | Настройки (ссылка, лимиты, задержки, лист таблицы) |
| `logger.py` | Логирование |

## Запуск

```bash
pip install -r requirements.txt
cp .env.example .env   # указать SPREADSHEET_KEY и GROQ_API_KEY
python menu.py         # или: python pipeline.py
```

Для выгрузки в Google Sheets положите JSON-ключ сервисного аккаунта в корень проекта и укажите имя файла в `config.py` (`SERVICE_ACCOUNT_FILE`). Ключи и JSON не коммитятся — они в `.gitignore`.

## Настройка

Основные параметры в `config.py`: `START_URL` (ссылка на Ceneo с фильтрами), `MAX_PRODUCTS`, задержки и число повторов, `WORKSHEET_NAME`, `USE_AI_MODELS`.
