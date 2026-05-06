import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import pandas as pd
import time
import re
import random
import json
import os
import config

PROGRESS_FILE = "progress.json"


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"Найден прогресс: {len(data['products'])} товаров — продолжаем")
        return data["products"], set(data["seen_links"])
    return [], set()


def save_progress(products, seen_links):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump({"products": products, "seen_links": list(seen_links)}, f, ensure_ascii=False)


def extract_model(card, name, link=""):
    for sel in [".cat-prod-row__code", ".cat-prod-row__product-code"]:
        try:
            code = card.find_element(By.CSS_SELECTOR, sel).text.strip()
            if code:
                return code
        except Exception:
            pass

    base = re.sub(r'\s*##.*$', '', name).strip()

    for sel in [".cat-prod-row__producer-name", ".cat-prod-row__producer", ".producer-name"]:
        try:
            brand = card.find_element(By.CSS_SELECTOR, sel).text.strip()
            if brand and brand in base:
                after = base[base.index(brand) + len(brand):].strip()
                if after:
                    return after
        except Exception:
            pass

    url_match = re.search(r'ceneo\.pl/([^/;?#]+?)(?:\.htm)?(?:[;?#]|$)', link)
    if url_match:
        slug = url_match.group(1)
        if not slug.isdigit():
            slug = re.sub(r'-\d{6,}$', '', slug)
            parts = slug.split('-')
            # Убираем первое слово если это бренд (только буквы, с заглавной)
            if parts and re.match(r'^[A-Z][a-zA-Z]+$', parts[0]):
                parts = parts[1:]
            return ' '.join(parts).strip()

    match = re.search(
        r'\b([A-Z][A-Za-z0-9\+]{1,9}(?:[-\s/][A-Za-z0-9][A-Za-z0-9\+\-/]*){0,6})\s*$',
        base
    )
    return match.group(1).strip() if match else ""


def get_field(card, *selectors):
    for sel in selectors:
        try:
            val = card.find_element(By.CSS_SELECTOR, sel).text.strip()
            if val:
                return val
        except Exception:
            pass
    return ""


def run() -> list[dict]:
    options = uc.ChromeOptions()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=pl-PL")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")

    driver = uc.Chrome(options=options, version_main=147, headless=config.HEADLESS)

    if config.HEADLESS:
        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins',   {get: () => [1, 2, 3, 4, 5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['pl-PL', 'pl', 'en-US', 'en']});
                window.chrome = {runtime: {}};
            """
        })
        driver.execute_cdp_cmd("Emulation.setUserAgentOverride", {
            "userAgent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/147.0.0.0 Safari/537.36"
            )
        })

    wait = WebDriverWait(driver, config.WAIT_TIMEOUT)
    products, seen_links = load_progress()

    def jitter(base, spread=0.3):
        return random.uniform(base * (1 - spread), base * (1 + spread))

    def scroll_down():
        for _ in range(config.SCROLL_COUNT):
            driver.execute_script(f"window.scrollBy(0, {config.SCROLL_PIXELS});")
            time.sleep(jitter(config.SCROLL_DELAY))

    def wait_for_cards():
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".cat-prod-row")))

    def navigate(url):
        for attempt in range(1, config.PAGE_RETRIES + 1):
            try:
                driver.get(url)
                wait_for_cards()
                return True
            except TimeoutException:
                print(f"Таймаут загрузки (попытка {attempt}/{config.PAGE_RETRIES})")
                time.sleep(jitter(3))
        print("Не удалось загрузить страницу")
        return False

    print("Старт парсинга")
    try:
        if not navigate(config.START_URL):
            return products

        while len(products) < config.MAX_PRODUCTS:
            scroll_down()
            cards = driver.find_elements(By.CSS_SELECTOR, ".cat-prod-row")
            print(f"Карточек на странице: {len(cards)}")

            for card in cards:
                if len(products) >= config.MAX_PRODUCTS:
                    break
                try:
                    link = card.find_element(By.TAG_NAME, "a").get_attribute("href")
                    if not link or link in seen_links:
                        continue

                    name = card.find_element(By.CSS_SELECTOR, ".cat-prod-row__name").text.strip()
                    text = card.text
                    price_match = re.search(r"(\d[\d\s]*,\d{2})\s*zł", text)
                    if not price_match:
                        continue

                    price   = float(price_match.group(1).replace(" ", "").replace(",", "."))
                    model   = "" if config.USE_AI_MODELS else extract_model(card, name, link)
                    rating  = get_field(card, ".cat-prod-row__rating-info", ".product-score", ".stars-rating__rate")
                    reviews = get_field(card, ".cat-prod-row__rating-count", ".rating-count", ".reviews-count")
                    offers  = get_field(card, ".cat-prod-row__multiple-offers", ".offers-count")

                    reviews = re.search(r'\d+', reviews).group() if re.search(r'\d+', reviews) else reviews
                    offers  = re.search(r'\d+', offers).group()  if re.search(r'\d+', offers)  else offers

                    products.append({
                        "Название":    name,
                        "Модель":      model,
                        "Цена (PLN)":  price,
                        "Рейтинг":     rating,
                        "Отзывы":      reviews,
                        "Предложений": offers,
                        "Ссылка":      link,
                    })
                    seen_links.add(link)
                    print(f"[{len(products)}] {model or name[:45]} | {price} zł")

                    if len(products) % config.SAVE_EVERY == 0:
                        save_progress(products, seen_links)
                        print(f"  Прогресс сохранён ({len(products)} товаров)")

                except Exception:
                    continue

            try:
                next_btn = wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "a.pagination__next"))
                )
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", next_btn)
                time.sleep(jitter(1))
                next_btn.click()
                time.sleep(jitter(config.NEXT_PAGE_DELAY))
                wait_for_cards()
            except TimeoutException:
                print("Следующей страницы нет — парсинг завершён")
                break

    finally:
        try:
            driver.quit()
        except Exception:
            pass

    if os.path.exists(PROGRESS_FILE):
        os.remove(PROGRESS_FILE)

    print(f"Всего товаров: {len(products)}")
    return products


if __name__ == "__main__":
    products = run()
    if products:
        pd.DataFrame(products).to_excel(config.OUTPUT_FILE, index=False)
        print(f"Сохранено: {config.OUTPUT_FILE}")
