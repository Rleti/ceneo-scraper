import pandas as pd
import re
import config


def run(df: pd.DataFrame) -> pd.DataFrame:
    def trim_hash(x):
        return re.sub(r'##.*$', '', str(x)).strip() if pd.notna(x) else x

    df = df.copy()
    df[config.EXCEL_NAME_PL_COL] = df[config.EXCEL_NAME_PL_COL].apply(trim_hash)
    df[config.EXCEL_LINK_COL]    = df[config.EXCEL_LINK_COL].apply(trim_hash)

    def name_has_long_url(name):
        if not isinstance(name, str):
            return False
        return any(len(url) >= config.MIN_URL_LENGTH for url in re.findall(r'https?://\S+', name))

    before = len(df)
    df = df[~df[config.EXCEL_NAME_PL_COL].apply(name_has_long_url)].reset_index(drop=True)
    print(f"Исходно строк: {before} | После очистки: {len(df)}")
    return df


if __name__ == "__main__":
    import os, shutil
    df = pd.read_excel(config.CLEAN_INPUT_FILE)
    df = run(df)
    os.makedirs(os.path.dirname(config.CLEAN_OUTPUT_PATH), exist_ok=True)
    df.to_excel(config.CLEAN_OUTPUT_PATH, index=False)
    os.remove(config.CLEAN_INPUT_FILE)
    print(f"Сохранено: {config.CLEAN_OUTPUT_PATH}")
