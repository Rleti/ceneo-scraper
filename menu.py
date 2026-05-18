import os
import re
import sys
import subprocess
import importlib
import config

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(ROOT, "config.py")


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def truncate(s, n: int = 35) -> str:
    s = str(s)
    return s if len(s) <= n else s[:n - 3] + "..."


def reload_config():
    importlib.reload(config)


def update_config(key: str, new_literal: str) -> bool:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = rf'^({re.escape(key)}\s*=\s*)(.+?)(\s*#.*)?$'

    def replacer(m):
        comment = m.group(3) or ""
        return f"{m.group(1)}{new_literal}{comment}"

    new_content, count = re.subn(pattern, replacer, content, count=1, flags=re.MULTILINE)
    if count == 0:
        return False

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        f.write(new_content)
    reload_config()
    return True


def show_menu():
    clear()
    print("=" * 60)
    print(" " * 17 + "CENEO SCRAPER MANAGER v1.0")
    print("=" * 60)
    print()
    print(":: SETUP")
    print("   1. Установить библиотеки")
    print()
    print(":: КОНФИГ")
    print(f"   2. Стартовая ссылка         [{truncate(config.START_URL)}]")
    print(f"   3. Название листа           [{config.WORKSHEET_NAME}]")
    print(f"   4. Минимальная строка       [{config.MIN_START_ROW}]")
    print(f"   5. Service account file     [{truncate(config.SERVICE_ACCOUNT_FILE, 28)}]")
    print(f"   6. AI модели                [{'enabled' if config.USE_AI_MODELS else 'disabled'}]")
    print(f"   7. Headless режим           [{'enabled' if config.HEADLESS else 'disabled'}]")
    print()
    print(":: ЗАПУСК")
    print("   8. Полный пайплайн")
    print("   9. Только парсер")
    print("  10. Проверить конфигурацию")
    print()
    print("-" * 60)
    print("   0. Выход")
    print("=" * 60)


def pause():
    input("\nНажмите Enter для возврата в меню...")


def install_libs():
    print("\nУстановка зависимостей из requirements.txt...\n")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], cwd=ROOT)
    pause()


def _set_string(key: str, prompt: str):
    new = input(f"\n{prompt} (пусто = отмена): ").strip()
    if not new:
        return
    if update_config(key, repr(new)):
        print("OK")
    else:
        print(f"Не удалось найти {key} в config.py")
    pause()


def _set_int(key: str, prompt: str):
    val = input(f"\n{prompt} (пусто = отмена): ").strip()
    if not val:
        return
    if not val.isdigit():
        print("Ожидалось число")
        pause()
        return
    if update_config(key, val):
        print("OK")
    else:
        print(f"Не удалось найти {key} в config.py")
    pause()


def _toggle_bool(key: str, current: bool):
    update_config(key, "False" if current else "True")


def set_url():            _set_string("START_URL", "Новая START_URL")
def set_worksheet():      _set_string("WORKSHEET_NAME", "Новое название листа")
def set_min_row():        _set_int("MIN_START_ROW", "Новая минимальная строка")
def set_service():        _set_string("SERVICE_ACCOUNT_FILE", "Имя файла service account JSON")
def toggle_ai():          _toggle_bool("USE_AI_MODELS", config.USE_AI_MODELS)
def toggle_headless():    _toggle_bool("HEADLESS", config.HEADLESS)


def run_pipeline():
    print()
    subprocess.run([sys.executable, "pipeline.py"], cwd=ROOT)
    pause()


def run_scraper():
    print()
    subprocess.run([sys.executable, "main.py"], cwd=ROOT)
    pause()


def validate_config():
    print()
    if config.validate():
        print("Конфигурация в порядке")
    pause()


ACTIONS = {
    "1":  install_libs,
    "2":  set_url,
    "3":  set_worksheet,
    "4":  set_min_row,
    "5":  set_service,
    "6":  toggle_ai,
    "7":  toggle_headless,
    "8":  run_pipeline,
    "9":  run_scraper,
    "10": validate_config,
}


def main():
    while True:
        show_menu()
        choice = input("\nВыберите опцию (0-10): ").strip()
        if choice == "0":
            print("Выход.")
            break
        action = ACTIONS.get(choice)
        if action is None:
            print("Неизвестная опция")
            input("Нажмите Enter...")
            continue
        try:
            action()
        except KeyboardInterrupt:
            print("\nПрервано")
            pause()
        except Exception as e:
            print(f"\nОшибка: {e}")
            pause()


if __name__ == "__main__":
    main()
