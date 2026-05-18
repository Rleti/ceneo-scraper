import re
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException


def extract_model(card, name, link=""):
    for sel in [".cat-prod-row__code", ".cat-prod-row__product-code"]:
        try:
            code = card.find_element(By.CSS_SELECTOR, sel).text.strip()
            if code:
                return code
        except NoSuchElementException:
            pass

    base = re.sub(r'\s*##.*$', '', name).strip()

    for sel in [".cat-prod-row__producer-name", ".cat-prod-row__producer", ".producer-name"]:
        try:
            brand = card.find_element(By.CSS_SELECTOR, sel).text.strip()
            if brand and brand in base:
                after = base[base.index(brand) + len(brand):].strip()
                if after:
                    return after
        except NoSuchElementException:
            pass

    url_match = re.search(r'ceneo\.pl/([^/;?#]+?)(?:\.htm)?(?:[;?#]|$)', link)
    if url_match:
        slug = url_match.group(1)
        if not slug.isdigit():
            slug = re.sub(r'-\d{6,}$', '', slug)
            parts = slug.split('-')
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
        except NoSuchElementException:
            pass
    return ""
