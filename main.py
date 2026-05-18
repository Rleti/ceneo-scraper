import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import pandas as pd
import time
import re
import random
import json
import os
import config
from utils import extract_model, get_field
from logger import setup

log = setup()

PROGRESS_FILE = "progress.json"


class CeneoScraper:
    def __init__(self):
        self.products: list[dict] = []
        self.seen_links: set[str] = set()
        self.driver = None
        self.wait = None

    def _setup_driver(self):
        options = uc.ChromeOptions()
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--lang=pl-PL")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")

        self.driver = uc.Chrome(options=options, headless=config.HEADLESS)

        if config.HEADLESS:
            self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
                "source": """
                    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                    Object.defineProperty(navigator, 'plugins',   {get: () => [1, 2, 3, 4, 5]});
                    Object.defineProperty(navigator, 'languages', {get: () => ['pl-PL', 'pl', 'en-US', 'en']});
                    window.chrome = {runtime: {}};
                """
            })
            self.driver.execute_cdp_cmd("Emulation.setUserAgentOverride", {
                "userAgent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/147.0.0.0 Safari/537.36"
                )
            })

        self.wait = WebDriverWait(self.driver, config.WAIT_TIMEOUT)

    def _load_progress(self):
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.products = data["products"]
            self.seen_links = set(data["seen_links"])
            log.info("Найден прогресс: %d товаров — продолжаем", len(self.products))

    def _save_progress(self):
        with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
            json.dump({"products": self.products, "seen_links": list(self.seen_links)}, f, ensure_ascii=False)

    def _jitter(self, base, spread=0.3):
        return random.uniform(base * (1 - spread), base * (1 + spread))

    def _scroll_down(self):
        for _ in range(config.SCROLL_COUNT):
            self.driver.execute_script(f"window.scrollBy(0, {config.SCROLL_PIXELS});")
            time.sleep(self._jitter(config.SCROLL_DELAY))

    def _wait_for_cards(self):
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".cat-prod-row")))

    def _dismiss_cookie_banner(self):
        selectors = [
            "button#didomi-notice-agree-button",
            "button[aria-label*='kceptuj']",
            ".cmp__btn--accept",
            "button[data-testid='accept-cookies']",
            ".cookie-bar__accept",
            "#onetrust-accept-btn-handler",
        ]
        for sel in selectors:
            try:
                btn = self.driver.find_element(By.CSS_SELECTOR, sel)
                if btn.is_displayed():
                    btn.click()
                    log.info("Куки-баннер закрыт: %s", sel)
                    time.sleep(0.5)
                    return
            except NoSuchElementException:
                continue
            except Exception as e:
                log.debug("Не вышло закрыть %s: %s", sel, e)

        try:
            btn = self.driver.find_element(
                By.XPATH,
                "//button[contains(translate(., 'AKCEPTUJÓŻ', 'akceptujóż'), 'akceptuj') "
                "or contains(translate(., 'ZGADZAM', 'zgadzam'), 'zgadzam')]"
            )
            if btn.is_displayed():
                btn.click()
                log.info("Куки-баннер закрыт (по тексту)")
                time.sleep(0.5)
        except NoSuchElementException:
            log.debug("Куки-баннер не найден")

    def _navigate(self, url) -> bool:
        for attempt in range(1, config.PAGE_RETRIES + 1):
            try:
                self.driver.get(url)
                self._wait_for_cards()
                self._dismiss_cookie_banner()
                return True
            except TimeoutException:
                log.warning("Таймаут загрузки (попытка %d/%d)", attempt, config.PAGE_RETRIES)
                time.sleep(self._jitter(3))
        log.error("Не удалось загрузить страницу: %s", url)
        return False

    def _scrape_card(self, card) -> dict | None:
        try:
            link = card.find_element(By.TAG_NAME, "a").get_attribute("href")
            name = card.find_element(By.CSS_SELECTOR, ".cat-prod-row__name").text.strip()
        except NoSuchElementException as e:
            log.warning("Карточка без ссылки/имени (вёрстка изменилась?): %s", e.msg)
            return None

        if not link or link in self.seen_links:
            return None

        price_match = re.search(r"(\d[\d\s]*,\d{2})\s*zł", card.text)
        if not price_match:
            return None

        try:
            price   = float(price_match.group(1).replace(" ", "").replace(",", "."))
            model   = "" if config.USE_AI_MODELS else extract_model(card, name, link)
            rating  = get_field(card, ".cat-prod-row__rating-info", ".product-score", ".stars-rating__rate")
            reviews = get_field(card, ".cat-prod-row__rating-count", ".rating-count", ".reviews-count")
            offers  = get_field(card, ".cat-prod-row__multiple-offers", ".offers-count")

            reviews = re.search(r'\d+', reviews).group() if re.search(r'\d+', reviews) else reviews
            offers  = re.search(r'\d+', offers).group()  if re.search(r'\d+', offers)  else offers

            return {
                "Название":    name,
                "Модель":      model,
                "Цена (PLN)":  price,
                "Рейтинг":     rating,
                "Отзывы":      reviews,
                "Предложений": offers,
                "Ссылка":      link,
            }
        except Exception as e:
            log.warning("Ошибка парсинга %s: %s", link, e)
            return None

    def run(self) -> list[dict]:
        self._setup_driver()
        self._load_progress()

        log.info("Старт парсинга")
        try:
            if not self._navigate(config.START_URL):
                return self.products

            while len(self.products) < config.MAX_PRODUCTS:
                self._scroll_down()
                cards = self.driver.find_elements(By.CSS_SELECTOR, ".cat-prod-row")
                added = 0
                skipped = 0

                for card in cards[3:]:
                    if len(self.products) >= config.MAX_PRODUCTS:
                        break

                    product = self._scrape_card(card)
                    if product is None:
                        skipped += 1
                        continue

                    added += 1
                    self.products.append(product)
                    self.seen_links.add(product["Ссылка"])
                    log.info("[%d] %s | %.2f zł", len(self.products),
                             product["Модель"] or product["Название"][:45],
                             product["Цена (PLN)"])

                    if len(self.products) % config.SAVE_EVERY == 0:
                        self._save_progress()
                        log.info("Прогресс сохранён (%d товаров)", len(self.products))

                log.info("Страница: карточек %d | добавлено %d | пропущено %d", len(cards), added, skipped)

                try:
                    next_btn = self.wait.until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, "a.pagination__next"))
                    )
                    self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", next_btn)
                    time.sleep(self._jitter(1))
                    next_btn.click()
                    time.sleep(self._jitter(config.NEXT_PAGE_DELAY))
                    self._wait_for_cards()
                except TimeoutException:
                    log.info("Следующей страницы нет — парсинг завершён")
                    break

        finally:
            try:
                self.driver.quit()
            except Exception:
                pass

        if os.path.exists(PROGRESS_FILE):
            os.remove(PROGRESS_FILE)

        log.info("Всего товаров: %d", len(self.products))
        return self.products


def run() -> list[dict]:
    return CeneoScraper().run()


if __name__ == "__main__":
    products = run()
    if products:
        pd.DataFrame(products).to_excel(config.OUTPUT_FILE, index=False)
        log.info("Сохранено: %s", config.OUTPUT_FILE)
