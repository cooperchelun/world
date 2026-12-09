"""靜宜夜行者｜PU Night Club 校園揪團平台"""
from datetime import date, time
import math
import os
from urllib.parse import quote_plus

import folium
import requests
import streamlit as st
from streamlit_folium import st_folium
from streamlit_geolocation import streamlit_geolocation


st.set_page_config(
    page_title="靜宜夜行者｜PU Night Club",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# 深色系客製化 CSS 樣式注入（含地圖夜間濾鏡）
# ==========================================
st.markdown(
    """
    <style>
    /* 全局背景與文字顏色 */
    .stApp {
        background-color: #0B0E14;
        color: #E6EDF3;
    }
    
    /* 側邊欄深色化 */
    [data-testid="stSidebar"] {
        background-color: #111620;
        border-right: 1px solid #21262D;
    }

    /* 標題漸層效果 */
    .main-title {
        font-size: 2.5rem;
        font-weight: 800;
        background: linear-gradient(90deg, #A78BFA 0%, #38BDF8 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    
    .sub-caption {
        color: #8B949E;
        font-size: 1rem;
        margin-bottom: 1.5rem;
    }

    /* 卡片容器樣式 */
    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #151B26;
        border: 1px solid #2A3441 !important;
        border-radius: 12px;
        padding: 0.5rem;
        transition: border-color 0.2s ease;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: #7C3AED !important;
    }

    /* 標籤徽章 (Badge) */
    .category-badge {
        display: inline-block;
        padding: 3px 10px;
        font-size: 0.8rem;
        font-weight: 600;
        border-radius: 20px;
        background-color: rgba(124, 58, 237, 0.2);
        color: #C4B5FD;
        border: 1px solid rgba(124, 58, 237, 0.4);
        margin-right: 8px;
    }

    .status-open {
        display: inline-block;
        padding: 3px 10px;
        font-size: 0.8rem;
        font-weight: 600;
        border-radius: 20px;
        background-color: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.4);
    }

    .status-full {
        display: inline-block;
        padding: 3px 10px;
        font-size: 0.8rem;
        font-weight: 600;
        border-radius: 20px;
        background-color: rgba(239, 68, 68, 0.15);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.4);
    }

    /* 主要按鈕漸層 */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #7C3AED 0%, #2563EB 100%);
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }
    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(135deg, #6D28D9 0%, #1D4ED8 100%);
        box-shadow: 0 0 12px rgba(124, 58, 237, 0.5);
    }

    /* 數據指標 (Metric) 區塊美化 */
    [data-testid="stMetric"] {
        background-color: #151B26;
        border: 1px solid #262F3D;
        padding: 12px 16px;
        border-radius: 10px;
    }

    /* 讓 OpenStreetMap 地圖自動轉為深色夜間模式 */
    iframe[title="streamlit_folium.st_folium"] {
        filter: invert(90%) hue-rotate(180deg) brightness(95%) contrast(90%);
        border-radius: 12px;
        border: 1px solid #2A3441;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# 靜宜大學預設座標（沙鹿區台灣大道七段200號）
MAP_START = [24.2257, 120.5772]
CATEGORIES = [
    "深夜讀書／專題",
    "北勢東宵夜團",
    "夜跑／球場約戰",
    "下山共乘／拼車",
]

DEMO = []


def secret(name):
    try:
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return os.getenv(name, "").strip()


URL = secret("GAS_WEB_APP_URL")
TOKEN = secret("GAS_API_TOKEN")

if "demo_events" not in st.session_state:
    st.session_state.demo_events = [dict(item) for item in DEMO]
if "demo_joins" not in st.session_state:
    st.session_state.demo_joins = []

for key, value in {
    "pick_lat": MAP_START[0],
    "pick_lng": MAP_START[1],
    "picked": False,
    "handled_click": None,
    "map_center": MAP_START[:],
    "map_zoom": 16,
    "map_key_id": 0,
    "place": "",
    "address": "",
    "origin_lat": None,
    "origin_lng": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = value


def request_api(endpoint, token, payload):
    response = requests.post(
        endpoint,
        json={**payload, "token": token},
        timeout=20,
    )
    response.raise_for_status()
    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError(
            "後端回傳格式非 JSON，請檢查 GAS 部署權限與 /exec 網址"
        ) from exc
    if data.get("status") != "ok":
        raise RuntimeError(data.get("message", "雲端伺服器回傳錯誤"))
    return data


def gas_post(payload):
    return request_api(URL, TOKEN, payload)


@st.cache_data(ttl=20)
def fetch_events(endpoint, token):
    return request_api(
        endpoint,
        token,
        {"action": "listEvents"},
    ).get("events", [])


def get_events():
    if URL:
        if not TOKEN:
            raise RuntimeError("系統尚未設定 GAS_API_TOKEN")
        return fetch_events(URL, TOKEN)
    return st.session_state.demo_events


def distance_km(lat1, lng1, lat2, lng2):
    """Haversine 公式：計算兩點間地表直線距離。"""
    earth_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    value = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    )
    return 2 * earth_km * math.asin(math.sqrt(value))


def show_flash_message():
    message = st.session_state.pop("success_message", None)
    if message:
        st.toast(message, icon="✨")
        st.success(message)


def is_full(item):
    try:
        return int(item.get("joined", 0)) >= int(item.get("capacity", 0))
    except (TypeError, ValueError):
        return False


# ==========================================
# 側邊欄：定位與篩選器
# ==========================================
with st.sidebar:
    st.markdown("### 🛰️ 定位與雷達設定")
    mode = st.radio(
        "出發座標來源",
        ["自動偵測目前位置", "手動輸入經緯度"],
        horizontal=True,
    )
    origin_lat = origin_lng = None

    if mode == "自動偵測目前位置":
        position = streamlit_geolocation()
        if (
            position
            and position.get("latitude") is not None
            and position.get("longitude") is not None
        ):
            st.session_state.origin_lat = float(position["latitude"])
            st.session_state.origin_lng = float(position["longitude"])

        origin_lat = st.session_state.origin_lat
        origin_lng = st.session_state.origin_lng

        if origin_lat is not None and origin_lng is not None:
            st.success(f"已鎖定座標 ({origin_lat:.4f}, {origin_lng:.4f})")
        else:
            st.info("點擊上方按鈕開啟定位，系統將自動計算你與聚會點的距離。")
    else:
        col_lat, col_lng = st.columns(2)
        with col_lat:
            origin_lat = st.number_input(
                "緯度 (Lat)",
                min_value=-90.0,
                max_value=90.0,
                value=float(MAP_START[0]),
                format="%.5f",
            )
        with col_lng:
            origin_lng = st.number_input(
                "經度 (Lng)",
                min_value=-180.0,
                max_value=180.0,
                value=float(MAP_START[1]),
                format="%.5f",
            )

    st.divider()
    st.markdown("### 🎛️ 篩選條件")
    category_filter = st.selectbox(
        "揪團主題",
        ["全部主題"] + CATEGORIES,
    )
    keyword = st.text_input(
        "關鍵字搜尋",
        placeholder="輸入北勢東、思高、圖書館...",
    )
    max_km = st.slider("搜尋半徑（直線公里）", 1, 50, 15)
    hide_full = st.toggle("只看尚有名額的團", value=False)
    include_unknown = st.toggle("包含未標記座標的活動", value=True)

    st.divider()
    if URL and TOKEN:
        st.caption("🟢 雲端資料庫連線中 (Google Sheets)")
    elif URL and not TOKEN:
        st.caption("🔴 缺少 API Token，無法寫入雲端")
    else:
        st.caption("🟡 本機展示模式（重新整理後資料將清空）")


# ==========================================
# 主畫面頂部：標題與即時狀態看板
# ==========================================
st.markdown('<div class="main-title">🌙 靜宜夜行者｜PU Night Club</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-caption">靜宜人的即時揪團雷達 —— 宵夜、讀書、夜跑、共乘，一鍵找到同頻夥伴。</div>',
    unsafe_allow_html=True,
)
show_flash_message()

try:
    events = get_events()
except Exception as exc:
    st.error(f"無法載入最新揪團資料：{exc}")
    events = []

# 篩選與距離計算邏輯
shown = []
search_text = keyword.strip().casefold()

for item in events:
    lat, lng = item.get("lat"), item.get("lng")
    try:
        if (
            origin_lat is not None
            and origin_lng is not None
            and lat is not None
            and lng is not None
        ):
            item["distance"] = distance_km(
                float(origin_lat),
                float(origin_lng),
                float(lat),
                float(lng),
            )
        else:
            item["distance"] = None
    except (TypeError, ValueError):
        item["distance"] = None

    if category_filter != "全部主題" and item.get("category") != category_filter:
        continue

    if search_text:
        searchable = " ".join(
            str(item.get(field, ""))
            for field in ("title", "place", "address", "category", "host")
        ).casefold()
        if search_text not in searchable:
            continue

    if hide_full and is_full(item):
        continue

    if item["distance"] is None:
        if include_unknown:
            shown.append(item)
    elif item["distance"] <= max_km:
        shown.append(item)

shown.sort(
    key=lambda item: (
        item["distance"] if item["distance"] is not None else math.inf
    )
)

# 頂部統計儀表板 (KPI Metrics)
open_count = sum(1 for e in shown if not is_full(e))
valid_dists = [e["distance"] for e in shown if e["distance"] is not None]
nearest_str = f"{min(valid_dists):.2f} km" if valid_dists else "尚未定位"

m1, m2, m3 = st.columns(3)
m1.metric("📡 雷達範圍內揪團", f"{len(shown)} 團")
m2.metric("🔥 尚可報名名額", f"{open_count} 團")
m3.metric("📍 距離你最近", nearest_str)

st.write("")

# ==========================================
# 主內容區：雙欄排版 (左側清單 / 右側地圖開團)
# ==========================================
left, right = st.columns([1.35, 1], gap="large")

with left:
    st.subheader("⚡ 即時揪團動態")

    if not shown:
        st.info("目前雷達範圍內沒有符合條件的活動，試著放寬搜尋距離，或在右側親自發起一團！")

    for item in shown:
        full_flag = is_full(item)
        with st.container(border=True):
            status_html = (
                '<span class="status-full">已額滿</span>'
                if full_flag
                else '<span class="status-open">招募中</span>'
            )
            st.markdown(
                f'<span class="category-badge">{item.get("category", "一般")}</span>{status_html}',
                unsafe_allow_html=True,
            )

            st.markdown(f"#### {item.get('title', '未命名揪團')}")

            info_col, stat_col = st.columns([1.6, 1])
            with info_col:
                st.markdown(f"🕒 **時間**：`{item.get('date', '')}` `{item.get('time', '')}`")
                st.markdown(f"📍 **地點**：{item.get('place', '')}（{item.get('address', '')}）")
                st.markdown(f"👑 **主揪**：{item.get('host', '')}")

            with stat_col:
                dist = item.get("distance")
                dist_display = f"{dist:.2f} km" if dist is not None else "未知距離"
                st.markdown(f"📏 **距離**：`{dist_display}`")
                st.markdown(
                    f"👥 **人數**：**{item.get('joined', 0)}** / {item.get('capacity', 0)} 人"
                )

                destination = (
                    f"{item.get('lat')},{item.get('lng')}"
                    if item.get("lat") is not None and item.get("lng") is not None
                    else item.get("address", "")
                )
                if origin_lat is not None and origin_lng is not None:
                    maps_url = (
                        "https://www.google.com/maps/dir/?api=1"
                        f"&origin={quote_plus(f'{origin_lat},{origin_lng}')}"
                        f"&destination={quote_plus(str(destination))}"
                    )
                else:
                    maps_url = (
                        "https://www.google.com/maps/search/?api=1"
                        f"&query={quote_plus(str(destination))}"
                    )
                st.link_button("🗺️ 開啟導航", maps_url, use_container_width=True)

            if not full_flag:
                with st.form(f"join_{item.get('id')}", border=False):
                    f_col1, f_col2 = st.columns([2.2, 1])
                    with f_col1:
                        name = st.text_input(
                            "報名暱稱",
                            key=f"name_{item.get('id')}",
                            placeholder="輸入你的系級或暱稱（例：資工大二 Leo）",
                            label_visibility="collapsed",
                        )
                    with f_col2:
                        join = st.form_submit_button(
                            "立即加入",
                            type="primary",
                            use_container_width=True,
                        )

                if join:
                    try:
                        if not name.strip():
                            raise ValueError("請先輸入你的報名暱稱")

                        if URL:
                            gas_post(
                                {
                                    "action": "joinEvent",
                                    "eventId": item["id"],
                                    "name": name.strip(),
                                }
                            )
                            fetch_events.clear()
                        else:
                            target = next(
                                row
                                for row in st.session_state.demo_events
                                if row["id"] == item["id"]
                            )
                            already_joined = any(
                                row["eventId"] == item["id"]
                                and row["name"].casefold() == name.strip().casefold()
                                for row in st.session_state.demo_joins
                            )
                            if already_joined:
                                raise ValueError("這個暱稱已經在名單中囉！")
                            if is_full(target):
                                raise ValueError("抱歉，剛剛最後一個名額被搶走了！")
                            target["joined"] += 1
                            st.session_state.demo_joins.append(
                                {
                                    "eventId": item["id"],
                                    "name": name.strip(),
                                }
                            )

                        st.session_state.success_message = f"成功加入「{item.get('title')}」！"
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))


with right:
    st.subheader("📍 地圖標點發起新團")
    st.caption("步驟 1：點擊地圖選擇集合點，或直接使用你目前的 GPS 位置。")

    # ==========================================
    # 新增：一鍵使用目前定位按鈕與回到目前位置按鈕
    # ==========================================
    has_origin = origin_lat is not None and origin_lng is not None
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        if st.button(
            "🎯 設目前位置為集合點",
            disabled=not has_origin,
            use_container_width=True,
            help="需先在左側邊欄取得定位",
        ):
            st.session_state.pick_lat = round(float(origin_lat), 7)
            st.session_state.pick_lng = round(float(origin_lng), 7)
            st.session_state.picked = True
            st.session_state.map_center = [float(origin_lat), float(origin_lng)]
            st.session_state.map_zoom = 17
            st.session_state.map_key_id += 1
            st.rerun()

    with btn_col2:
        if st.button(
            "🧭 地圖移至我的位置",
            disabled=not has_origin,
            use_container_width=True,
            help="將地圖中心對準你目前所在位置",
        ):
            st.session_state.map_center = [float(origin_lat), float(origin_lng)]
            st.session_state.map_zoom = 17
            st.session_state.map_key_id += 1
            st.rerun()

    if not has_origin:
        st.caption("💡 提示：在左側邊欄按下定位按鈕後，即可在地圖上看到你的藍點並一鍵設為集合點。")

    map_obj = folium.Map(
        location=st.session_state.map_center,
        zoom_start=st.session_state.map_zoom,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    # 在地圖上標示「我的目前位置」（藍色雷達光圈）
    if has_origin:
        folium.CircleMarker(
            location=[float(origin_lat), float(origin_lng)],
            radius=9,
            color="#2563EB",
            fill=True,
            fill_color="#3B82F6",
            fill_opacity=0.85,
            tooltip="我的目前位置",
            popup="你目前在這裡",
        ).add_to(map_obj)

    # 在地圖上標示「已選取的集合地點」（圖釘）
    if st.session_state.picked:
        selected = [
            float(st.session_state.pick_lat),
            float(st.session_state.pick_lng),
        ]
        folium.Marker(
            selected,
            tooltip="集合地點",
            popup="活動集合座標",
            icon=folium.Icon(color="red", icon="map-marker"),
        ).add_to(map_obj)

    map_key = f"place_picker_{st.session_state.map_key_id}"
    result = st_folium(
        map_obj,
        height=340,
        use_container_width=True,
        key=map_key,
        returned_objects=["last_clicked", "bounds", "zoom"],
    )

    if result:
        bounds = result.get("bounds") or {}
        southwest = bounds.get("_southWest")
        northeast = bounds.get("_northEast")
        if southwest and northeast:
            try:
                st.session_state.map_center = [
                    (float(southwest["lat"]) + float(northeast["lat"])) / 2,
                    (float(southwest["lng"]) + float(northeast["lng"])) / 2,
                ]
            except (KeyError, TypeError, ValueError):
                pass

        zoom = result.get("zoom")
        if isinstance(zoom, (int, float)):
            st.session_state.map_zoom = int(zoom)

        click = result.get("last_clicked")
        if (
            click
            and click.get("lat") is not None
            and click.get("lng") is not None
        ):
            new_click = (
                round(float(click["lat"]), 7),
                round(float(click["lng"]), 7),
            )
            if new_click != st.session_state.handled_click:
                st.session_state.handled_click = new_click
                st.session_state.pick_lat = new_click[0]
                st.session_state.pick_lng = new_click[1]
                st.session_state.picked = True
                st.rerun()

    if st.session_state.picked:
        st.success(
            f"📌 已鎖定集合座標：`{st.session_state.pick_lat:.5f}, {st.session_state.pick_lng:.5f}`"
        )
    else:
        st.warning("尚未選取集合地點，請點擊上方地圖或使用目前位置。")

    with st.container(border=True):
        st.caption("步驟 2：填寫揪團資訊並發布")

        with st.form("create_event", border=False):
            title = st.text_input(
                "揪團標題",
                placeholder="例：北勢東路吃宵夜、蓋夏B1微積分衝刺",
            )

            c1, c2 = st.columns(2)
            with c1:
                category = st.selectbox("主題分類", CATEGORIES)
            with c2:
                capacity = st.number_input(
                    "總人數上限（含主揪）",
                    min_value=2,
                    max_value=30,
                    value=4,
                )

            d1, d2 = st.columns(2)
            with d1:
                event_date = st.date_input(
                    "集合日期",
                    value=date.today(),
                    min_value=date.today(),
                )
            with d2:
                event_time = st.time_input(
                    "集合時間",
                    value=time(21, 0),
                )

            place = st.text_input(
                "集合地標名稱",
                key="place",
                placeholder="例：思高學苑門口、校門口警衛室旁",
            )
            address = st.text_input(
                "補充說明／暗號",
                key="address",
                placeholder="例：穿黑色外套、預計待兩小時",
            )
            host = st.text_input(
                "主揪暱稱",
                placeholder="例：企管大三 Allen",
            )

            submit = st.form_submit_button(
                "🚀 發布揪團",
                type="primary",
                use_container_width=True,
            )

        if submit:
            if not st.session_state.picked:
                st.error("請先在上方地圖點擊集合位置！")
            elif not all(
                [title.strip(), place.strip(), address.strip(), host.strip()]
            ):
                st.error("請完整填寫標題、地標、補充說明與主揪暱稱。")
            else:
                payload = {
                    "action": "createEvent",
                    "title": title.strip(),
                    "category": category,
                    "date": event_date.isoformat(),
                    "time": event_time.strftime("%H:%M"),
                    "place": place.strip(),
                    "address": address.strip(),
                    "capacity": int(capacity),
                    "host": host.strip(),
                    "lat": st.session_state.pick_lat,
                    "lng": st.session_state.pick_lng,
                }

                try:
                    if URL:
                        if not TOKEN:
                            raise RuntimeError("系統尚未設定 GAS_API_TOKEN")
                        gas_post(payload)
                        fetch_events.clear()
                    else:
                        event_id = (
                            f"D{len(st.session_state.demo_events) + 1:03}"
                        )
                        st.session_state.demo_events.append(
                            {
                                **payload,
                                "id": event_id,
                                "joined": 1,
                            }
                        )
                        st.session_state.demo_joins.append(
                            {
                                "eventId": event_id,
                                "name": host.strip(),
                            }
                        )

                    st.session_state.picked = False
                    st.session_state.handled_click = None
                    st.session_state.map_key_id += 1
                    st.session_state.success_message = (
                        "揪團發布成功！系統已自動為你保留 1 個主揪名額。"
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"發布失敗：{exc}")


st.divider()
st.caption(
    "🌙 靜宜夜行者 PU Night Club ｜ 地圖圖資 © OpenStreetMap contributors。"
    "直線距離採 Haversine 球面公式估算；個人即時定位僅用於瀏覽器端距離計算，不會上傳至資料庫。"
)
