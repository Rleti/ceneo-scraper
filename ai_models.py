import pandas as pd
import json
import time
from openai import OpenAI, RateLimitError
import config
from logger import setup

log = setup()

BATCH_SIZE = 40
MAX_RETRIES = 4


class ModelExtractor:
    def __init__(self):
        self.client = OpenAI(
            api_key=config.GROQ_API_KEY,
            base_url="https://api.groq.com/openai/v1",
        )

    def _extract_batch(self, names: list[str]) -> list[str]:
        numbered = "\n".join(f"{i + 1}. {name}" for i, name in enumerate(names))

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = self.client.chat.completions.create(
                    model=config.GROQ_MODEL,
                    temperature=0.0,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Ты эксперт по товарам. Из каждого названия товара извлеки только "
                                "модель (артикул/модельный код). Верни строго JSON-массив строк "
                                "в том же порядке что и входной список. "
                                "Если модель не определяется — верни пустую строку. "
                                "Никакого текста кроме JSON-массива."
                            ),
                        },
                        {
                            "role": "user",
                            "content": f"Список названий:\n{numbered}\n\nJSON-массив моделей:",
                        },
                    ],
                )
                raw = response.choices[0].message.content.strip()
                start = raw.find("[")
                end = raw.rfind("]") + 1
                return json.loads(raw[start:end])

            except RateLimitError:
                wait = 2 ** attempt
                log.warning("Groq: лимит запросов — ждём %dс (попытка %d/%d)", wait, attempt, MAX_RETRIES)
                time.sleep(wait)
            except Exception as e:
                if attempt == MAX_RETRIES:
                    raise
                wait = 2 ** attempt
                log.warning("Groq: ошибка (%s) — повтор через %dс", e, wait)
                time.sleep(wait)

        raise RuntimeError("Groq не ответил после всех попыток")

    def run(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        names = df[config.EXCEL_NAME_PL_COL].fillna("").tolist()
        total = len(names)
        all_models = []

        log.info("Отправляем %d товаров в Groq пакетами по %d...", total, BATCH_SIZE)

        for start in range(0, total, BATCH_SIZE):
            batch = names[start: start + BATCH_SIZE]
            try:
                models = self._extract_batch(batch)
                while len(models) < len(batch):
                    models.append("")
                all_models.extend(models[:len(batch)])
                log.info("Обработано: %d/%d", min(start + BATCH_SIZE, total), total)
            except Exception as e:
                log.error("Пакет %d-%d пропущен: %s", start, start + BATCH_SIZE, e)
                all_models.extend([""] * len(batch))

        df[config.EXCEL_MODEL_COL] = all_models
        return df


def run(df: pd.DataFrame) -> pd.DataFrame:
    return ModelExtractor().run(df)


if __name__ == "__main__":
    df = pd.read_excel(config.CLEAN_OUTPUT_PATH)
    df = run(df)
    df.to_excel(config.CLEAN_OUTPUT_PATH, index=False)
    log.info("Модели добавлены: %s", config.CLEAN_OUTPUT_PATH)
