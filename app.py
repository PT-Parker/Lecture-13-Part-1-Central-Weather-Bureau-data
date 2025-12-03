import json
import os
import sqlite3
from typing import Any, Dict, List

import requests
import streamlit as st
import streamlit.components.v1 as components

API_URL = "https://opendata.cwa.gov.tw/fileapi/v1/opendataapi/F-A0010-001"
DB_PATH = "data.db"
MAP_BG_URL = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 300 700'>"
    "<rect width='300' height='700' fill='none'/>"
    "<path d='M150 10 L190 100 L170 200 L200 300 L170 400 L190 500 L150 650 "
    "L120 550 L130 450 L110 350 L130 250 L120 150 Z' "
    "fill='%23d7e3f4' stroke='%237c8aa6' stroke-width='4' />"
    "</svg>"
)

REGION_POS = {
    "north": {"top": "12%", "left": "50%"},
    "northeast": {"top": "26%", "left": "70%"},
    "central": {"top": "38%", "left": "50%"},
    "south": {"top": "62%", "left": "50%"},
    "east": {"top": "38%", "left": "75%"},
    "southeast": {"top": "62%", "left": "78%"},
    "penghu": {"top": "58%", "left": "35%"},
    "kinmen": {"top": "52%", "left": "25%"},
    "matsu": {"top": "25%", "left": "20%"},
}

REGION_ORDER = ["north", "northeast", "central", "south", "east", "southeast", "penghu", "kinmen", "matsu"]


# ---------- Data helpers ----------
def to_list(val: Any) -> List[Any]:
    if isinstance(val, list):
        return val
    if val is None:
        return []
    return [val]


def num_or_none(val: Any):
    try:
        num = float(val)
        if num.is_integer():
            return int(num)
        return num
    except (TypeError, ValueError):
        return None


def pick_icon(text: str) -> str:
    if not text:
        return "ℹ"
    if any(k in text for k in ["雷", "雨", "陣", "驟"]):
        return "🌧"
    if "晴" in text:
        return "☀"
    if "雲" in text:
        return "☁"
    return "ℹ"


def build_cards(wx_daily, min_daily, max_daily, summary):
    cards = []
    for idx, item in enumerate(wx_daily[:3]):
        min_t = num_or_none(min_daily[idx]["temperature"] if idx < len(min_daily) else min_daily[0]["temperature"] if min_daily else None)
        max_t = num_or_none(max_daily[idx]["temperature"] if idx < len(max_daily) else max_daily[0]["temperature"] if max_daily else None)
        label = item.get("dataDate", "")
        if label:
            label = label[5:]  # MM-DD
        cards.append(
            {
                "label": label or f"第{idx+1}天",
                "period": item.get("dataDate", ""),
                "weatherText": item.get("weather", summary) or summary or "天氣資訊更新中",
                "minTemp": min_t,
                "maxTemp": max_t,
                "advice": summary or "請留意最新氣象資訊。",
            }
        )
    if not cards:
        cards.append(
            {
                "label": "本週概況",
                "period": "",
                "weatherText": summary or "天氣資訊更新中",
                "minTemp": None,
                "maxTemp": None,
                "advice": "請留意最新氣象資訊。",
            }
        )
    return cards


def build_advices(advice_source, summary):
    lines: List[str] = []
    if isinstance(advice_source, list):
        for item in advice_source:
            if isinstance(item, str):
                if item.strip():
                    lines.append(item.strip())
            elif isinstance(item, dict):
                parts = []
                if item.get("dataDate"):
                    parts.append(item["dataDate"])
                if item.get("accumulatedTemperature") is not None:
                    parts.append(f"積溫:{item['accumulatedTemperature']}")
                if item.get("degreeDay") is not None:
                    parts.append(f"度日:{item['degreeDay']}")
                if parts:
                    lines.append(" ".join(parts))
    if not lines and isinstance(advice_source, str) and advice_source.strip():
        lines = [seg.strip() for seg in advice_source.replace("；", "。").split("。") if seg.strip()]
    if lines:
        return lines
    return [summary or "目前暫無農事建議，請留意當地氣象資訊。"]


def parse_regions(raw: Dict[str, Any]) -> Dict[str, Any]:
    root = raw.get("cwaopendata") or raw.get("cwbopendata") or {}
    sent_time = root.get("sent")
    resource = root.get("resources", {}).get("resource")
    if isinstance(resource, list):
        resource = resource[0] if resource else {}
    data = (resource or {}).get("data", {}).get("agrWeatherForecasts", {})
    default_summary = data.get("weatherProfile", "") or ""

    forecast_locations = to_list(data.get("weatherForecasts", {}).get("location"))
    advice_lookup = {}
    for loc in to_list(data.get("agrAdvices", {}).get("agrForecasts", {}).get("location")):
        if loc.get("locationName"):
            advice_lookup[loc["locationName"]] = to_list(loc.get("weatherElements", {}).get("daily"))

    regions = []
    for loc in forecast_locations:
        name = loc.get("locationName") or "未知地區"
        wx_daily = to_list(loc.get("weatherElements", {}).get("Wx", {}).get("daily"))
        min_daily = to_list(loc.get("weatherElements", {}).get("MinT", {}).get("daily"))
        max_daily = to_list(loc.get("weatherElements", {}).get("MaxT", {}).get("daily"))
        summary = (wx_daily[0].get("weather") if wx_daily else "") or default_summary
        cards = build_cards(wx_daily, min_daily, max_daily, summary)
        advices = build_advices(advice_lookup.get(name), summary)
        regions.append(
            {
                "id": name_to_id(name),
                "name": name,
                "summary": summary or default_summary or "本週天氣資訊更新中",
                "icon": pick_icon(summary or cards[0].get("weatherText")),
                "cards": cards,
                "agrAdvices": advices,
            }
        )

    # sort regions by preferred order
    regions.sort(key=lambda r: REGION_ORDER.index(r["id"]) if r["id"] in REGION_ORDER else len(REGION_ORDER))

    return {
        "success": True,
        "source": "CWA F-A0010-001 一週農業氣象預報",
        "fetchedAt": sent_time,
        "regions": regions,
    }


def name_to_id(name: str) -> str:
    mapping = {
        "北部地區": "north",
        "中部地區": "central",
        "南部地區": "south",
        "東部地區": "east",
        "東南部地區": "southeast",
        "東北部地區": "northeast",
        "澎湖地區": "penghu",
        "金門地區": "kinmen",
        "馬祖地區": "matsu",
    }
    return mapping.get(name.strip(), name.strip().lower())


# ---------- API fetch ----------
def fetch_forecast(api_key: str) -> Dict[str, Any]:
    resp = requests.get(
        API_URL,
        params={"Authorization": api_key, "downloadType": "WEB", "format": "JSON"},
        timeout=15,
    )
    resp.raise_for_status()
    raw = resp.json()
    return parse_regions(raw)


# ---------- SQLite helpers ----------
def init_db(db_path: str = DB_PATH):
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS forecast_regions (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              fetchedAt TEXT,
              source TEXT,
              regionId TEXT,
              regionName TEXT,
              summary TEXT,
              icon TEXT,
              cards_json TEXT,
              advices_json TEXT
            );
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_forecast_fetchedAt ON forecast_regions(fetchedAt);")
        conn.commit()


def store_forecast(data: Dict[str, Any], db_path: str = DB_PATH):
    if not data or not data.get("regions"):
        return
    fetched_at = data.get("fetchedAt") or ""
    source = data.get("source", "")
    with sqlite3.connect(db_path) as conn:
        # 避免重複寫入同一批次
        if fetched_at:
            conn.execute("DELETE FROM forecast_regions WHERE fetchedAt = ?", (fetched_at,))
        for region in data["regions"]:
            conn.execute(
                """
                INSERT INTO forecast_regions (fetchedAt, source, regionId, regionName, summary, icon, cards_json, advices_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fetched_at,
                    source,
                    region.get("id"),
                    region.get("name"),
                    region.get("summary"),
                    region.get("icon"),
                    json.dumps(region.get("cards", []), ensure_ascii=False),
                    json.dumps(region.get("agrAdvices", []), ensure_ascii=False),
                ),
            )
        conn.commit()


def load_latest_forecast(db_path: str = DB_PATH) -> Dict[str, Any] | None:
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute("SELECT MAX(fetchedAt) FROM forecast_regions")
        row = cursor.fetchone()
        if not row or not row[0]:
            return None
        fetched_at = row[0]
        rows = conn.execute(
            "SELECT source, regionId, regionName, summary, icon, cards_json, advices_json FROM forecast_regions WHERE fetchedAt = ? ORDER BY regionName",
            (fetched_at,),
        ).fetchall()
        if not rows:
            return None

    regions = []
    source = rows[0][0] if rows else ""
    for r in rows:
        regions.append(
            {
                "id": r[1],
                "name": r[2],
                "summary": r[3],
                "icon": r[4],
                "cards": json.loads(r[5]),
                "agrAdvices": json.loads(r[6]),
            }
        )
    return {"success": True, "source": source, "fetchedAt": fetched_at, "regions": regions}


# ---------- UI helpers ----------
def inject_css():
    st.markdown(
        """
        <style>
        body {
          background: linear-gradient(135deg, #3a8dde, #4ca0e0);
        }
        .main {
          background: transparent;
        }
        .cwa-nav {
          display: flex;
          justify-content: space-between;
          align-items: center;
          padding: 12px 16px;
          margin-bottom: 6px;
          background: rgba(0, 60, 130, 0.25);
          border-radius: 14px;
          color: #fff;
          box-shadow: 0 6px 16px rgba(0,0,0,0.18);
        }
        .cwa-nav .brand {
          font-weight: 800;
          font-size: 1.1rem;
          letter-spacing: 0.5px;
        }
        .cwa-nav .links {
          display: flex;
          gap: 12px;
          flex-wrap: wrap;
        }
        .cwa-nav .links a {
          color: #e8f3ff;
          text-decoration: none;
          font-weight: 700;
          padding: 6px 10px;
          border-radius: 8px;
          background: rgba(255,255,255,0.1);
        }
        .cwa-nav .links a:hover {
          background: rgba(255,255,255,0.2);
        }
        .hero {
          margin: 8px 0 12px 0;
          padding: 18px 18px 16px;
          border-radius: 16px;
          background: linear-gradient(120deg, rgba(27,101,182,0.9), rgba(34,137,214,0.9));
          color: #fff;
          box-shadow: 0 10px 24px rgba(0,0,0,0.28);
        }
        .hero h1 {
          margin: 0 0 6px 0;
          font-size: 1.6rem;
          font-weight: 800;
          letter-spacing: 0.4px;
        }
        .hero .meta {
          display: flex;
          gap: 12px;
          flex-wrap: wrap;
          font-size: 0.95rem;
          opacity: 0.92;
        }
        .hero .actions {
          margin-top: 10px;
          display: flex;
          gap: 10px;
          flex-wrap: wrap;
        }
        .btn-ghost {
          padding: 8px 12px;
          border-radius: 10px;
          border: 1px solid rgba(255,255,255,0.55);
          background: rgba(255,255,255,0.12);
          color: #fff;
          font-weight: 700;
          text-decoration: none;
          box-shadow: 0 4px 12px rgba(0,0,0,0.25);
        }
        .btn-ghost:hover { background: rgba(255,255,255,0.22); }
        .feature-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
          gap: 10px;
          margin: 6px 0 14px 0;
        }
        .feature-card {
          background: rgba(0,60,130,0.28);
          border-radius: 12px;
          padding: 10px 12px;
          color: #fff;
          box-shadow: 0 6px 14px rgba(0,0,0,0.2);
          text-decoration: none;
          display: flex;
          flex-direction: column;
          gap: 6px;
        }
        .feature-card:hover {
          background: rgba(0,60,130,0.36);
        }
        .feature-card .title {
          font-weight: 800;
          letter-spacing: 0.3px;
        }
        .card {
          background: #1d65b6;
          padding: 14px;
          border-radius: 14px;
          color: #fff;
          box-shadow: 0 6px 16px rgba(0,0,0,0.25);
        }
        .advices {
          background: rgba(0,60,130,0.35);
          padding: 12px;
          border-radius: 12px;
          box-shadow: 0 6px 16px rgba(0,0,0,0.25);
        }
        .map-box {
          position: relative;
          width: 100%;
          height: 420px;
          border-radius: 18px;
          background: linear-gradient(180deg, #7bb5f5, #4f8fda);
          box-shadow: 0 6px 16px rgba(0,0,0,0.25);
          overflow: hidden;
        }
        .badge {
          position: absolute;
          width: 68px;
          height: 68px;
          border-radius: 50%;
          background: #fff;
          color: #333;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          font-size: 0.78rem;
          box-shadow: 0 4px 10px rgba(0,0,0,0.25);
          transform: translate(-50%, -50%);
          cursor: pointer;
          transition: transform 0.12s ease, box-shadow 0.12s ease;
        }
        .badge .icon { font-size: 1.5rem; }
        .badge.active {
          transform: translate(-50%, -55%);
          box-shadow: 0 8px 16px rgba(0,0,0,0.35);
        }
        .small-note { color: rgba(255,255,255,0.85); }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_cards(cards: List[Dict[str, Any]]):
    cols = st.columns(3)
    for idx, card in enumerate(cards[:3]):
        with cols[idx]:
            with st.container():
                st.markdown(
                    f"""
                    <div class="card">
                      <div style="font-weight:800;">{card.get('label','')}</div>
                      <div style="opacity:0.9;font-size:0.9rem;">{card.get('period','')}</div>
                      <div style="font-size:1.4rem;font-weight:800;margin-top:6px;">{format_temp(card.get('minTemp'), card.get('maxTemp'))}</div>
                      <div style="margin-top:4px;">{card.get('weatherText','')}</div>
                      <div style="margin-top:8px;opacity:0.9;font-size:0.9rem;">{card.get('advice','')}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def format_temp(min_t, max_t):
    has_min = min_t is not None
    has_max = max_t is not None
    if has_min and has_max:
        return f"{min_t}° ~ {max_t}°C"
    if has_min:
        return f"{min_t}°C"
    if has_max:
        return f"{max_t}°C"
    return "—"


def render_badges(regions, active_id):
    # 使用 Google Maps embed（不疊徽章，僅作背景）
    google_iframe = (
        "https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!"
        "1d905514.6680992508!2d120.18896975!3d23.59832055!2m3!1f0!2f0!"
        "3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x346ef3065ae1be71%3A0x5ec07b3b317f12ce!"
        "2z5Y-w5Lit5biC!5e0!3m2!1szh-TW!2stw!4v1700000000000!5m2!1szh-TW!2stw"
    )

    html = f"""
    <div class="map-box">
      <iframe class="map-iframe" src="{google_iframe}" allowfullscreen="" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>
    </div>
    <style>
      .map-box {{
        position: relative;
        width: 100%;
        height: 420px;
        border-radius: 18px;
        background-color: #7bb5f5;
        box-shadow: 0 6px 16px rgba(0,0,0,0.25);
        overflow: hidden;
      }}
      .map-iframe {{
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        border: 0;
        filter: grayscale(20%) saturate(110%);
      }}
    </style>
    """
    components.html(html, height=450)


def render_region_pills(regions, active_id):
    pills = ""
    for r in regions:
        active_cls = "active" if r["id"] == active_id else ""
        pills += f"""
        <div class="pill {active_cls}">
          <span class="pill-icon">{r.get('icon','ℹ')}</span>
          <span>{r.get('name','')}</span>
        </div>
        """
    st.markdown(
        f"""
        <div class="pill-row">
          {pills}
        </div>
        <style>
        .pill-row {{
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          margin-top: 8px;
        }}
        .pill {{
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 8px 12px;
          border-radius: 12px;
          background: rgba(255,255,255,0.16);
          color: #fff;
          font-weight: 700;
          box-shadow: 0 3px 10px rgba(0,0,0,0.2);
        }}
        .pill.active {{
          background: #1d65b6;
        }}
        .pill-icon {{
          font-size: 1rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_nav():
    st.markdown(
        """
        <div class="cwa-nav">
          <div class="brand">交通部中央氣象署 · 一週農業氣象預報</div>
          <div class="links">
            <a href="https://www.cwa.gov.tw/V8/C/W/OBS_Temp.html" target="_blank">範例網頁</a>
            <a href="https://opendata.cwa.gov.tw/userLogin" target="_blank">CWA Login</a>
            <a href="https://opendata.cwa.gov.tw/dataset/forecast/F-A0010-001" target="_blank">資料集說明</a>
            <a href="https://opendata.cwa.gov.tw/fileapi/v1/opendataapi/F-A0010-001?Authorization=CWA-1FFDDAEC-161F-46A3-BE71-93C32C52829F&downloadType=WEB&format=JSON" target="_blank">JSON 範例</a>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero(data):
    fetched_at = data.get("fetchedAt") or "N/A"
    source = data.get("source", "CWA F-A0010-001")
    st.markdown(
        f"""
        <div class="hero">
          <h1>一週農業氣象預報</h1>
          <div class="meta">
            <span>資料來源：{source}</span>
            <span>更新時間：{fetched_at}</span>
            <span>本機資料庫：data.db</span>
          </div>
          <div class="actions">
            <a class="btn-ghost" href="https://www.cwa.gov.tw/V8/C/W/OBS_Temp.html" target="_blank">溫度範例頁</a>
            <a class="btn-ghost" href="https://opendata.cwa.gov.tw/userLogin" target="_blank">OpenData 登入</a>
            <a class="btn-ghost" href="https://opendata.cwa.gov.tw/dataset/forecast/F-A0010-001" target="_blank">資料集說明</a>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_feature_links():
    st.markdown(
        """
        <div class="feature-grid">
          <div class="feature-card">
            <div class="title">衛星</div>
            <div>查看衛星雲圖與即時資訊</div>
            <img src="https://www.cwa.gov.tw/Data/satellite/LCC_TRGB_1000/LCC_TRGB_1000_forPreview.jpg" style="width:100%;border-radius:10px;box-shadow:0 4px 12px rgba(0,0,0,0.25);" loading="lazy" />
          </div>
          <div class="feature-card">
            <div class="title">雷達</div>
            <div>雷達迴波與降雨分布</div>
            <img src="https://www.cwa.gov.tw/Data/radar/CV1_TW_1000_forPreview.png" style="width:100%;border-radius:10px;box-shadow:0 4px 12px rgba(0,0,0,0.25);" loading="lazy" />
          </div>
          <div class="feature-card">
            <div class="title">雨量</div>
            <div>累積雨量與即時觀測</div>
            <img src="https://www.cwa.gov.tw/Data/rainfall/QZJ_forPreview.jpg" style="width:100%;border-radius:10px;box-shadow:0 4px 12px rgba(0,0,0,0.25);" loading="lazy" />
          </div>
          <div class="feature-card">
            <div class="title">氣象開放資料</div>
            <div>更多 API 與資料下載</div>
            <div style="margin-top:6px;">可於下方 JSON 範例區直接查看示範 API 資料。</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_resource_embeds():
    st.markdown(
        """
        <div class="feature-grid">
          <div class="feature-card">
            <div class="title">OBS 溫度範例頁</div>
            <div>內嵌預覽因限制無法顯示，以下提供主要重點：</div>
            <ul style="padding-left:18px;line-height:1.6;">
              <li>顯示全台測站溫度分布。</li>
              <li>上方時間列可切換觀測時刻。</li>
              <li>點擊區域可查看詳細數值。</li>
            </ul>
          </div>
          <div class="feature-card">
            <div class="title">F-A0010-001 資料集說明</div>
            <div>摘要重點：</div>
            <ul style="padding-left:18px;line-height:1.6;">
              <li>資料源：一週農業氣象預報。</li>
              <li>含地區天氣概況、溫度範圍、農事建議。</li>
              <li>查詢參數：Authorization、downloadType=WEB、format=JSON。</li>
            </ul>
          </div>
          <div class="feature-card">
            <div class="title">API JSON 範例（節錄）</div>
            <div style="max-height:360px;overflow:auto;background:rgba(0,0,0,0.3);padding:10px;border-radius:10px;font-family:monospace;">
<pre style="margin:0;white-space:pre-wrap;color:#e8f3ff;">
{ "cwaopendata": {{
  "datasetName": "一週農業氣象預報",
  "dataid": "F-A0010-001",
  "resources": {{
    "resource": {{
      "metadata": {{
        "resourceName": "中央氣象署氣候服務_農業氣象一週預報"
      }},
      "data": {{
        "agrWeatherForecasts": {{
          "weatherProfile": "…",
          "weatherForecasts": {{ "location": [{{"locationName":"北部地區",…}}] }},
          "agrAdvices": {{ … }}
        }}
      }}
    }}
  }}
}}}
</pre>
            </div>
          </div>
        </div>
        <div style="margin-top:6px; color:#e8f3ff; opacity:0.9;">（說明：外站禁止 iframe，改以文字摘要與節錄 JSON 呈現，不再跳轉。）</div>
        """,
        unsafe_allow_html=True,
    )


# ---------- Main app ----------
def main():
    st.set_page_config(page_title="一週農業氣象預報", layout="wide")
    inject_css()
    init_db()

    status_placeholder = st.empty()

    default_key = os.getenv("CWA_API_KEY", "CWA-1FFDDAEC-161F-46A3-BE71-93C32C52829F")
    try:
        # 如有設定 secrets，會覆蓋環境變數/內建預設值
        default_key = st.secrets["CWA_API_KEY"]
    except Exception:
        pass

    # 自動載入：若 session 沒資料則用預設 key 抓取；失敗則嘗試讀本機 data.db
    if "forecast" not in st.session_state:
        if not default_key:
            status_placeholder.error("找不到 API key，請設定環境變數 CWA_API_KEY 或在 secrets 提供。")
            return
        try:
            data = fetch_forecast(default_key)
            st.session_state["forecast"] = data
            store_forecast(data)
            status_placeholder.success("已自動取得最新資料並寫入 data.db")
        except Exception as exc:  # noqa: BLE001
            status_placeholder.warning(f"線上讀取失敗，改讀本機 data.db：{exc}")
            loaded = load_latest_forecast()
            if loaded:
                st.session_state["forecast"] = loaded
                status_placeholder.info(f"已載入本機資料（{loaded.get('fetchedAt','')}）")
            else:
                status_placeholder.error("無法取得資料，也沒有本機備份。")
                return

    data = st.session_state.get("forecast")
    if not data:
        st.info("尚未取得資料。")
        return

    render_nav()
    render_hero(data)
    render_feature_links()
    render_resource_embeds()

    regions = data.get("regions", [])
    if not regions:
        st.warning("目前沒有可用資料，請稍後再試。")
        return

    region_names = [r["name"] for r in regions]
    active_region = st.radio("選擇分區", region_names, horizontal=True, index=0)
    region = next((r for r in regions if r["name"] == active_region), regions[0])

    left, right = st.columns([0.6, 0.4])

    with left:
        st.subheader(region["name"])
        st.caption(f"更新時間：{data.get('fetchedAt') or 'N/A'}")
        render_cards(region.get("cards", []))

        st.markdown("### 農事建議")
        st.markdown('<div class="advices">', unsafe_allow_html=True)
        for adv in region.get("agrAdvices", []):
            st.markdown(f"- {adv}")
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.subheader("台灣分區概況")
        st.caption("點選左側分區切換；下方列出各分區概況（不覆蓋在地圖上）")
        render_badges(regions, region["id"])
        render_region_pills(regions, region["id"])
        st.markdown(f"<p class='small-note'>資料來源：{data.get('source','')}</p>", unsafe_allow_html=True)
        st.markdown(f"<p class='small-note'>本機資料庫：data.db（最新批次 {data.get('fetchedAt','N/A')}）</p>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
