import base64
from collections import Counter
from datetime import datetime
from io import StringIO
from itertools import combinations
import os
import re
import time

import pandas as pd
import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# =====================================================
# 1. PAGE CONFIG
# =====================================================

st.set_page_config(
    page_title="LAO AI PROFESSIONAL v4.2",
    page_icon="🧠",
    layout="centered",
)

VERSION = "4.2 REAL-TIME MOBILE & CACHE FIXED ENGINE"

# =====================================================
# 2. CSS - SKY BLUE MOBILE THEME
# =====================================================

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sarabun:wght@400;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Sarabun', sans-serif;
}

#MainMenu {visibility:hidden;}
footer {visibility:hidden;}

.grid-container {
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(80px,1fr));
    gap:10px;
    margin-top:15px;
    margin-bottom:15px;
}

.stat-card {
    background:linear-gradient(135deg,#ffffff,#f0f9ff);
    border:1px solid #bae6fd;
    border-top:4px solid #0284c7;
    border-radius:12px;
    padding:12px 6px;
    text-align:center;
    box-shadow:0 2px 6px rgba(2,132,199,.08);
}

.stat-num {
    font-size:26px;
    font-weight:800;
    color:#0c4a6e;
}

.stat-count {
    font-size:12px;
    font-weight:600;
    color:#0369a1;
    background:#e0f2fe;
    padding:3px 8px;
    border-radius:12px;
    display:inline-block;
    margin-top:6px;
}

.pair-box {
    background:#f0f9ff;
    border-left:4px solid #0284c7;
    border-radius:8px;
    padding:12px;
    margin:12px 0;
}

.pair-title {
    font-weight:700;
    color:#0369a1;
    margin-bottom:8px;
}

.badge-number {
    display:inline-block;
    background:white;
    border:1px solid #7dd3fc;
    border-radius:6px;
    padding:5px 9px;
    margin:3px;
    font-weight:700;
    color:#0c4a6e;
    font-size:14px;
}

.badge-highlight {
    background:#0284c7;
    color:white;
    border-color:#0369a1;
}
</style>
""",
    unsafe_allow_html=True,
)


# =====================================================
# 3. DAILY NUMBERS & GITHUB API CSV MANAGEMENT
# =====================================================

DAILY_NUMBERS = {
    "Monday": "056787",
    "Tuesday": "657872",
    "Wednesday": "390768",
    "Thursday": "897693",
    "Friday": "305687",
}

DAY_MAPPING = {
    "วันจันทร์": "Monday",
    "วันอังคาร": "Tuesday",
    "วันพุธ": "Wednesday",
    "วันพฤหัสบดี": "Thursday",
    "วันศุกร์": "Friday",
}

DAY_NAMES_TH = {
    "Monday": "วันจันทร์",
    "Tuesday": "วันอังคาร",
    "Wednesday": "วันพุธ",
    "Thursday": "วันพฤหัสบดี",
    "Friday": "วันศุกร์",
}

CSV_FILE_MAP = {
    "Monday": "history_lao_mon.csv",
    "Tuesday": "history_lao_tue.csv",
    "Wednesday": "history_lao_wed.csv",
    "Thursday": "history_lao_thu.csv",
    "Friday": "history_lao_fri.csv",
}

CURRENT_DAY = datetime.now().strftime("%A")
DEFAULT_DAY = CURRENT_DAY if CURRENT_DAY in DAILY_NUMBERS else "Monday"


def get_secret_value(key, default=None):
    try:
        return st.secrets.get(key, default)
    except StreamlitSecretNotFoundError:
        return default


def get_daily_number(day):
    return DAILY_NUMBERS.get(day, "000000")


def validate_number(number):
    return bool(re.fullmatch(r"[0-9]{6}", str(number).strip()))


def normalize_date_format(date_str):
    cleaned = str(date_str).strip()
    parts = cleaned.split("/")
    if len(parts) == 3:
        try:
            d, m, y = int(parts[0]), int(parts[1]), int(parts[2])
            check_year = y - 543 if y > 2400 else y
            datetime(check_year, m, d)
            if y < 2400:
                y += 543
            return f"{d:02d}/{m:02d}/{y}"
        except ValueError:
            return cleaned
    return cleaned


def parse_date_for_sort(date_str):
    try:
        parts = str(date_str).strip().split("/")
        if len(parts) == 3:
            d, m, y = int(parts[0]), int(parts[1]), int(parts[2])
            if y > 2400:
                y -= 543
            return datetime(y, m, d)
    except Exception:
        pass
    return datetime(1900, 1, 1)


@st.cache_data(ttl=60, show_spinner=False)
def fetch_day_history_cached(day, cache_bust=0):
    filename = CSV_FILE_MAP.get(day)
    github_token = get_secret_value("GITHUB_TOKEN")
    repo_name = get_secret_value("GITHUB_REPO")

    if github_token and repo_name and filename:
        headers = {
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json",
            "Cache-Control": "no-cache",
        }
        timestamp = int(time.time() * 1000)
        file_url = f"https://api.github.com/repos/{repo_name}/contents/{filename}?t={timestamp}"

        res = requests.get(file_url, headers=headers, timeout=15)
        if res.status_code == 200:
            file_data = res.json()
            content_decoded = base64.b64decode(file_data["content"]).decode("utf-8")
            df = pd.read_csv(StringIO(content_decoded), dtype=str)
            if not df.empty and "date" in df.columns:
                df["date"] = df["date"].fillna("").apply(normalize_date_format)
                df["_temp_date"] = df["date"].apply(parse_date_for_sort)
                df = df.sort_values(by="_temp_date", ascending=False, na_position="last")
                df = df.drop(columns=["_temp_date"])
            return df, f"api_ok:{res.status_code}"
        return pd.DataFrame(columns=["date", "special", "first_prize", "top_3", "bottom_2"]), f"api_err:{res.status_code}:{res.text}"

    if filename and os.path.exists(filename):
        df = pd.read_csv(filename, dtype=str)
        if not df.empty and "date" in df.columns:
            df["date"] = df["date"].fillna("").apply(normalize_date_format)
        return df, "local_fallback"

    return pd.DataFrame(columns=["date", "special", "first_prize", "top_3", "bottom_2"]), "empty"


def load_day_history_from_github(day):
    cache_bust = st.session_state.get("cache_bust", 0)
    df, status = fetch_day_history_cached(day, cache_bust=cache_bust)
    if status.startswith("api_err:"):
        _, code, err_text = status.split(":", 2)
        st.error(f"GitHub API Error ({code}) สำหรับไฟล์ {CSV_FILE_MAP.get(day)}: {err_text}")
    elif status == "local_fallback":
        st.warning(f"กำลังใช้ไฟล์สำรองในเครื่องสำหรับ {CSV_FILE_MAP.get(day)}")
    return df


def get_global_latest_base_number():
    all_records = []

    for day_key in CSV_FILE_MAP.keys():
        df = load_day_history_from_github(day_key)

        if df.empty or "date" not in df.columns or "special" not in df.columns:
            continue

        for _, row in df.iterrows():
            raw_date = str(row["date"]).strip()
            raw_number = str(row["special"]).strip()

            if not raw_date or raw_date.lower() in ("nan", "none"):
                continue

            special_val = raw_number.zfill(6) if raw_number.isdigit() else raw_number
            if not validate_number(special_val):
                continue

            dt_val = parse_date_for_sort(raw_date)
            if dt_val == datetime(1900, 1, 1):
                continue

            all_records.append(
                {
                    "date": dt_val,
                    "special": special_val,
                    "source_day": day_key,
                }
            )

    if not all_records:
        return ""

    latest_record = max(all_records, key=lambda item: item["date"])
    return latest_record["special"]


def save_history_to_github(target_day, date_str, base_number):
    filename = CSV_FILE_MAP.get(target_day)
    if not filename:
        return False

    clean_num = str(base_number).strip().zfill(6)
    normalized_date = normalize_date_format(date_str)

    github_token = get_secret_value("GITHUB_TOKEN")
    repo_name = get_secret_value("GITHUB_REPO")
    branch = get_secret_value("GITHUB_BRANCH", "main")

    if not github_token or not repo_name:
        st.error("ยังไม่ได้ตั้งค่า GITHUB_TOKEN หรือ GITHUB_REPO ใน Streamlit Secrets")
        return False

    headers = {
        "Authorization": f"Bearer {github_token}",
        "Accept": "application/vnd.github+json",
        "Cache-Control": "no-cache",
    }
    timestamp = int(time.time() * 1000)
    get_url = f"https://api.github.com/repos/{repo_name}/contents/{filename}?t={timestamp}"
    put_url = f"https://api.github.com/repos/{repo_name}/contents/{filename}"

    res = requests.get(get_url, headers=headers, timeout=15)
    file_sha = None
    existing_df = pd.DataFrame(columns=["date", "special", "first_prize", "top_3", "bottom_2"])

    if res.status_code == 200:
        file_data = res.json()
        file_sha = file_data["sha"]
        content_decoded = base64.b64decode(file_data["content"]).decode("utf-8")
        existing_df = pd.read_csv(StringIO(content_decoded), dtype=str)

    new_record = {
        "date": normalized_date,
        "special": clean_num,
        "first_prize": clean_num[3:].zfill(3),
        "top_3": clean_num[4:].zfill(2),
        "bottom_2": clean_num[2:4].zfill(2),
    }

    if not existing_df.empty and "date" in existing_df.columns:
        existing_df["date"] = existing_df["date"].fillna("").apply(normalize_date_format)
        existing_df = existing_df[existing_df["date"] != normalized_date]

    df_new = pd.DataFrame([new_record])
    updated_df = pd.concat([df_new, existing_df], ignore_index=True)

    if "date" in updated_df.columns:
        updated_df["_temp_date"] = updated_df["date"].apply(parse_date_for_sort)
        updated_df = updated_df.sort_values(by="_temp_date", ascending=False, na_position="last")
        updated_df = updated_df.drop(columns=["_temp_date"])

    csv_string = updated_df.to_csv(index=False, encoding="utf-8")
    encoded_content = base64.b64encode(csv_string.encode("utf-8")).decode("utf-8")

    payload = {
        "message": f"Update {filename} for {normalized_date} via Streamlit App",
        "content": encoded_content,
        "branch": branch,
    }
    if file_sha:
        payload["sha"] = file_sha

    put_res = requests.put(put_url, headers=headers, json=payload, timeout=15)
    if put_res.status_code in [200, 201]:
        time.sleep(1.5)
        return True
    return False
