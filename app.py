import base64
from collections import Counter
from datetime import datetime
from io import StringIO
from itertools import combinations
import os
import re
import time

from bs4 import BeautifulSoup
import pandas as pd
import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# =====================================================
# 1. PAGE CONFIG
# =====================================================

st.set_page_config(
    page_title="LAO AI PROFESSIONAL v4.3",
    page_icon="🧠",
    layout="centered",
)

VERSION = "4.3 THAIORC SYNC + REAL-TIME MOBILE ENGINE"
THAIORC_LAO_URL = "https://lotto.thaiorc.com/lao/lottery.php"

THAI_MONTHS = {
    "มกราคม": 1, "ม.ค.": 1,
    "กุมภาพันธ์": 2, "ก.พ.": 2,
    "มีนาคม": 3, "มี.ค.": 3,
    "เมษายน": 4, "เม.ย.": 4,
    "พฤษภาคม": 5, "พ.ค.": 5,
    "มิถุนายน": 6, "มิ.ย.": 6,
    "กรกฎาคม": 7, "ก.ค.": 7,
    "สิงหาคม": 8, "ส.ค.": 8,
    "กันยายน": 9, "ก.ย.": 9,
    "ตุลาคม": 10, "ต.ค.": 10,
    "พฤศจิกายน": 11, "พ.ย.": 11,
    "ธันวาคม": 12, "ธ.ค.": 12,
}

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
# 3. DAILY NUMBERS, THAIORC SYNC & GITHUB CSV ENGINE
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


def extract_thai_date_from_text(text):
    # ค้นหารูปแบบ DD/MM/YYYY
    slash_match = re.search(r"\b([0-3]?\d/[01]?\d/(?:19|20|25)\d{2})\b", text)
    if slash_match:
        return normalize_date_format(slash_match.group(1))

    # ค้นหารูปแบบ "8 ธันวาคม 2569" หรือ "8 ธ.ค. 2569"
    month_pattern = "|".join(re.escape(m) for m in sorted(THAI_MONTHS.keys(), key=len, reverse=True))
    thai_match = re.search(rf"([0-3]?\d)\s+({month_pattern})\s+((?:25|26)\d{{2}})", text)
    if thai_match:
        d = int(thai_match.group(1))
        m = THAI_MONTHS[thai_match.group(2)]
        y = int(thai_match.group(3))
        try:
            datetime(y - 543, m, d)
            return f"{d:02d}/{m:02d}/{y}"
        except ValueError:
            pass
    return datetime.now().strftime("%d/%m/%Y")


@st.cache_data(ttl=120, show_spinner=False)
def sync_from_thaiorc(url=THAIORC_LAO_URL, cache_bust=0):
    """
    ดึงข้อมูลจากหน้า ThaiORC Lao Lottery และสกัดวันที่ + ชุดเลข 6 หลักที่เป็นไปได้
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
    }
    resp = requests.get(url, headers=headers, timeout=15)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    raw_text = soup.get_text(" ", strip=True)
    clean_text = re.sub(r"\s+", " ", raw_text)

    detected_date = extract_thai_date_from_text(clean_text)
    dt_obj = parse_date_for_sort(detected_date)
    day_name_en = dt_obj.strftime("%A") if dt_obj != datetime(1900, 1, 1) else DEFAULT_DAY
    if day_name_en not in CSV_FILE_MAP:
        day_name_en = DEFAULT_DAY

    # สกัดเลข 6 หลักทั้งหมด (กรองปี พ.ศ./ค.ศ. เช่น 2569, 2026 ออกเบื้องต้น)
    candidates = []
    for match in re.finditer(r"(?<!\d)(\d{6})(?!\d)", clean_text):
        num = match.group(1)
        if num.startswith(("256", "257", "202", "199")):
            continue
        start, end = match.span()
        context_snippet = clean_text[max(0, start - 35) : min(len(clean_text), end + 35)]
        candidates.append({"number": num, "context": context_snippet})

    # ลบเลขซ้ำ โดยคงลำดับแรกที่พบ
    unique_candidates = []
    seen_nums = set()
    for item in candidates:
        if item["number"] not in seen_nums:
            seen_nums.add(item["number"])
            unique_candidates.append(item)

    return {
        "url": url,
        "detected_date": detected_date,
        "suggested_day": day_name_en,
        "candidates": unique_candidates[:20],
        "text_preview": clean_text[:600],
    }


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
        return (
            pd.DataFrame(columns=["date", "special", "first_prize", "top_3", "bottom_2"]),
            f"api_err:{res.status_code}:{res.text}",
        )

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


# =====================================================
# 4. FORMULA ENGINE & SMART COMBINATION
# =====================================================

def formula1(number):
    a, b, c, d, e, f = map(int, number)
    value = ((a + b + c) * (d + e + f) + (a * f) + (c * e)) % 10000
    result = f"{value:04d}"
    return formula5(number) if result == "0000" else result


def formula2(number):
    a, b, c, d, e, f = map(int, number)
    return f"{((a * b) + (c * d) + (e * f)) % 10000:04d}"


def formula3(number):
    digits = list(map(int, number))
    return f"{(sum(digits) * 111) % 10000:04d}"


def formula4(number):
    a, b, c, d, e, f = map(int, number)
    value = ((a + b + c) * (d + e + f)) % 10000
    result = f"{value:04d}"
    return formula5(number) if result == "0000" else result


def formula5(number):
    digits = list(map(int, number))
    score = Counter()
    counter = Counter(digits)
    for digit, count in counter.items():
        score[digit] += count * 5
    for i in range(len(digits) - 1):
        score[(digits[i] + digits[i + 1]) % 10] += 2
    for i in range(len(digits) - 1):
        score[(digits[i] * digits[i + 1]) % 10] += 2
    for i in range(len(digits) - 1):
        score[abs(digits[i] - digits[i + 1])] += 1
    ranking = sorted(score.items(), key=lambda x: (-x[1], x[0]))
    selected = [str(d) for d, _ in ranking[:4]]
    return "".join(selected).zfill(4)


def formula6(number):
    a, b, c, d, e, f = map(int, number)
    return f"{((a + c + e) * (b + d + f)) % 10000:04d}"


def formula7(number):
    a, b, c, d, e, f = map(int, number)
    return f"{((a * 10 + b) + (e * 10 + f)) % 10000:04d}"


def formula8(number):
    digits = list(map(int, number))
    return f"{(sum(digits) * 123) % 10000:04d}"


def formula9(number):
    a, b, c, d, e, f = map(int, number)
    front = a * 100 + b * 10 + c
    back = d * 100 + e * 10 + f
    return f"{abs(front - back) % 10000:04d}"


def formula10(number):
    a, b, c, d, e, f = map(int, number)
    return f"{((a * f) + (b * e) + (c * d)) % 10000:04d}"


def formula11(number):
    digits = list(map(int, number))
    results = []
    for i in range(len(digits)):
        for j in range(i + 1, len(digits)):
            results.append(f"{(digits[i] * digits[j]) % 100:02d}")
    counter = Counter(results)
    ranking = sorted(counter.items(), key=lambda x: (-x[1], int(x[0])))
    if not ranking:
        return "0000"
    if len(ranking) == 1:
        return ranking[0][0] * 2
    return ranking[0][0] + ranking[1][0]


def formula12(number):
    _, _, _, d, e, _ = map(int, number)
    base = (d + e) % 10
    return "".join(str((base + i) % 10) for i in range(4))


def formula13(number):
    a, _, c, _, _, f = map(int, number)
    return f"{((a + c + f) * 9) % 10000:04d}"


def formula14(number):
    f = int(number[5])
    return f"{f}{f}{(f + 1) % 10}{(f + 1) % 10}"


def formula_neighbor(number):
    pos4 = int(number[3])
    pos6 = int(number[5])
    front = (pos6 - 1) % 10
    back = (pos4 + 2) % 10
    return f"{front}{back}{(back + 1) % 10}{(back + 2) % 10}"


FORMULAS = [
    ("Formula 1", formula1), ("Formula 2", formula2), ("Formula 3", formula3),
    ("Formula 4", formula4), ("Formula 5", formula5), ("Formula 6", formula6),
    ("Formula 7", formula7), ("Formula 8", formula8), ("Formula 9", formula9),
    ("Formula 10", formula10), ("Formula 11", formula11), ("Formula 12", formula12),
    ("Formula 13", formula13), ("Formula 14", formula14), ("Formula 15 - Neighbor", formula_neighbor),
]


def calculate_all_formulas(base_number):
    outputs = {}
    errors = {}
    for name, function in FORMULAS:
        try:
            result = str(function(base_number)).strip()
            if not re.fullmatch(r"[0-9]{1,4}", result):
                raise ValueError(f"Invalid formula output: {result}")
            outputs[name] = result.zfill(4)
        except Exception as error:
            errors[name] = str(error)
    return outputs, errors


def calculate_frequency(formula_outputs, daily_number):
    formula_counter = Counter()
    daily_counter = Counter()
    for result in formula_outputs.values():
        if re.fullmatch(r"[0-9]{4}", result):
            formula_counter.update(result)
    if re.fullmatch(r"[0-9]+", daily_number):
        daily_counter.update(daily_number)
    combined_counter = formula_counter + daily_counter
    ranking = sorted(combined_counter.items(), key=lambda x: (-x[1], int(x[0])))
    return formula_counter, daily_counter, combined_counter, ranking


def generate_smart_combinations(digits, length, max_results=10):
    if len(digits) < length:
        return []
    results = []
    for comb in combinations(digits, length):
        num_str = "".join(comb)
        results.append(num_str)
        rev_str = num_str[::-1]
        if rev_str != num_str and len(results) < max_results:
            results.append(rev_str)
        if len(results) >= max_results:
            break
    return list(dict.fromkeys(results))[:max_results]


def display_number_cards(ranking, formula_counter, daily_counter):
    html = ['<div class="grid-container">']
    for digit, total in ranking:
        formula_count = formula_counter[digit]
        daily_count = daily_counter[digit]
        html.append(
            f'<div class="stat-card">'
            f'<div class="stat-num">{digit}</div>'
            f'<div class="stat-count">{total} ครั้ง</div>'
            f'<div style="font-size:10px;color:#64748b;margin-top:5px;">'
            f'สูตร {formula_count} + Daily {daily_count}'
            f'</div></div>'
        )
    html.append("</div>")
    st.html("".join(html))


def display_number_group(title, numbers):
    if not numbers:
        st.info(f"{title}: ไม่มีชุดตัวเลข")
        return
    badges = "".join(f'<span class="badge-number">{number}</span>' for number in numbers)
    st.markdown(
        f"""
    <div class="pair-box">
        <div class="pair-title">{title} ({len(numbers)} ชุดเด่น)</div>
        {badges}
    </div>
    """,
        unsafe_allow_html=True,
    )


# =====================================================
# 5. MAIN STREAMLIT INTERFACE
# =====================================================

if "cache_bust" not in st.session_state:
    st.session_state.cache_bust = 0

st.title("🧠 LAO AI PROFESSIONAL")
st.caption(f"{VERSION} | {len(FORMULAS)} Formula Engines")
st.markdown("---")

# --- ส่วน Sync ข้อมูลจาก ThaiORC ---
st.subheader("🌐 Sync ข้อมูลจาก ThaiORC")
st.caption(f"แหล่งข้อมูลต้นทาง: `{THAIORC_LAO_URL}`")

sync_col1, sync_col2 = st.columns([2, 1])
with sync_col1:
    sync_clicked = st.button("🔄 Sync ข้อมูลจาก ThaiORC ตอนนี้", use_container_width=True)
with sync_col2:
    clear_sync_clicked = st.button("ล้างผล Sync", use_container_width=True)

if clear_sync_clicked:
    st.session_state.pop("thaiorc_sync_data", None)

if sync_clicked:
    with st.spinner("กำลังดึงและอ่านข้อมูลจาก lotto.thaiorc.com..."):
        try:
            st.session_state.thaiorc_sync_data = sync_from_thaiorc(
                THAIORC_LAO_URL,
                cache_bust=st.session_state.cache_bust + int(time.time()),
            )
            st.success("Sync ข้อมูลจาก ThaiORC สำเร็จ! กรุณาตรวจสอบเลขที่พบด้านล่าง")
        except Exception as exc:
            st.error(f"ไม่สามารถ Sync ข้อมูลจาก ThaiORC ได้: {exc}")

sync_data = st.session_state.get("thaiorc_sync_data")
if sync_data:
    with st.expander("📋 รายละเอียดข้อมูลที่ Sync ได้จาก ThaiORC", expanded=True):
        st.write(f"**วันที่ที่ตรวจพบ:** `{sync_data['detected_date']}` | **วันที่แนะนำ:** `{DAY_NAMES_TH.get(sync_data['suggested_day'], 'วันจันทร์')}`")
        candidates = sync_data.get("candidates", [])
        if candidates:
            options_labels = [
                f"{item['number']} — ...{item['context']}..." for item in candidates
            ]
            selected_idx = st.selectbox(
                "เลือกชุดเลข 6 หลักที่ต้องการนำไปใช้เป็นเลขฐาน",
                options=range(len(candidates)),
                format_func=lambda idx: options_labels[idx],
            )
            chosen_num = candidates[selected_idx]["number"]
            if st.button("✅ นำเลขที่เลือกไปใส่ในช่องเลขฐาน", use_container_width=True):
                st.session_state.global_base_input = chosen_num
                st.session_state.base_source_mode = "global_latest_v1"
                st.session_state.input_date_override = sync_data["detected_date"]
                st.rerun()
        else:
            st.warning("ไม่พบชุดเลข 6 หลักที่เข้าเงื่อนไขอัตโนมัติ สามารถดูข้อความตัวอย่างด้านล่างและกรอกเองได้")
        st.caption(f"ตัวอย่างข้อความจากหน้าเว็บ: {sync_data.get('text_preview', '')}")

st.markdown("---")
st.subheader("📅 เลือกวันสำหรับวิเคราะห์ (วันจันทร์ - วันศุกร์)")

day_options_th = ["วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัสบดี", "วันศุกร์"]
default_day_th = DAY_NAMES_TH.get(DEFAULT_DAY, "วันจันทร์")
selected_day_th = st.radio(
    "เลือกวันทำการ",
    day_options_th,
    index=day_options_th.index(default_day_th),
    horizontal=True,
    label_visibility="collapsed",
)

selected_day = DAY_MAPPING[selected_day_th]
daily_number = get_daily_number(selected_day)
global_latest_base_number = get_global_latest_base_number()

today_default = st.session_state.pop("input_date_override", None) or datetime.now().strftime("%d/%m/%Y")
input_date_str = st.text_input(
    "ระบุวันที่สำหรับบันทึกข้อมูล (รูปแบบ DD/MM/YYYY)",
    value=today_default,
    placeholder="เช่น 09/12/2569",
)

col_info1, col_info2 = st.columns(2)

with col_info1:
    st.markdown(
        f"""
    <div class="pair-box">
        <div class="pair-title">📌 Daily Number ({selected_day_th})</div>
        <div><span class="badge-number badge-highlight">{daily_number}</span></div>
        <div style="margin-top:5px; font-size:12px; color:#64748b;">
            อ้างอิง: ตามวันที่เลือกวิเคราะห์
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with col_info2:
    latest_base_display = global_latest_base_number or "ไม่พบข้อมูล"
    st.markdown(
        f"""
    <div class="pair-box">
        <div class="pair-title">🔢 เลขฐานล่าสุด (ผลล่าสุดทุกวัน)</div>
        <div><span class="badge-number badge-highlight">{latest_base_display}</span></div>
        <div style="margin-top:5px; font-size:12px; color:#64748b;">
            แหล่งข้อมูล: CSV วันจันทร์-วันศุกร์ (เลือกวันที่ใหม่ที่สุด)
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

st.subheader("🔢 เลขฐาน")

if (
    st.session_state.get("base_source_mode") != "global_latest_v1"
    or st.session_state.get("last_selected_day") != selected_day
):
    st.session_state.last_selected_day = selected_day
    st.session_state.global_base_input = global_latest_base_number
    st.session_state.base_source_mode = "global_latest_v1"

base_input = st.text_input(
    f"ป้อนเลขฐาน 6 หลักสำหรับการวิเคราะห์ {selected_day_th} "
    "(เติมผลรางวัลล่าสุดจาก CSV หรือ Sync จาก ThaiORC ได้)",
    max_chars=6,
    placeholder="เช่น 048808",
    key="global_base_input",
)

col_btn1, col_btn2 = st.columns([3, 1])

with col_btn1:
    if st.button("📥 บันทึก/อัปเดตข้อมูล CSV", use_container_width=True):
        cleaned_base = base_input.strip()
        if not validate_number(cleaned_base):
            st.error("กรุณากรอกเลขฐานให้ครบ 6 หลักก่อนบันทึก")
        else:
            with st.spinner("กำลังบันทึกข้อมูลลง GitHub และรีเฟรชระบบ..."):
                success = save_history_to_github(selected_day, input_date_str, cleaned_base)
                if success:
                    st.session_state.cache_bust += 1
                    st.cache_data.clear()
                    st.session_state.last_selected_day = None
                    st.success(f"บันทึกเลขฐาน `{cleaned_base}` ลง GitHub สำเร็จ! (`{CSV_FILE_MAP[selected_day]}`)")
                    st.rerun()
                else:
                    st.error("เกิดข้อผิดพลาดในการบันทึกข้อมูลขึ้น GitHub กรุณาตรวจสอบ Token และ Secrets อีกครั้ง")

with col_btn2:
    if st.button("🔄 รีเฟรช", use_container_width=True, help="ดึงข้อมูลล่าสุดจาก GitHub ทันที"):
        st.session_state.cache_bust += 1
        st.cache_data.clear()
        st.session_state.last_selected_day = None
        st.rerun()

st.markdown("---")
st.subheader("⚙️ Analysis Settings")
display_count = st.radio("จำนวนเลขเด่นที่ต้องการแสดง", [5, 6], index=1, horizontal=True)

if st.button("🚀 ANALYZE LAO LOTTERY", type="primary", use_container_width=True):
    cleaned_base = base_input.strip()
    if not validate_number(cleaned_base):
        st.error("กรุณากรอกเลขฐานให้ครบ 6 หลัก และใช้ตัวเลข 0-9 เท่านั้น")
    else:
        outputs, errors = calculate_all_formulas(cleaned_base)
        formula_counter, daily_counter, combined_counter, ranking = calculate_frequency(outputs, daily_number)
        top_digits = ranking[:display_count]
        digits_only = [digit for digit, _ in top_digits]

        st.markdown("---")
        st.subheader("3. เลขที่ปรากฏบ่อยจาก 15 สูตร + Daily Number")
        display_number_cards(top_digits, formula_counter, daily_counter)

        st.subheader("5. TOP PICKS")
        if len(digits_only) >= 4:
            top_4 = "".join(digits_only[:4])
            top_3 = "".join(digits_only[:3])
            top_2 = "".join(digits_only[:2])
            st.markdown(
                f"""
            <div class="pair-box">
                <div class="pair-title">⭐ ชุดเน้นพิเศษ</div>
                <span class="badge-number badge-highlight">4 ตัว: {top_4}</span>
                <span class="badge-number badge-highlight">3 ตัว: {top_3}</span>
                <span class="badge-number badge-highlight">2 ตัว: {top_2}</span>
            </div>
            """,
                unsafe_allow_html=True,
            )

        st.subheader("4. เลขเด่นจากการจัดอันดับ")
        main_group = digits_only[:3]
        secondary_group = digits_only[3:6]
        remaining_group = [str(i) for i in range(10) if str(i) not in digits_only]

        st.write("**กลุ่มเด่น:** " + " - ".join(main_group))
        st.write("**กลุ่มรอง:** " + (" - ".join(secondary_group) if secondary_group else "-"))
        st.write("**เลขอื่น ๆ:** " + (" - ".join(remaining_group) if remaining_group else "-"))

        st.markdown("---")
        st.header("🎯 SMART COMBINATION ENGINE")

        for length in [5, 4, 3, 2]:
            smart_combos = generate_smart_combinations(digits_only, length, max_results=10)
            display_number_group(f"🎲 ชุด {length} ตัว (Smart Selection)", smart_combos)

        st.markdown("---")
        st.header("📊 ANALYSIS REPORT")
        st.info(f"ผลการวิเคราะห์สำหรับเลขฐาน `{cleaned_base}` ประจำ{selected_day_th}")

        col1, col2, col3 = st.columns(3)
        col1.metric("สูตรสำเร็จ", f"{len(outputs)}/15")
        col2.metric("จำนวนหลักจากสูตร", len(outputs) * 4)
        col3.metric("Daily Number", len(daily_number))

        if errors:
            st.warning(f"พบสูตรผิดพลาด {len(errors)} สูตร")
            for name, error in errors.items():
                st.error(f"{name}: {error}")

        st.subheader("1. ผลลัพธ์จาก 15 สูตร")
        formula_rows = [{"Formula": name, "Result": result} for name, result in outputs.items()]
        st.dataframe(formula_rows, use_container_width=True, hide_index=True)

        with st.expander("ดูความถี่เลข 0-9 ทั้งหมด"):
            frequency_rows = []
            for digit in range(10):
                key = str(digit)
                frequency_rows.append(
                    {
                        "เลข": key,
                        "Formula Frequency": formula_counter[key],
                        "Daily Frequency": daily_counter[key],
                        "Total Frequency": combined_counter[key],
                    }
                )
            frequency_rows.sort(key=lambda x: (-x["Total Frequency"], int(x["เลข"])))
            st.dataframe(frequency_rows, use_container_width=True, hide_index=True)

        st.markdown("---")
        total_digits = len(outputs) * 4 + len(daily_number)
        st.caption(f"รวมจำนวนหลักที่นำมาวิเคราะห์: {total_digits} หลัก")

        st.subheader(f"📜 ประวัติการวิเคราะห์และผลรางวัล ({selected_day_th})")
        df_hist = load_day_history_from_github(selected_day)
        if not df_hist.empty:
            st.dataframe(df_hist, use_container_width=True, hide_index=True)
        else:
            st.info("ยังไม่มีประวัติการบันทึกสำหรับวันนี้")

else:
    st.markdown("---")
    st.subheader(f"📜 ประวัติย้อนหลังประจำ{selected_day_th} (`{CSV_FILE_MAP[selected_day]}`)")
    df_hist = load_day_history_from_github(selected_day)
    if not df_hist.empty:
        st.dataframe(df_hist.head(10), use_container_width=True, hide_index=True)
    else:
        st.info(f"ยังไม่มีประวัติในไฟล์ `{CSV_FILE_MAP[selected_day]}`")

    st.caption("LAO AI PROFESSIONAL v4.3 (ThaiORC Sync + Real-Time Mobile & Cache Fix)")
