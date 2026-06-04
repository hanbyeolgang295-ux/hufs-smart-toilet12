import streamlit as st
import pandas as pd
import random
import math
import time
import altair as alt

# =================================================================
# 🔬 HUFS HUMANITIES BUILDING FIELD MEASUREMENT CONSTANTS (FOR TOMORROW)
# =================================================================
# 내일 실측 후 아래 상수 값을 직접 변경하여 앱의 혼잡도 및 대기 시간 공식을 튜닝할 수 있습니다.
TOTAL_CHAMBERS_35F = 8        # 3층 및 5층 여자화장실 실측 칸 개수
TOTAL_CHAMBERS_1F = 7         # 1층 여자화장실 실측 칸 개수 (도면 기준 7칸)
AVG_USAGE_TIME_MIN = 2.0      # 1인당 평균 이용 시간 T (분)
PEOPLE_PER_TILE_ZONE = 3      # 복도 바닥 타일 1개 Zone당 대기 가능 인원 (명)
WAIT_TIME_ALPHA_MIN = 0.5     # 대기 지연 보정상수 alpha (분)

# GPS Settings
CAMPUS_LAT = 37.5972          # 한국외대 인문과학관 위도 (목적지 화장실)
CAMPUS_LON = 127.0583         # 한국외대 인문과학관 경도

# 사회과학관 좌표 (사용자의 현재 기본 위치)
SOC_LAT = 37.5962             # 한국외대 사회과학관 위도
SOC_LON = 127.0578             # 한국외대 사회과학관 경도
# =================================================================

# 하버사인 수식 기반 거리 연산 함수 (NameError 해결을 위해 호출부보다 훨씬 앞에 정의)
def get_distance(lat1, lon1, lat2, lon2):
    R = 6371000 # meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi/2) * math.sin(delta_phi/2) + \
        math.cos(phi1) * math.cos(phi2) * \
        math.sin(delta_lambda/2) * math.sin(delta_lambda/2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

# 페이지 설정
st.set_page_config(
    page_title="HUFS 스마트 캠퍼스: 인문관 화장실 현황",
    page_icon="🚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ----------------- 세션 상태 초기화 (1F, 3F, 5F 상태 독립 관리) -----------------
if "initialized" not in st.session_state:
    st.session_state.initialized = True
    st.session_state.current_floor = "1층"
    
    # 1층 초기 상태 (도면 기준 7칸 고정)
    st.session_state.chambers_1F = ["사용중", "사용중", "사용가능", "사용중", "사용가능", "사용가능", "사용중"]
    st.session_state.queue_1F = 2
    
    # 3층 초기 상태 (도면 기준 8칸 고정 - 초기 혼잡도 대기시간 연출을 위해 사용중/사용불가로만 구성)
    st.session_state.chambers_3F = ["사용중", "사용중", "사용불가", "사용중", "사용중", "사용중", "사용불가", "사용중"]
    st.session_state.queue_3F = 3
    
    # 5층 초기 상태 (도면 기준 8칸 고정 - 초기 혼잡도 대기시간 연출을 위해 사용중/사용불가로만 구성)
    st.session_state.chambers_5F = ["사용중", "사용중", "사용중", "사용중", "사용중", "사용중", "사용불가", "사용중"]
    st.session_state.queue_5F = 2

    # 사용자 고장 신고 기록 리스트
    st.session_state.reports = []

    # 위치 정보 초기화 (사회과학관 기준)
    st.session_state.user_lat = SOC_LAT
    st.session_state.user_lon = SOC_LON
    st.session_state.location_name = "한국외대 사회과학관"

# ----------------- 층별 가용성 및 실시간 대기 계산 -----------------
# 1층 (7칸 기준 연산)
u1_occ = st.session_state.chambers_1F.count("사용중")
u1_out = st.session_state.chambers_1F.count("사용불가")
u1_avail = TOTAL_CHAMBERS_1F - u1_occ - u1_out
is_1f_disabled = u1_avail > 0
if is_1f_disabled:
    st.session_state.queue_1F = 0
    display_queue_1F = 0
    u1_wait = 0.0
else:
    display_queue_1F = st.session_state.queue_1F
    u1_wait = round((display_queue_1F * AVG_USAGE_TIME_MIN) / max(1, (TOTAL_CHAMBERS_1F - u1_out)), 1) if display_queue_1F > 0 else 0.0
u1_status = "🔴 혼잡" if u1_avail == 0 else ("🟡 보통" if u1_avail <= 2 else "🟢 여유")
u1_color = "#ef4444" if u1_status == "🔴 혼잡" else ("#eab308" if u1_status == "🟡 보통" else "#22c55e")

# 3층 (8칸 기준 연산)
u3_occ = st.session_state.chambers_3F.count("사용중")
u3_out = st.session_state.chambers_3F.count("사용불가")
u3_avail = TOTAL_CHAMBERS_35F - u3_occ - u3_out
is_3f_disabled = u3_avail > 0
if is_3f_disabled:
    st.session_state.queue_3F = 0
    display_queue_3F = 0
    u3_wait = 0.0
else:
    display_queue_3F = st.session_state.queue_3F
    u3_wait = round((display_queue_3F * AVG_USAGE_TIME_MIN) / max(1, (TOTAL_CHAMBERS_35F - u3_out)), 1) if display_queue_3F > 0 else 0.0
u3_status = "🔴 혼잡" if u3_avail == 0 else ("🟡 보통" if u3_avail <= 2 else "🟢 여유")
u3_color = "#ef4444" if u3_status == "🔴 혼잡" else ("#eab308" if u3_status == "🟡 보통" else "#22c55e")

# 5층 (8칸 기준 연산)
u5_occ = st.session_state.chambers_5F.count("사용중")
u5_out = st.session_state.chambers_5F.count("사용불가")
u5_avail = TOTAL_CHAMBERS_35F - u5_occ - u5_out
is_5f_disabled = u5_avail > 0
if is_5f_disabled:
    st.session_state.queue_5F = 0
    display_queue_5F = 0
    u5_wait = 0.0
else:
    display_queue_5F = st.session_state.queue_5F
    u5_wait = round((display_queue_5F * AVG_USAGE_TIME_MIN) / max(1, (TOTAL_CHAMBERS_35F - u5_out)), 1) if display_queue_5F > 0 else 0.0
u5_status = "🔴 혼잡" if u5_avail == 0 else ("🟡 보통" if u5_avail <= 2 else "🟢 여유")
u5_color = "#ef4444" if u5_status == "🔴 혼잡" else ("#eab308" if u5_status == "🟡 보통" else "#22c55e")

# HUFS 테마 컬러 및 고대비 글자 색상 CSS 주입
# 사용자가 글자가 안 보인다고 지적한 피드백을 완벽히 해결하기 위해 모든 Streamlit 기본 구성 요소의 글씨 색상을 백색(#FFFFFF)으로 강제 적용하고
# 흰색 입력창(selectbox, input) 내부의 텍스트만 차콜 블랙(#0f172a)으로 강제 전환하여 완벽한 대비 형성
st.markdown("""
    <style>
    /* 전체 다크 모드 스타일 및 폰트 */
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Noto+Sans+KR:wght@300;500;700&display=swap');
    
    html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #0b0f19;
        color: #ffffff !important;
        font-family: 'Outfit', 'Noto Sans KR', sans-serif;
    }
    
    /* 사이드바 스타일링 및 글씨색 흰색 강제화 */
    [data-testid="stSidebar"] {
        background-color: #0f172a;
        border-right: 1px solid #1e293b;
    }
    [data-testid="stSidebar"] label, 
    [data-testid="stSidebar"] p, 
    [data-testid="stSidebar"] span, 
    [data-testid="stSidebar"] h1, 
    [data-testid="stSidebar"] h2, 
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] h4 {
        color: #ffffff !important;
        font-weight: bold;
    }
    
    /* 메인 화면 기본 텍스트 백색 강제화 */
    h1, h2, h3, h4, h5, h6, label, p, li, span {
        color: #ffffff !important;
    }
    
    /* 흰색 배경을 가지는 입력 폼(Selectbox, Input) 텍스트를 차콜 블랙(#0f172a)으로 강제 설정하여 가독성 가시성 완전 해결 */
    div[data-baseweb="select"] * {
        color: #0f172a !important; 
        font-weight: 700 !important;
    }
    input {
        color: #0f172a !important;
        font-weight: 700 !important;
    }
    
    /* 셀렉트박스 드롭다운 메뉴 및 팝업 내부의 모든 텍스트가 흰색 배경에서 안 보이는 현상 해결 (대비색 차콜 지정) */
    div[data-baseweb="popover"] *, 
    ul[role="listbox"] *, 
    li[role="option"] *, 
    [data-baseweb="menu"] * {
        color: #0f172a !important;
        font-weight: bold !important;
    }
    
    /* 모든 버튼(대시보드 조회 버튼 및 불편 신고 버튼 포함) 가독성을 위해 흰색 글자 고대비 스타일링 */
    /* 메인 앱 영역의 버튼만 스타일링하여 상단 헤더/설정 메뉴 등의 시스템 버튼이 오염되는 것을 차단 */
    [data-testid="stAppViewContainer"] button {
        background-color: #0f172a !important;
        color: #ffffff !important;
        border: 2px solid #38bdf8 !important;
        border-radius: 8px !important;
        font-weight: bold !important;
        transition: all 0.3s ease !important;
    }
    [data-testid="stAppViewContainer"] button:hover {
        background-color: #38bdf8 !important;
        color: #0f172a !important;
        box-shadow: 0 0 10px rgba(56, 189, 248, 0.5) !important;
    }
    
    /* 슬라이더 라벨 텍스트 가시화 */
    [data-testid="stWidgetLabel"] p {
        color: #ffffff !important;
        font-weight: bold;
    }
    
    /* 카드 내 텍스트 가독성 강제 주입 */
    .glass-card, .chamber-card {
        color: #ffffff !important;
    }
    .glass-card p, .glass-card div, .glass-card span, .glass-card h1, .glass-card h2, .glass-card h3, .glass-card h4 {
        color: #ffffff !important;
    }
    
    /* 카드 공통 스타일 (Glassmorphism) */
    .glass-card {
        background: rgba(15, 23, 42, 0.85);
        border: 2px solid rgba(255, 255, 255, 0.2);
        border-radius: 16px;
        padding: 20px;
        backdrop-filter: blur(12px);
        margin-bottom: 20px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.5);
    }
    
    /* 활성화된 층 카드 강조 스타일 (파란색 테두리 + 글로우 효과) */
    .active-floor-card {
        border: 3px solid #38bdf8 !important;
        box-shadow: 0 0 20px rgba(56, 189, 248, 0.6) !important;
        background: rgba(15, 23, 42, 0.95);
    }
    
    /* 고대비 커스텀 안내/성공 메세지 박스 (st.info, st.success 충돌 방지용) */
    .custom-info-box {
        background: rgba(56, 189, 248, 0.15);
        border: 2px solid #38bdf8;
        border-radius: 10px;
        padding: 15px;
        color: #ffffff !important;
        font-weight: bold;
        margin-bottom: 20px;
        line-height: 1.6;
    }
    .custom-success-box {
        background: rgba(34, 197, 94, 0.15);
        border: 2px solid #22c55e;
        border-radius: 10px;
        padding: 15px;
        color: #ffffff !important;
        font-weight: bold;
        margin-bottom: 20px;
        line-height: 1.6;
    }
    </style>
""", unsafe_allow_html=True)

# ----------------- 사이드바 설정 및 테스트 구성 -----------------
st.sidebar.markdown("""
    <div style='text-align: center; padding: 10px 0;'>
        <h2 style='color:#38bdf8; margin:0; font-size: 18px;'>⚙️ 데이터 및 시뮬레이션</h2>
    </div>
    <hr style='margin: 10px 0; border-color: rgba(255,255,255,0.1);' />
""", unsafe_allow_html=True)

# 층별 대기 현황 제어 조절
st.sidebar.write("### 🎛️ 층별 실시간 대기열 조절")

selected_control_floor = st.sidebar.selectbox(
    "시뮬레이션할 층 선택", 
    ["1층", "3층", "5층"], 
    index=["1층", "3층", "5층"].index(st.session_state.current_floor)
)

if selected_control_floor != st.session_state.current_floor:
    st.session_state.current_floor = selected_control_floor
    st.rerun()

if selected_control_floor == "1층":
    if is_1f_disabled:
        st.sidebar.slider(
            "1층 대기 인원 (명)", 
            0, 15, 
            value=0, 
            disabled=True, 
            help="사용 가능한 칸이 있어 대기열이 0명으로 고정되었습니다."
        )
    else:
        st.session_state.queue_1F = st.sidebar.slider(
            "1층 대기 인원 (명)", 
            0, 15, 
            value=st.session_state.queue_1F
        )
    for i in range(TOTAL_CHAMBERS_1F):
        st.session_state.chambers_1F[i] = st.sidebar.selectbox(
            f"1층 {i+1}번 칸 상태", 
            ["사용가능", "사용중", "사용불가"], 
            index=["사용가능", "사용중", "사용불가"].index(st.session_state.chambers_1F[i]),
            key=f"sidebar_1f_{i}"
        )
elif selected_control_floor == "3층":
    if is_3f_disabled:
        st.sidebar.slider(
            "3층 대기 인원 (명)", 
            0, 15, 
            value=0, 
            disabled=True, 
            help="사용 가능한 칸이 있어 대기열이 0명으로 고정되었습니다."
        )
    else:
        st.session_state.queue_3F = st.sidebar.slider(
            "3층 대기 인원 (명)", 
            0, 15, 
            value=st.session_state.queue_3F
        )
    for i in range(TOTAL_CHAMBERS_35F):
        st.session_state.chambers_3F[i] = st.sidebar.selectbox(
            f"3층 {i+1}번 칸 상태", 
            ["사용가능", "사용중", "사용불가"], 
            index=["사용가능", "사용중", "사용불가"].index(st.session_state.chambers_3F[i]),
            key=f"sidebar_3f_{i}"
        )
else:
    if is_5f_disabled:
        st.sidebar.slider(
            "5층 대기 인원 (명)", 
            0, 15, 
            value=0, 
            disabled=True, 
            help="사용 가능한 칸이 있어 대기열이 0명으로 고정되었습니다."
        )
    else:
        st.session_state.queue_5F = st.sidebar.slider(
            "5층 대기 인원 (명)", 
            0, 15, 
            value=st.session_state.queue_5F
        )
    for i in range(TOTAL_CHAMBERS_35F):
        st.session_state.chambers_5F[i] = st.sidebar.selectbox(
            f"5층 {i+1}번 칸 상태", 
            ["사용가능", "사용중", "사용불가"], 
            index=["사용가능", "사용중", "사용불가"].index(st.session_state.chambers_5F[i]),
            key=f"sidebar_5f_{i}"
        )


# ----------------- 메인 화면 구성 -----------------

# 헤더 타이틀 영역 (HUFS 로고 스타일링)
st.markdown("""
    <div style='display: flex; align-items: center; justify-content: space-between; margin-bottom: 25px; border-bottom: 2px solid rgba(255,255,255,0.05); padding-bottom: 15px;'>
        <div>
            <span style='background-color: #002F6C; color: white; padding: 4px 10px; border-radius: 4px; font-weight: 800; font-size: 13px; letter-spacing: 1px; vertical-align: middle;'>HUFS SMART CAMPUS</span>
            <h1 style='margin: 8px 0 0 0; font-size: 26px; font-weight: 800; color: #ffffff;'>🚽 인문과학관 화장실 실시간 현황 대시보드</h1>
            <p style='margin: 5px 0 0 0; color: #cbd5e1; font-size: 14px;'>모바일 개폐 센서 실시간 가시화 및 층별 동선 가이드</p>
        </div>
        <div style='text-align: right;'>
            <div style='font-size: 12px; color: #cbd5e1;'>실시간 시스템 상태</div>
            <div style='font-size: 14px; font-weight: 600; color: #38bdf8; margin-top: 3px;'>
                <span class='pulse-dot'></span>NFC/GPS 동기화 완료
            </div>
        </div>
    </div>
""", unsafe_allow_html=True)

# ----------------- 1. 지도 및 위치 정보 영역 (나의 위치 예시 GPS 나의 지도) -----------------
# 1층, 3층, 5층 모두 공유하는 나의 실시간 위치 영역
st.markdown("### 🗺️ GPS 스마트 캠퍼스 지도 (내 실시간 위치)")

# 현재 거리 연산 (사회과학관 고정값)
current_distance = get_distance(SOC_LAT, SOC_LON, CAMPUS_LAT, CAMPUS_LON)

# 지도 데이터프레임 빌드 (사회과학관 기준 단일 GPS 마커 표시 및 동그라미 크기 줄임)
map_data = pd.DataFrame([
    {"lat": SOC_LAT, "lon": SOC_LON, "name": "나의 현재 위치 (사회과학관)"}
])

col_map_1, col_map_2 = st.columns([2, 1])
with col_map_1:
    # size=8로 동그라미 크기를 확 줄여서 깔끔하게 렌더링
    st.map(map_data, latitude="lat", longitude="lon", size=8, zoom=16)

with col_map_2:
    st.markdown(f"""
        <div class='glass-card' style='height: 100%; display: flex; flex-direction: column; justify-content: center; margin-bottom: 0; background: rgba(15, 23, 42, 0.85);'>
            <h4 style='color: #38bdf8; margin-top: 0; font-weight: 800;'>📡 실시간 위치 인식 (GPS)</h4>
            <p style='font-size: 14px; line-height: 1.6; color: #ffffff;'>
                • <b>나의 현재 위치:</b> <br/><span style='color: #38bdf8; font-weight: bold;'>한국외대 사회과학관</span><br/>
                • <b>목적지 (인문과학관):</b> 서울캠퍼스 건물 번호 1번<br/>
                • <b>인문관 화장실과의 거리:</b> <span style='color: #ff4b4b; font-weight: bold; font-size:16px;'>{current_distance:.1f}m</span>
            </p>
            <div style='background: rgba(56, 189, 248, 0.15); border: 2px solid #38bdf8; border-radius: 8px; padding: 10px; text-align: center; font-size: 13px; font-weight: bold; color: #ffffff; margin-top: 5px;'>
                📍 현재 위치 조회 중
            </div>
        </div>
    """, unsafe_allow_html=True)
    
    # 실제 브라우저 GPS 활성화 버튼 (이 클릭 블록만 유지)
    gps_html = f"""
    <div style="margin-top: 10px;">
        <button onclick="fetchBrowserGPS()" style="background: linear-gradient(135deg, #002F6C, #0F4C81); color: white; border: 1px solid #38bdf8; padding: 10px; border-radius: 8px; font-weight: bold; cursor: pointer; font-size: 13px; width: 100%;">
            📡 실제 기기 GPS 측정 활성화 (브라우저 연동)
        </button>
        <p id="gps-status" style="margin: 5px 0 0 0; font-size: 11px; color: #ffffff; text-align: center; font-weight: bold;"></p>
    </div>
    <script>
    function fetchBrowserGPS() {{
        var status = document.getElementById("gps-status");
        if (navigator.geolocation) {{
            status.innerHTML = "위성 신호 탐색 중...";
            navigator.geolocation.getCurrentPosition(
                function(position) {{
                    var lat = position.coords.latitude;
                    var lon = position.coords.longitude;
                    
                    // 인문관 좌표와의 실측 거리 연산
                    var h_lat = {CAMPUS_LAT};
                    var h_lon = {CAMPUS_LON};
                    var R = 6371e3;
                    var phi1 = lat * Math.PI/180;
                    var phi2 = h_lat * Math.PI/180;
                    var deltaPhi = (h_lat-lat) * Math.PI/180;
                    var deltaLambda = (h_lon-lon) * Math.PI/180;
                    var a = Math.sin(deltaPhi/2) * Math.sin(deltaPhi/2) +
                            Math.cos(phi1) * Math.cos(phi2) *
                            Math.sin(deltaLambda/2) * Math.sin(deltaLambda/2);
                    var c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
                    var dist = R * c;
                    
                    status.innerHTML = "🎯 연동 완료! 거리: " + dist.toFixed(1) + "m";
                    
                    // 부모 창으로 데이터 전송
                    localStorage.setItem("user_gps_lat", lat);
                    localStorage.setItem("user_gps_lon", lon);
                    localStorage.setItem("user_gps_dist", dist);
                }},
                function(error) {{
                    status.innerHTML = "❌ GPS 수신 불가: " + error.message;
                }}
            );
        }} else {{
            status.innerHTML = "❌ GPS 미지원 기기";
        }}
    }}
    </script>
    """
    st.components.v1.html(gps_html, height=75)

st.write("")

# ----------------- 2. 층별 선택 및 실시간 summary 카드 (3개 뜨게 하고 클릭 연동) -----------------
st.markdown("### 🏢 인문과학관 여자화장실 층별 혼잡도 및 조회")
st.write("조회하고 싶으신 층의 카드를 클릭(선택)해 주세요. 아래에 해당 층의 **세부 실시간 칸별 상태 및 시간 흐름별 대기 예측 그래프**가 나타납니다.")

# (층별 상태 수치 연산은 파일 상단에서 사전 수행됨)

# 층별 3개 카드 나란히 렌더링
col_floor1, col_floor3, col_floor5 = st.columns(3)

# 1층 요약 카드
with col_floor1:
    is_active = st.session_state.current_floor == "1층"
    active_class = "active-floor-card" if is_active else ""
    st.markdown(f"""
        <div class='glass-card {active_class}' style='border-left: 6px solid {u1_color}; margin-bottom: 10px;'>
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;'>
                <span style='font-size: 16px; font-weight: 800; color: #ffffff; white-space: nowrap;'>🏢 1층 여자화장실</span>
                <span style='background-color: {u1_color}; color: #ffffff; padding: 2px 10px; border-radius: 12px; font-weight: 800; font-size: 11px; white-space: nowrap;'>{u1_status}</span>
            </div>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 사용 가능 잔여칸: <b>{u1_avail} / {TOTAL_CHAMBERS_1F} 칸</b></p>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 실시간 복도 대기: <b>{display_queue_1F} 명</b></p>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 평균 예상 대기시간: <b style='color:#ff4b4b;'>약 {u1_wait}분</b></p>
        </div>
    """, unsafe_allow_html=True)
    if st.button("👇 1층 실시간 칸별 현황 조회", key="btn_1f", use_container_width=True, type="primary" if is_active else "secondary"):
        st.session_state.current_floor = "1층"
        st.rerun()

# 3층 요약 카드
with col_floor3:
    is_active = st.session_state.current_floor == "3층"
    active_class = "active-floor-card" if is_active else ""
    st.markdown(f"""
        <div class='glass-card {active_class}' style='border-left: 6px solid {u3_color}; margin-bottom: 10px;'>
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;'>
                <span style='font-size: 16px; font-weight: 800; color: #ffffff; white-space: nowrap;'>🏢 3층 여자화장실</span>
                <span style='background-color: {u3_color}; color: #ffffff; padding: 2px 10px; border-radius: 12px; font-weight: 800; font-size: 11px; white-space: nowrap;'>{u3_status}</span>
            </div>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 사용 가능 잔여칸: <b>{u3_avail} / {TOTAL_CHAMBERS_35F} 칸</b></p>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 실시간 복도 대기: <b>{display_queue_3F} 명</b></p>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 평균 예상 대기시간: <b style='color:#ff4b4b;'>약 {u3_wait}분</b></p>
        </div>
    """, unsafe_allow_html=True)
    if st.button("👇 3층 실시간 칸별 현황 조회", key="btn_3f", use_container_width=True, type="primary" if is_active else "secondary"):
        st.session_state.current_floor = "3층"
        st.rerun()

# 5층 요약 카드
with col_floor5:
    is_active = st.session_state.current_floor == "5층"
    active_class = "active-floor-card" if is_active else ""
    st.markdown(f"""
        <div class='glass-card {active_class}' style='border-left: 6px solid {u5_color}; margin-bottom: 10px;'>
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;'>
                <span style='font-size: 16px; font-weight: 800; color: #ffffff; white-space: nowrap;'>🏢 5층 여자화장실</span>
                <span style='background-color: {u5_color}; color: #ffffff; padding: 2px 10px; border-radius: 12px; font-weight: 800; font-size: 11px; white-space: nowrap;'>{u5_status}</span>
            </div>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 사용 가능 잔여칸: <b>{u5_avail} / {TOTAL_CHAMBERS_35F} 칸</b></p>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 실시간 복도 대기: <b>{display_queue_5F} 명</b></p>
            <p style='font-size: 13px; color: #ffffff; margin: 5px 0;'>• 평균 예상 대기시간: <b style='color:#ff4b4b;'>약 {u5_wait}분</b></p>
        </div>
    """, unsafe_allow_html=True)
    if st.button("👇 5층 실시간 칸별 현황 조회", key="btn_5f", use_container_width=True, type="primary" if is_active else "secondary"):
        st.session_state.current_floor = "5층"
        st.rerun()

# ----------------- 3. 선택된 층 상세 조회 영역 (그래프와 칸 현황 렌더링) -----------------
active_floor = st.session_state.current_floor
if active_floor == "1층":
    chamber_states = st.session_state.chambers_1F
    hallway_queue = display_queue_1F
    floor_status = u1_status
    floor_color = u1_color
    floor_avail = u1_avail
    floor_wait = u1_wait
    floor_out = u1_out
    total_active_chambers = TOTAL_CHAMBERS_1F
elif active_floor == "3층":
    chamber_states = st.session_state.chambers_3F
    hallway_queue = display_queue_3F
    floor_status = u3_status
    floor_color = u3_color
    floor_avail = u3_avail
    floor_wait = u3_wait
    floor_out = u3_out
    total_active_chambers = TOTAL_CHAMBERS_35F
else:
    chamber_states = st.session_state.chambers_5F
    hallway_queue = display_queue_5F
    floor_status = u5_status
    floor_color = u5_color
    floor_avail = u5_avail
    floor_wait = u5_wait
    floor_out = u5_out
    total_active_chambers = TOTAL_CHAMBERS_35F

st.write("---")
st.markdown(f"### 🧻 {active_floor} 여자화장실 실시간 세부 현황")

col_detail_1, col_detail_2 = st.columns([1, 1])

with col_detail_1:
    # 시간대별 정체 예측 그래프 (1교시부터 9교시까지 시간 흐름 순 정렬 완료)
    st.markdown(f"<div style='font-size:14px; font-weight:800; color:#38bdf8; margin-bottom:8px;'>📈 {active_floor} 시간 흐름별 정체 예측 (1교시~9교시)</div>", unsafe_allow_html=True)
    
    # 1교시부터 9교시 및 쉬는 시간 대기열 추이 데이터셋
    chart_data = pd.DataFrame({
        "시간대": [
            "09:00 (1교시)", "10:15 (쉬는시간)", 
            "10:30 (2교시)", "11:45 (쉬는시간)", 
            "12:00 (3교시)", "13:15 (쉬는시간)", 
            "13:30 (4교시)", "14:45 (쉬는시간)", 
            "15:00 (5교시)", "16:15 (쉬는시간)", 
            "16:30 (6교시)", "17:45 (쉬는시간)",
            "18:00 (7교시)", "19:15 (쉬는시간)",
            "19:30 (8교시)", "20:45 (쉬는시간)",
            "21:00 (9교시)"
        ],
        "대기시간": [0.5, 4.5, 0.8, 5.5, 1.0, 4.0, 0.6, 5.0, 0.3, 3.5, 0.2, 3.0, 0.2, 2.5, 0.1, 2.0, 0.1]
    })
    
    # 가독성이 높은 막대 차트 (가로축 텍스트 각도를 -60도로 눕혀 모든 텍스트가 겹치지 않게 조절)
    timeline_chart = alt.Chart(chart_data).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("시간대:N", sort=None, title=None, axis=alt.Axis(labelAngle=-60, labelColor="#ffffff", titleColor="#ffffff", labelFontSize=10)),
        y=alt.Y("대기시간:Q", title="평균 대기 시간 (분)", axis=alt.Axis(labelColor="#ffffff", titleColor="#ffffff", labelFontSize=10)),
        color=alt.value("#38bdf8")
    ).properties(
        height=350,
        background="transparent"
    ).configure_view(
        strokeOpacity=0
    )
    
    st.altair_chart(timeline_chart, use_container_width=True)

with col_detail_2:
    # ----------------- 도면 기준 평면도 레이아웃 그리기 -----------------
    
    # SVG 미니 아이콘
    svg_occ_mini = """<svg viewBox="0 0 100 100" width="16" height="16" style="fill:white; vertical-align:middle; margin-right:3px;"><circle cx="50" cy="20" r="10"/><line x1="50" y1="30" x2="50" y2="60" stroke="white" stroke-width="8"/><line x1="50" y1="60" x2="35" y2="85" stroke="white" stroke-width="8"/><line x1="50" y1="60" x2="65" y2="85" stroke="white" stroke-width="8"/></svg>"""
    svg_avail_mini = """<svg viewBox="0 0 100 100" width="16" height="16" style="fill:white; vertical-align:middle; margin-right:3px;"><rect x="30" y="20" width="40" height="60" rx="5"/></svg>"""
    svg_tool_mini = """<svg viewBox="0 0 100 100" width="16" height="16" style="fill:white; vertical-align:middle; margin-right:3px;"><path d="M20 80 L80 20 M80 20 L60 20 M80 20 L80 40" stroke="white" stroke-width="8" stroke-linecap="round"/></svg>"""

    # 개별 칸 렌더러 함수
    def get_cell_html(num, is_disabled=False):
        state = chamber_states[num-1]
        label = f"장애인 {num} 화장실" if is_disabled else f"화장실 {num}"
        if state == "사용중":
            bg = "linear-gradient(180deg, #d32f2f 0%, #ef5350 100%)"
            border = "2px solid #ef4444"
            status_text = "❌ 사용중"
            icon = svg_occ_mini
        elif state == "사용가능":
            bg = "linear-gradient(180deg, #1b5e20 0%, #4caf50 100%)"
            border = "2px solid #22c55e"
            status_text = "🟢 가능"
            icon = svg_avail_mini
        else: # 사용불가
            bg = "linear-gradient(180deg, #475569 0%, #64748b 100%)"
            border = "2px dashed #94a3b8"
            status_text = "⚠️ 점검"
            icon = svg_tool_mini
            
        return f"<div style='background: {bg}; border: {border}; border-radius: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; box-shadow: 0 4px 8px rgba(0,0,0,0.3); color: #ffffff !important; font-weight: bold; text-shadow: 0 1px 2px rgba(0,0,0,0.8);'><div style='font-size: 13px; color:#ffffff !important;'>{label}</div><div style='font-size: 11px; margin-top: 3px; color:#ffffff !important;'>{icon} {status_text}</div></div>"

    # 왼쪽 라인: 1번, 2번, 3번, 4번 칸 렌더링
    left_cells_html = ""
    for i in range(1, 5):
        left_cells_html += f"<div style='height: 18%;'>{get_cell_html(i)}</div>"
    
    # 왼쪽 하단 세면대
    sinks_html = """
    <div style='height: 20%; border: 2px dashed #38bdf8; background: rgba(56, 189, 248, 0.08); border-radius: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #38bdf8 !important; font-weight: bold;'>
        <div style='display: flex; flex-direction: column; gap: 6px; margin-bottom: 5px; align-items: center;'>
            <div style='width: 16px; height: 16px; border: 2px solid #38bdf8; border-radius: 50%;'></div>
            <div style='width: 16px; height: 16px; border: 2px solid #38bdf8; border-radius: 50%;'></div>
        </div>
        <div style='font-size: 12px; color:#38bdf8 !important;'>세면대</div>
    </div>
    """
    left_column_content = f"<div style='width: 42%; display: flex; flex-direction: column; justify-content: space-between; height: 100%;'>{left_cells_html}{sinks_html}</div>"

    # 중간 통로
    aisle_content = """
    <div style='width: 14%; display: flex; flex-direction: column; align-items: center; justify-content: center; border-left: 1px dashed rgba(255,255,255,0.1); border-right: 1px dashed rgba(255,255,255,0.1); height: 100%; color: rgba(255,255,255,0.3); font-weight: bold; font-size: 12px; letter-spacing: 2px;'>
        복<br/>도
    </div>
    """

    # 오른쪽 라인: 1층(창고 + 5 + 6 + 장애인7) / 3,5층(5 + 6 + 7 + 장애인8)
    right_column_content = ""
    if active_floor == "1층":
        storage_html = "<div style='height: 18%; background: #1e293b; border: 2px dashed rgba(255,255,255,0.2); border-radius: 8px; display: flex; align-items: center; justify-content: center; color: #94a3b8; font-size: 12px; font-weight: bold;'>창고</div>"
        cell_5 = f"<div style='height: 18%;'>{get_cell_html(5)}</div>"
        cell_6 = f"<div style='height: 18%;'>{get_cell_html(6)}</div>"
        cell_7 = f"<div style='height: 38%;'>{get_cell_html(7, is_disabled=True)}</div>"
        right_column_content = f"<div style='width: 42%; display: flex; flex-direction: column; justify-content: space-between; height: 100%;'>{storage_html}{cell_5}{cell_6}{cell_7}</div>"
    else:
        cell_5 = f"<div style='height: 18%;'>{get_cell_html(5)}</div>"
        cell_6 = f"<div style='height: 18%;'>{get_cell_html(6)}</div>"
        cell_7 = f"<div style='height: 18%;'>{get_cell_html(7)}</div>"
        cell_8 = f"<div style='height: 38%;'>{get_cell_html(8, is_disabled=True)}</div>"
        right_column_content = f"<div style='width: 42%; display: flex; flex-direction: column; justify-content: space-between; height: 100%;'>{cell_5}{cell_6}{cell_7}{cell_8}</div>"

    # 프레임 조합
    layout_html = f"""
    <div style='border: 3px solid rgba(255,255,255,0.2); background: #0f172a; border-radius: 16px; padding: 20px; display: flex; flex-direction: column; gap: 10px; width: 100%; max-width: 480px; margin: 0 auto; box-shadow: 0 8px 32px rgba(0,0,0,0.5);'>
        <div style='text-align: center; color: #ffffff !important; font-weight: 800; font-size: 15px; border-bottom: 2px solid rgba(255,255,255,0.1); padding-bottom: 10px; margin-bottom: 5px;'>
            🚶‍♀️ 인문과학관 {active_floor} 여자화장실 실측 평면도
        </div>
        <div style='display: flex; justify-content: space-between; height: 400px;'>
            {left_column_content}
            {aisle_content}
            {right_column_content}
        </div>
        <div style='text-align: center; margin-top: 10px; border-top: 2px solid rgba(255,255,255,0.1); padding-top: 10px;'>
            <span style='background: #002F6C; color: #ffffff !important; padding: 4px 15px; border-radius: 20px; font-size: 11px; font-weight: bold;'>⬇️ 입구 (Entrance)</span>
        </div>
    </div>
    """
    
    st.markdown(layout_html.replace("\n", ""), unsafe_allow_html=True)

st.write("---")

# ----------------- 4. 고장 및 불편 신고 창 (실제 사용할 수 있는 창처럼 연동 구현) -----------------
st.markdown("### 🚨 실시간 시설 관리 및 고장/민원 신고")
st.write("화장실 칸의 고장(변기막힘, 용품부족 등)을 발견하면 아래 폼을 통해 실시간으로 접수해 주세요. 접수 즉시 해당 칸이 '점검중'으로 임시 자동 잠금 처리됩니다.")

# 신고 폼 컴포넌트
with st.form("report_form", clear_on_submit=True):
    col_form1, col_form2, col_form3 = st.columns(3)
    with col_form1:
        report_floor = st.selectbox("신고 대상 층", ["1층", "3층", "5층"], index=["1층", "3층", "5층"].index(active_floor))
    with col_form2:
        # 선택된 신고 대상 층의 실제 칸 수에 맞춰 동적으로 번호 매칭
        active_chambers_count = TOTAL_CHAMBERS_1F if report_floor == "1층" else TOTAL_CHAMBERS_35F
        report_chamber = st.selectbox("신고 대상 칸 번호", [f"{i+1}번 칸" for i in range(active_chambers_count)])
    with col_form3:
        report_issue = st.selectbox("민원 내용", ["변기 막힘 / 물이 내려가지 않음", "화장지 부족 / 빈 통", "문고리 / 문 잠금 장치 고장", "위생 불량 및 청소 요청", "기타"])
        
    report_details = st.text_input("상세 고장 정보 (선택 사항)", placeholder="예: 3번 칸 변기가 막혀 물이 넘칠 것 같습니다.")
    submit_btn = st.form_submit_button("🚨 불편 신고 접수하기")
    
    if submit_btn:
        chamber_idx = int(report_chamber.split("번")[0]) - 1
        
        # 민원 기록 세션 상태에 저장
        report_entry = {
            "time": time.strftime('%H:%M:%S'),
            "floor": report_floor,
            "chamber": report_chamber,
            "issue": report_issue,
            "details": report_details
        }
        st.session_state.reports.append(report_entry)
        
        # 실제로 대시보드 상태에 동적 피드백 연계
        if report_floor == "1층":
            st.session_state.chambers_1F[chamber_idx] = "사용불가"
        elif report_floor == "3층":
            st.session_state.chambers_3F[chamber_idx] = "사용불가"
        else:
            st.session_state.chambers_5F[chamber_idx] = "사용불가"
            
        # 커스텀 고대비 메세지 박스로 렌더링
        st.markdown(f"""
            <div class='custom-success-box'>
                ✅ <b>신고 접수 완료 ({time.strftime('%H:%M:%S')})</b><br/>
                {report_floor} {report_chamber}이(가) '사용 불가(점검중)' 상태로 즉시 임시 차단 조치되었습니다. 
                시설물 관리팀(시설팀)에 실시간 접수 통보되었습니다.
            </div>
        """, unsafe_allow_html=True)
        time.sleep(1)
        st.rerun()

# 등록된 신고 리스트 관리자 확인 보드 (프리미엄 디테일)
if len(st.session_state.reports) > 0:
    with st.expander("🛠&nbsp; 현재 접수된 시설물 고장/민원 내역 보기 (실시간 현황)"):
        for i, r in enumerate(reversed(st.session_state.reports)):
            st.write(f"[{r['time']}] **{r['floor']} {r['chamber']}** - **{r['issue']}** ({r['details']})")
            st.write("---")

# 🔬 공간 및 대기 분석 설계 (요청하신 대로 상수 튜닝 설명 가이드 글귀 삭제)
st.write("")
st.markdown("### 🔬 공간 및 대기 분석 설계")
st.markdown(f"""
    <div class='custom-info-box'>
        💡 <b>실측 공식 세팅</b>: 평균 예상 대기시간은 2.0분을 기준 변수로 하여 
        <code>(대기열 인원 * {AVG_USAGE_TIME_MIN}분) / 가용 작동 칸수</code> 로 자동 계산됩니다.
    </div>
""", unsafe_allow_html=True)

# ----------------- 하단 푸터 -----------------
st.markdown("""
    <div style='text-align: center; margin-top: 40px; padding: 20px; border-top: 1px solid rgba(255,255,255,0.05); color: #64748b; font-size: 11px;'>
        © 2026 HUFS Smart Campus Project - 인문과학관 화장실 대기 불확실성 해소 프로토타입. Designed by Antigravity.
    </div>
""", unsafe_allow_html=True)
