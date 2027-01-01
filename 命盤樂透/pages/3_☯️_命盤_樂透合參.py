import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

import streamlit as st
import sqlite3
import re

# ==========================================
# 4. 旗艦版：台灣本土夢境逼牌解碼引擎
# ==========================================
def parse_dream_to_numbers(user_input):
    if not user_input:
        return []
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from dream_dict import analyze_dream_text
    return analyze_dream_text(user_input, max_num=49, include_resonance=False)["numbers"]

# ==========================================
# 旗艦版：夢境靈數共振擴張引擎 (字典 + 密碼 + 固定延伸)
# ==========================================
def expand_dream_resonance(user_input, base_numbers, max_num=49):
    """
    由 dream_dict.analyze_dream_text 統一處理：民間夢字典、顏色/情緒/動作/方位/時間密碼、
    明示數字、鏡像牌、合數、鄰號與同尾數延伸；全程固定規則，不使用亂數。
    """
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from dream_dict import analyze_dream_text
    return analyze_dream_text(user_input, max_num=max_num, include_resonance=True)["numbers"]




import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from lunar_python import Solar
import plotly.express as px
import swisseph as swe

import os

# 啟動時自動建立 .streamlit/config.toml 來強制鎖定亮色模式
_config_dir = ".streamlit"
if not os.path.exists(_config_dir):
    try:
        os.makedirs(_config_dir)
    except Exception:
        pass
_config_file = os.path.join(_config_dir, "config.toml")
if not os.path.exists(_config_file):
    try:
        with open(_config_file, "w", encoding="utf-8") as _f:
            _f.write('[theme]\nbase="light"\n')
    except Exception:
        pass

st.set_page_config(page_title="命盤 × 樂透合參", page_icon="☯️", layout="wide", initial_sidebar_state="expanded")

if st.button("⬅ 返回整合首頁"):
    st.switch_page("app.py")

st.markdown("""
    <style>
    /* 美化側邊欄導航 */
    [data-testid="stSidebar"] {
        background-color: #FAFAFA !important;
        border-right: 2px solid #E1BEE7 !important;
    }
    [data-testid="stSidebarNav"] {
        background-image: linear-gradient(180deg, #F3E5F5, #FAFAFA) !important;
        padding-top: 15px !important;
        padding-bottom: 15px !important;
        border-bottom: 2px solid #E1BEE7 !important;
        margin-bottom: 20px !important;
    }
    [data-testid="stSidebarNav"] span {
        font-size: 16px !important;
        font-weight: bold !important;
        color: #4A148C !important;
    }
    .ball { display:inline-flex; align-items:center; justify-content:center; width:45px; height:45px; border-radius:50%; margin:4px; font-weight:900; font-size:18px; color:#FFF; box-shadow:inset -2px -2px 6px rgba(0,0,0,0.4), 2px 2px 5px rgba(0,0,0,0.3); }
    .ball-gold { background: radial-gradient(circle at 30% 30%, #FFD700, #B8860B); }
    .ball-red { background: radial-gradient(circle at 30% 30%, #FF5252, #B71C1C); }
    .ball-blue { background: radial-gradient(circle at 30% 30%, #42A5F5, #0D47A1); }
    .ball-purple { background: radial-gradient(circle at 30% 30%, #9C27B0, #4A148C); }
    .strategy-card { background:#F8FAFC; border-left:6px solid #1A237E; padding:15px 20px; margin-bottom:20px; border-radius:4px; box-shadow: 2px 2px 10px rgba(0,0,0,0.05); }
    .strategy-title { color:#1A237E; font-size:18px; font-weight:bold; margin-bottom:10px; display:flex; justify-content:space-between; }
    .zone2-txt { font-size: 14px; font-weight: bold; color: #4A148C; margin-left: 10px; }
    
    /* 隱藏 Streamlit 重新載入時的反灰 (stale) 視覺效果 */
    [data-stale="true"] {
        opacity: 1 !important;
        filter: none !important;
        transition: none !important;
    }
    </style>
""", unsafe_allow_html=True)

st.title("🌌 天機天元：雙區彩券深度合參決策引擎")
st.markdown("本系統將 **大樂透 (Lotto 6/49)** 與 **威力彩 (Super Lotto)** 的歷史統計與您的八字、生命靈數進行動態打分。")
st.caption("⚠️ 本頁為娛樂選號工具：所有分數皆為自創模型，不提高中獎機率，請勿投入超出娛樂預算的金額。")

# ==========================================
# 1. 數據庫與統計資料分流載入
# ==========================================
@st.cache_data(ttl=3600)
def load_game_lottery_stats(game_choice):
    """
    從 SQLite 資料庫讀取真實歷史數據，精算頻率與遺漏值。
    具備快取機制 (1小時更新一次) 與極端防呆。
    """
    # 確保連線到根目錄的 lottery_data.db
    db_path = os.path.join(root_dir, 'lottery_data.db')
    
    # 【防呆機制】如果找不到資料庫，改用確定性空資料降級，避免產生不可回溯的亂數。
    if not os.path.exists(db_path):
        return _fallback_mock_data(game_choice)

    try:
        conn = sqlite3.connect(db_path)
        
        # 判斷遊戲與設定參數 (請依據您實際的 Table 名稱微調)
        if "大樂透" in game_choice:
            table_name = "lotto" 
            max_num = 49
            has_zone2 = False
        else:
            table_name = "super_lotto" 
            max_num = 38
            has_zone2 = True

        # 讀取最近 100 期作為高強度統計基礎 (依據「期別」由大到小排序)
        query = f"SELECT * FROM {table_name} ORDER BY 期別 DESC LIMIT 100"
        df = pd.read_sql_query(query, conn)
        conn.close()

        if df.empty:
            return _fallback_mock_data(game_choice)

        # 鎖定開獎號碼欄位
        num_cols = ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']
        
        # --- 運算 1. 歷史頻率 (熱度) ---
        all_nums = df[num_cols].values.flatten()
        freq_raw = pd.Series(all_nums).value_counts().to_dict()
        # 確保 1~max_num 每顆球都有紀錄，沒開出的補 0
        freq_data = {n: freq_raw.get(n, 0) for n in range(1, max_num + 1)}

        # --- 運算 2. 遺漏值 (冷度) ---
        overdue_data = {}
        for n in range(1, max_num + 1):
            # 找出包含該號碼的列索引 (index 0 是最新一期)
            matches = df[df[num_cols].isin([n]).any(axis=1)].index
            if len(matches) > 0:
                overdue_data[n] = int(matches.min())
            else:
                # 如果 100 期都沒開出，遺漏值設為 100 (極冷門)
                overdue_data[n] = 100 

        # --- 運算 3. 第二區特別號 (威力彩專屬) ---
        zone2_data = None
        if has_zone2:
            # 判斷第二區的欄位名稱 (兼容 '特別號' 或其他命名)
            z2_col = '特別號' if '特別號' in df.columns else 'Zone2'
            if z2_col in df.columns:
                z2_counts = df[z2_col].value_counts().to_dict()
                zone2_data = {n: z2_counts.get(n, 0) for n in range(1, 9)}
            else:
                zone2_data = {n: 10 for n in range(1, 9)} # 防呆預設值

        return freq_data, overdue_data, zone2_data, True

    except Exception as e:
        print(f"資料庫連線或運算異常: {e}")
        return _fallback_mock_data(game_choice)

def _fallback_mock_data(game_choice):
    """資料庫異常時的確定性降級方案：只回傳空統計，不製造假資料。"""
    max_n = 49 if "大樂透" in game_choice else 38
    f_data = {n: 0 for n in range(1, max_n + 1)}
    o_data = {n: 100 for n in range(1, max_n + 1)}
    z2_data = {n: 0 for n in range(1, 9)} if "威力彩" in game_choice else None
    return f_data, o_data, z2_data, False

# ==========================================
# 2. 側邊欄控制台：生辰與遊戲選單
# ==========================================
with st.sidebar:
    st.markdown("### 🎰 1. 選擇合參目標")
    game_choice = st.radio("選擇彩券遊戲", ["大樂透 (Lotto 6/49)", "威力彩 (Super Lotto)"])
    
    st.markdown("---")
    st.markdown("### 🔮 2. 輸入天體靈魂參數")
    
    # 計算日期範圍：1930年 ~ 未來三個月 (約90天)
    min_d = date(1930, 1, 1)
    max_d = date.today() + timedelta(days=90)
    
    # 加入範圍限制
    b_date = st.date_input(
        "出生日期", 
        value=date(1971, 1, 1),
        min_value=min_d,
        max_value=max_d
    )
    
    time_options = [
        "吉時 (不知時辰，以午時估算)", "晚子時 (23:00 - 24:00)", "早子時 (00:00 - 01:00)", "丑時 (01:00 - 03:00)", "寅時 (03:00 - 05:00)",
        "卯時 (05:00 - 07:00)", "辰時 (07:00 - 09:00)", "巳時 (09:00 - 11:00)",
        "午時 (11:00 - 13:00)", "未時 (13:00 - 15:00)", "申時 (15:00 - 17:00)",
        "酉時 (17:00 - 19:00)", "戌時 (19:00 - 21:00)", "亥時 (21:00 - 23:00)"
    ]
    b_hour_str = st.selectbox("出生時間", time_options)
    
    time_map = {
        "吉時 (不知時辰，以午時估算)": datetime(1971, 1, 1, 12, 0).time(),
        "晚子時 (23:00 - 24:00)": datetime(1971, 1, 1, 23, 30).time(),
        "早子時 (00:00 - 01:00)": datetime(1971, 1, 1, 0, 30).time(),
        "丑時 (01:00 - 03:00)": datetime(1971, 1, 1, 2, 0).time(),
        "寅時 (03:00 - 05:00)": datetime(1971, 1, 1, 4, 0).time(),
        "卯時 (05:00 - 07:00)": datetime(1971, 1, 1, 6, 0).time(),
        "辰時 (07:00 - 09:00)": datetime(1971, 1, 1, 8, 0).time(),
        "巳時 (09:00 - 11:00)": datetime(1971, 1, 1, 10, 0).time(),
        "午時 (11:00 - 13:00)": datetime(1971, 1, 1, 12, 0).time(),
        "未時 (13:00 - 15:00)": datetime(1971, 1, 1, 14, 0).time(),
        "申時 (15:00 - 17:00)": datetime(1971, 1, 1, 16, 0).time(),
        "酉時 (17:00 - 19:00)": datetime(1971, 1, 1, 18, 0).time(),
        "戌時 (19:00 - 21:00)": datetime(1971, 1, 1, 20, 0).time(),
        "亥時 (21:00 - 23:00)": datetime(1971, 1, 1, 22, 0).time()
    }
    b_time = time_map[b_hour_str]
    time_mode = b_hour_str
    
    # 算命盤基礎五行
    lunar = Solar.fromYmdHms(b_date.year, b_date.month, b_date.day, b_time.hour, b_time.minute, 0).getLunar()
    day_master = lunar.getEightChar().getDay()[0]
    
    # 生命靈數
    life_path = sum(int(d) for d in b_date.strftime("%Y%m%d"))
    while life_path > 9: life_path = sum(int(d) for d in str(life_path))
        
    wu_xing_map = {'甲':'木', '乙':'木', '丙':'火', '丁':'火', '戊':'土', '己':'土', '庚':'金', '辛':'金', '壬':'水', '癸':'水'}
    day_element = wu_xing_map.get(day_master, '水')
    
    tail_map = {'水':[1,6], '火':[2,7], '木':[3,8], '金':[4,9], '土':[5,0]}
    sheng_map = {'木':'水', '火':'木', '土':'火', '金':'土', '水':'金'}
    
    self_tails = tail_map[day_element]
    mother_tails = tail_map[sheng_map[day_element]]
    
    # === 大師級連動參數 ===
    # 1. 旺衰喜用神（與命盤分析頁同一套扶抑計分，含時柱；吉時以午時估算）
    eight_char = lunar.getEightChar()
    _gen = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    _ctrl = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    _inv_gen = {v: k for k, v in _gen.items()}
    _inv_ctrl = {v: k for k, v in _ctrl.items()}
    _rel = {day_element: "比劫", _inv_gen[day_element]: "印星", _gen[day_element]: "食傷", _ctrl[day_element]: "財星", _inv_ctrl[day_element]: "官殺"}
    _hidden = {"子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"], "卯": ["乙"], "辰": ["戊", "乙", "癸"], "巳": ["丙", "戊", "庚"], "午": ["丁", "己"], "未": ["己", "丁", "乙"], "申": ["庚", "壬", "戊"], "酉": ["辛"], "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"]}
    _stems = [eight_char.getYearGan(), eight_char.getMonthGan(), eight_char.getDayGan(), eight_char.getTimeGan()]
    _branches = [eight_char.getYearZhi(), eight_char.getMonthZhi(), eight_char.getDayZhi(), eight_char.getTimeZhi()]
    _score = {k: 0.0 for k in ["比劫", "印星", "食傷", "財星", "官殺"]}
    for _s in _stems:
        _score[_rel[wu_xing_map[_s]]] += 1.0
    for _bi, _b in enumerate(_branches):
        for _hi, _h in enumerate(_hidden[_b]):
            _w = (3.0 if _bi == 1 else 1.5) if _hi == 0 else (0.6 if _hi == 1 else 0.3)
            _score[_rel[wu_xing_map[_h]]] += _w
    _help = _score["比劫"] + _score["印星"]
    _drain = _score["食傷"] + _score["財星"] + _score["官殺"]
    _ratio = _help / (_help + _drain) if (_help + _drain) else 0.5
    if _ratio >= 0.58:
        strength_label, _xi = "身強", ["食傷", "財星", "官殺"]
    elif _ratio <= 0.42:
        strength_label, _xi = "身弱", ["印星", "比劫"]
    else:
        strength_label, _xi = "中和偏" + ("強" if _ratio >= 0.5 else "弱"), (["食傷", "財星"] if _ratio >= 0.5 else ["印星", "比劫"])
    favorable_elements = [e for e, r in _rel.items() if r in _xi]
    favorable_tails = []
    for e in favorable_elements: favorable_tails.extend(tail_map[e])

    # 2. 木星 (Jupiter) 幸運牽引
    # UTC 時間簡化計算
    _utc_dt = datetime(b_date.year, b_date.month, b_date.day, b_time.hour, b_time.minute) - timedelta(hours=8)
    jd = swe.julday(_utc_dt.year, _utc_dt.month, _utc_dt.day, _utc_dt.hour + _utc_dt.minute/60.0)
    jupiter_data, _ = swe.calc_ut(jd, swe.JUPITER)
    jupiter_deg = jupiter_data[0]
    j_tail1 = int(jupiter_deg) % 10
    j_tail2 = (int(jupiter_deg) // 10) % 10
    jupiter_tails = list(set([j_tail1, j_tail2]))
    if 0 in jupiter_tails: jupiter_tails.remove(0)
    if not jupiter_tails: jupiter_tails = [3, 8] # 木星預設
    
    st.info(f"**本命五行：** {day_master} ({day_element}) | **生命靈數：** {life_path}\n**旺運尾數：** {self_tails} | **木星幸運點：** {jupiter_tails}\n**旺衰：** {strength_label}（幫身占比 {_ratio:.0%}） | **喜用五行：** {'、'.join(favorable_elements)} (尾數 {favorable_tails})")
    
    st.markdown("---")
    st.markdown("### 💭 潛意識逼牌解碼 (選填)")
    st.info("💡 **資深彩迷解夢法**：系統已全面支援「網路十大夢牌」（如：蛇=財運夢、水=偏財夢、結婚=喜事夢、金錢=財神夢），並內建民間最流行的**「生肖法」**、**「尾數法」**及強大的**「組合夢法」**。請盡情描述您的夢境元素！")
    
    # 載入分流資料以供排行榜使用
    freq_data, overdue_data, zone2_data, db_connected = load_game_lottery_stats(game_choice)
    
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from dream_dict import dream_database
    
    is_lotto_ui = "大樂透" in game_choice
    max_num_ui = 49 if is_lotto_ui else 38

    dream_stats = []
    for keys, data in dream_database.items():
        valid_nums = [n for n in data["nums"] if n <= max_num_ui]
        if not valid_nums: continue
        total_hits = sum(freq_data.get(n, 0) for n in valid_nums)
        avg_hits = total_hits / len(valid_nums)
        dream_stats.append({
            "keyword": keys[0],
            "avg_hits": avg_hits,
            "total_hits": total_hits,
            "nums": valid_nums
        })
    top_dreams = sorted(dream_stats, key=lambda x: x["avg_hits"], reverse=True)[:3]
    
    with st.expander("📊 近期最強發財夢排行榜 (大數據實測)", expanded=False):
        st.markdown(f"<span style='font-size:14px; color:#aaa;'>基於 **{game_choice.split(' ')[0]}** 最新 100 期開獎數據，幫您找出近期最會開的超旺夢牌！</span>", unsafe_allow_html=True)
        for i, d in enumerate(top_dreams):
            st.markdown(f"**Top {i+1}：{d['keyword']}** <span style='color:#FFD700;'>(平均單碼命中 {d['avg_hits']:.1f} 次)</span>", unsafe_allow_html=True)
            st.caption(f"關聯號碼：{d['nums']} | 總開出次數：{d['total_hits']}")
            
    dream_input = st.text_area("請簡述您近期的夢境或強烈直覺：", placeholder="例如：我夢到好多鈔票被小偷拿走，旁邊還有一條蛇跑過去...")

    generate_btn = st.button("🚀 執行多維度合參運算", use_container_width=True)

def get_current_wealth_tail():
    y = datetime.now().year
    # 簡易九宮飛星財星推算
    # 8白星在 2026 為財，透過年份餘數動態推算
    base = 8
    offset = (y - 2026) % 9
    return (base - offset) % 9 if (base - offset) % 9 != 0 else 9

# ==========================================
# 3. 核心雙遊戲計分矩陣
# ==========================================
if generate_btn:
    # 徹底移除所有隨機機制，100% 純數據排序驅動
    
    is_lotto = "大樂透" in game_choice
    max_num = 49 if is_lotto else 38
    all_nums = list(range(1, max_num + 1))
    
    dream_nums_for_engine = []
    if dream_input:
        from dream_dict import analyze_dream_text
        dream_analysis = analyze_dream_text(dream_input, max_num=max_num, include_resonance=True)
        dream_nums_for_engine = [n for n in dream_analysis["numbers"] if 1 <= n <= max_num]
        
        if dream_nums_for_engine:
            st.success(f"🔮 潛意識共振捕捉成功！已將號碼注入運算核心：{', '.join(map(str, dream_nums_for_engine))}")
            with st.expander("🔎 夢境密碼來源拆解", expanded=False):
                if dream_analysis.get("matched_descs"):
                    st.write("**字典命中：**")
                    for desc in dream_analysis["matched_descs"][:8]:
                        st.markdown(f"- {desc}")
                if dream_analysis.get("base_numbers"):
                    st.write(f"📚 字典號碼：{sorted(dream_analysis['base_numbers'])}")
                if dream_analysis.get("code_numbers"):
                    st.write(f"🔢 夢境密碼：{sorted(dream_analysis['code_numbers'])}")
                if dream_analysis.get("resonance_numbers"):
                    st.write(f"🪞 鏡像/合數/尾數延伸：{sorted(dream_analysis['resonance_numbers'])}")
                if dream_analysis.get("code_hits"):
                    st.write("**規則命中：**")
                    for hit in dream_analysis["code_hits"][:8]:
                        st.caption(f"{hit['label']} → {hit['nums']}｜{hit['reason']}")
        else:
            st.warning("暫無捕捉到強烈靈動數字，將以純命理與大數據為您推演。")
    
    scores = {}
    wealth_star_tail = get_current_wealth_tail()
    resonance_nums = []
    
    for n in all_nums:
        score = 0
        tail = n % 10
        
        # 維度一：歷史熱度 (Max 30)；冷號不在此加分，由策略三專門捕捉，避免熱冷同時加分互相矛盾
        score += min(30, (freq_data.get(n, 10) / 25) * 30)
        
        # 維度二：五行與九宮飛星 (Max 30)
        if tail in self_tails: score += 15
        elif tail in mother_tails: score += 10
        if tail == wealth_star_tail: score += 5
            
        # 維度三：生命靈數共振 (Max 30)
        if n == life_path or sum(int(d) for d in str(n)) == life_path or tail == life_path:
            score += 20
        elif n % life_path == 0:
            score += 10
            
        # 維度四：大師級命理共振 (Max 20)
        # 1. 木星幸運牽引 (10分)
        if tail in jupiter_tails or n in jupiter_tails:
            score += 10
        # 2. 欠缺五行(用神)補足 (10分)
        if tail in favorable_tails:
            score += 10
            
        # ==========================================
        # 🌌 核心植入：夢境靈數強制共振加權
        # ==========================================
        # 判斷是否為大吉本命數 (維度二、三、四的強烈特徵)
        is_bazi_lucky = (tail in self_tails) or (tail in favorable_tails) or (n == life_path) or (tail == life_path) or (sum(int(d) for d in str(n)) == life_path)
        
        if dream_nums_for_engine and n in dream_nums_for_engine:
            score += 25  # 夢境加權（與其他維度同量級，不再壓過全部參數）
            if is_bazi_lucky:
                resonance_nums.append(n)
            
        scores[n] = round(score, 1)

    sorted_nums = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    
    # 計算第二區號碼（僅限威力彩 1~8）
    zone2_final = None
    if not is_lotto:
        zone2_scores = {}
        for n in range(1, 9):
            z2_score = (zone2_data.get(n, 20) / 40) * 40 
            if n == life_path: z2_score += 30 
            if n in self_tails: z2_score += 30 
            zone2_scores[n] = z2_score
        zone2_final = sorted(zone2_scores.items(), key=lambda x: x[1], reverse=True)[0][0]

    # 策略衍生
    top_6 = [x[0] for x in sorted_nums[:6]]
    
    # 策略二：靈數共振組 (依據合參分數嚴格降冪排列)
    res_pool = [n for n in all_nums if n % 10 == life_path or n == life_path or sum(int(d) for d in str(n)) == life_path]
    res_pool_sorted = sorted(res_pool, key=lambda n: scores.get(n, 0), reverse=True)
    strat_res = [n for n in res_pool_sorted if n not in top_6][:6]
    if len(strat_res) < 6:
        remaining_top = [x[0] for x in sorted_nums if x[0] not in strat_res and x[0] not in top_6]
        strat_res.extend(remaining_top[:6 - len(strat_res)])
        
    # 策略三：貴人生旺反轉組 (嚴格依據歷史遺漏值大到小排序，若冷度相同比分數)
    cold_but_lucky = sorted([n for n in all_nums if n % 10 in mother_tails and n not in top_6 and n not in strat_res], key=lambda n: (overdue_data.get(n, 0), scores.get(n, 0)), reverse=True)
    strat_cold = cold_but_lucky[:6]
    if len(strat_cold) < 6:
        remaining_cold = sorted([n for n in all_nums if n not in strat_cold and n not in top_6 and n not in strat_res], key=lambda n: (overdue_data.get(n, 0), scores.get(n, 0)), reverse=True)
        strat_cold.extend(remaining_cold[:6 - len(strat_cold)])

    def format_balls_html(nums, ball_class="ball-gold", z2=None):
        html = "".join([f"<div class='ball {ball_class}'>{n:02d}</div>" for n in sorted(nums)])
        if z2 is not None:
            html += f"<span class='zone2-txt'>➔ 第二區特別加持：</span><div class='ball ball-purple'>{z2:02d}</div>"
        return html

    # --- 前端畫面渲染 ---
    st.markdown(f"### 📊 【{game_choice}】天機爆發潛力分佈")
    
    top_15_df = pd.DataFrame(sorted_nums[:15], columns=['號碼', '合參分數'])
    top_15_df['號碼'] = top_15_df['號碼'].astype(str)
    fig = px.bar(top_15_df, x='號碼', y='合參分數', color='合參分數', color_continuous_scale='Magma', text='合參分數')
    fig.update_layout(height=230, margin=dict(l=20, r=20, t=20, b=20), xaxis_title="", yaxis_title="爆發指數")
    st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': False})

    # 存合參號碼池（三策略＋共振組），供包牌專區帶入
    try:
        st.session_state['hecan_pool'] = sorted(set(
            [int(x) for x in top_6] + [int(x) for x in strat_res]
            + [int(x) for x in strat_cold] + [int(x) for x in resonance_nums]))
    except Exception:
        pass

    col1, col2 = st.columns([2, 1])
    with col1:
        if len(resonance_nums) >= 3:
            res_html = format_balls_html(resonance_nums, 'ball-red', zone2_final)
            st.markdown(f"""
            <div class='strategy-card' style='border: 2px solid #FFD700; background: linear-gradient(145deg, #2a1a00 0%, #1a0f00 100%); animation: pulse-gold 2s infinite;'>
                <div class='strategy-title'>
                    <span style='color: #FFD700; font-size: 1.2em; font-weight: bold;'>🔥 天人合一！雙效共振大吉組</span>
                    <span style='color:#eeddcc; font-size:14px; display:block; margin-top:5px; line-height: 1.4;'>
                        以下號碼同時是您的夢牌與命盤喜用尾數／靈數，屬娛樂參考。
                    </span>
                </div>
                {res_html}
            </div>
            <style>
            @keyframes pulse-gold {{
                0% {{ box-shadow: 0 0 0 0 rgba(255, 215, 0, 0.4); }}
                70% {{ box-shadow: 0 0 0 10px rgba(255, 215, 0, 0); }}
                100% {{ box-shadow: 0 0 0 0 rgba(255, 215, 0, 0); }}
            }}
            </style>
            """, unsafe_allow_html=True)
            
        st.markdown(f"<div class='strategy-card'><div class='strategy-title'><span>🏆 策略一：天機獨尊組 (綜合分最高)</span><span style='color:#666; font-size:14px;'>整合大數據、日元生剋與飛星</span></div>{format_balls_html(top_6, 'ball-red', zone2_final)}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='strategy-card'><div class='strategy-title'><span>🔮 策略二：靈魂數字共振組</span><span style='color:#666; font-size:14px;'>本命靈數【{life_path}】與號碼波長對齊</span></div>{format_balls_html(strat_res, 'ball-gold', zone2_final)}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='strategy-card'><div class='strategy-title'><span>💧 策略三：貴人生旺反轉組</span><span style='color:#666; font-size:14px;'>依據相生尾數【{mother_tails}】捕捉高遺漏值</span></div>{format_balls_html(strat_cold, 'ball-blue', zone2_final)}</div>", unsafe_allow_html=True)

    with col2:
        st.success(f"✅ {game_choice} 運算完畢")
        st.markdown(f"**參數庫狀態：** 雙區解耦成功")
        st.info("🛡️ **核心聲明**：推薦號碼為歷史統計與命理參數的自創加權模型，僅供娛樂，不提高中獎機率。")
        st.markdown("---")
        z2_analysis = f"並依據您的靈魂共振頻率，精確鎖定第二區的關鍵獨頭號 **{zone2_final:02d}**。" if zone2_final else ""




    # ==========================================
    # 🏆 終極功能：生成「專屬天機預測單」與真實當日流勢
    # ==========================================
    st.markdown("---")
    st.markdown("### 📜 專屬天機預測單 (Ticket of Destiny)")

    # 1. 嚴謹計算：真實當日五行與十神流勢
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo("Asia/Taipei")).replace(tzinfo=None)
    lunar_today = Solar.fromYmd(today.year, today.month, today.day).getLunar()
    today_ganzhi = lunar_today.getDayInGanZhi()
    t_stem, t_branch = today_ganzhi[0], today_ganzhi[1]
    
    branch_wu_xing = {'子':'水', '丑':'土', '寅':'木', '卯':'木', '辰':'土', '巳':'火', '午':'火', '未':'土', '申':'金', '酉':'金', '戌':'土', '亥':'水'}
    t_stem_element = wu_xing_map.get(t_stem, '水')
    t_branch_element = branch_wu_xing.get(t_branch, '水')

    # 十神生剋矩陣：依據命主五行 vs 今日五行推演
    ten_gods = {
        '木': {'木':'比劫 (人緣合夥)', '火':'食傷 (靈感產出)', '土':'正偏財 (財富流動)', '金':'官殺 (壓力責任)', '水':'印星 (貴人資源)'},
        '火': {'火':'比劫 (人緣合夥)', '土':'食傷 (靈感產出)', '金':'正偏財 (財富流動)', '水':'官殺 (壓力責任)', '木':'印星 (貴人資源)'},
        '土': {'土':'比劫 (人緣合夥)', '金':'食傷 (靈感產出)', '水':'正偏財 (財富流動)', '木':'官殺 (壓力責任)', '火':'印星 (貴人資源)'},
        '金': {'金':'比劫 (人緣合夥)', '水':'食傷 (靈感產出)', '木':'正偏財 (財富流動)', '火':'官殺 (壓力責任)', '土':'印星 (貴人資源)'},
        '水': {'水':'比劫 (人緣合夥)', '木':'食傷 (靈感產出)', '火':'正偏財 (財富流動)', '土':'官殺 (壓力責任)', '金':'印星 (貴人資源)'}
    }
    
    t_s_god = ten_gods[day_element][t_stem_element]
    t_b_god = ten_gods[day_element][t_branch_element]
    
    # 判斷今日財運強弱給予建議
    if '財' in t_s_god or '財' in t_b_god or '食傷' in t_s_god or '食傷' in t_b_god:
        daily_comment = "今日天地氣場與您命盤呈【生財】之象，可小額娛樂參考，勿超出預算。"
    elif '印' in t_s_god or '印' in t_b_god:
        daily_comment = "今日【印星】護體，偏財屬穩健型，建議優先參考系統的大數據策略一。"
    else:
        daily_comment = "今日氣場偏向【克耗】，宜保守小試，隨緣勿執著。"

    # 2. 繪製高質感預測單 UI
    z2_display = f"第二區：{zone2_final:02d}" if zone2_final else "無第二區"
    
    # ⚠️ 終極修復：將所有的 HTML 壓縮在一起，消除所有「空白行」與「縮排」，徹底防止 Markdown 誤判！
    ticket_html = f"""<div style="background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%); padding: 30px; border-radius: 12px; box-shadow: 0 20px 40px rgba(0,0,0,0.5); border: 2px solid #D4AF37; max-width: 600px; margin: 0 auto; color: #FFF; font-family: 'Noto Serif TC', serif;"><div style="text-align: center; border-bottom: 1px dashed #D4AF37; padding-bottom: 15px; margin-bottom: 20px;"><h2 style="color: #D4AF37; margin: 0; font-weight: 900; letter-spacing: 2px;">STAR★START 天機預測單</h2><p style="color: #94a3b8; font-size: 14px; margin-top: 5px;">生成時間：{today.strftime('%Y-%m-%d %H:%M')}</p></div><div style="margin-bottom: 20px; font-size: 15px; line-height: 1.8;"><div style="display: flex; justify-content: space-between;"><span style="color:#D4AF37;">目標：</span><span>{game_choice}</span></div><div style="display: flex; justify-content: space-between;"><span style="color:#D4AF37;">命主五行：</span><span>{day_master} ({day_element})</span></div><div style="display: flex; justify-content: space-between;"><span style="color:#D4AF37;">生命靈數：</span><span>{life_path}</span></div><div style="display: flex; justify-content: space-between;"><span style="color:#D4AF37;">今日干支：</span><span>{today_ganzhi} ({t_stem_element} / {t_branch_element})</span></div><div style="display: flex; justify-content: space-between;"><span style="color:#D4AF37;">當日流勢：</span><span>天干 {t_s_god} / 地支 {t_b_god}</span></div></div><div style="background: rgba(255,255,255,0.05); padding: 15px; border-radius: 8px; border-left: 4px solid #D4AF37; margin-bottom: 20px;"><p style="margin:0; font-size: 14px; color: #cbd5e1;">💡 <b>流日玄學判定：</b>{daily_comment}</p></div><div style="margin-bottom: 15px;"><p style="color: #D4AF37; font-weight: bold; margin-bottom: 5px;">🏆 策略一：天機獨尊組</p><p style="font-size: 20px; font-weight: 900; letter-spacing: 3px; margin:0;">{', '.join([f'{n:02d}' for n in top_6])} <span style="color:#c084fc; font-size: 16px;">[{z2_display}]</span></p></div><div style="margin-bottom: 15px;"><p style="color: #D4AF37; font-weight: bold; margin-bottom: 5px;">🔮 策略二：靈數共振組</p><p style="font-size: 20px; font-weight: 900; letter-spacing: 3px; margin:0;">{', '.join([f'{n:02d}' for n in strat_res])} <span style="color:#c084fc; font-size: 16px;">[{z2_display}]</span></p></div><div style="margin-bottom: 20px;"><p style="color: #D4AF37; font-weight: bold; margin-bottom: 5px;">💧 策略三：貴人生旺反轉組</p><p style="font-size: 20px; font-weight: 900; letter-spacing: 3px; margin:0;">{', '.join([f'{n:02d}' for n in strat_cold])} <span style="color:#c084fc; font-size: 16px;">[{z2_display}]</span></p></div><div style="text-align: center; border-top: 1px dashed #D4AF37; padding-top: 15px;"><p style="color: #64748b; font-size: 12px; margin: 0;">建議您手機截圖保留此單，攜至彩券行作為劃卡依據。</p></div></div>"""
    
    st.markdown(ticket_html, unsafe_allow_html=True)
    
    # 3. 提供純文字檔下載按鈕
    export_txt = f"""STAR★START 天機預測單
生成時間：{today.strftime('%Y-%m-%d %H:%M')}
---------------------------
目標遊戲：{game_choice}
今日流勢：{today_ganzhi} | 天干 {t_s_god} / 地支 {t_b_god}
流日判定：{daily_comment}
---------------------------
🏆 策略一 (天機獨尊)：{', '.join([f'{n:02d}' for n in top_6])} | {z2_display}
🔮 策略二 (靈數共振)：{', '.join([f'{n:02d}' for n in strat_res])} | {z2_display}
💧 策略三 (生旺反轉)：{', '.join([f'{n:02d}' for n in strat_cold])} | {z2_display}
---------------------------
祝您好運！
"""
    
    col_dl1, col_dl2, col_dl3 = st.columns([1,2,1])
    with col_dl2:
        st.download_button(
            label="💾 下載預測單 (TXT檔)",
            data=export_txt,
            file_name=f"天機預測單_{today.strftime('%Y%m%d')}.txt",
            mime="text/plain",
            use_container_width=True
        )

# ==========================================
# 4. 歷史回測：彙總盲測對照隨機基準
# ==========================================
st.markdown("---")
with st.expander("🔥 歷史回測：彙總盲測對照隨機基準", expanded=False):
    st.markdown("逐期盲測最近 100 期：每一期只用該期之前 100 期的統計與您的命理參數算分選 6 碼，再對答案彙總，並與隨機選號基準對照。夢境參數不納入回測。")

    db_path = os.path.join(root_dir, 'lottery_data.db')
    if os.path.exists(db_path):
        if st.button("⚖️ 啟動彙總盲測（最近 100 期）", use_container_width=True):
            conn = sqlite3.connect(db_path)
            test_table = "lotto" if "大樂透" in game_choice else "super_lotto"
            max_num_bt = 49 if "大樂透" in game_choice else 38
            try:
                df_bt = pd.read_sql_query(f"SELECT * FROM {test_table} ORDER BY 期別 DESC LIMIT 220", conn)
            finally:
                conn.close()
            num_cols = ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']
            if len(df_bt) < 120:
                st.warning("資料不足 120 期，無法彙總回測。")
            else:
                import random as _random
                _rng = _random.Random(42)
                hits_list, rand_hits, rows = [], [], []
                wealth_tail_bt = get_current_wealth_tail()
                for idx in range(100):
                    target = df_bt.iloc[idx]
                    hist = df_bt.iloc[idx + 1: idx + 101]
                    actual = set(int(x) for x in target[num_cols].values.tolist())
                    hist_nums = hist[num_cols].values.flatten()
                    hist_freq = pd.Series(hist_nums).value_counts().to_dict()
                    bt_scores = {}
                    for n in range(1, max_num_bt + 1):
                        tail = n % 10
                        s = min(30, (hist_freq.get(n, 0) / 25) * 30)
                        if tail in self_tails: s += 15
                        elif tail in mother_tails: s += 10
                        if tail == wealth_tail_bt: s += 5
                        if n == life_path or sum(int(d) for d in str(n)) == life_path or tail == life_path:
                            s += 20
                        elif n % life_path == 0:
                            s += 10
                        if tail in jupiter_tails or n in jupiter_tails: s += 10
                        if tail in favorable_tails: s += 10
                        bt_scores[n] = s
                    pick = [x[0] for x in sorted(bt_scores.items(), key=lambda kv: kv[1], reverse=True)[:6]]
                    h = len(set(pick) & actual)
                    hits_list.append(h)
                    rand_hits.append(len(set(_rng.sample(range(1, max_num_bt + 1), 6)) & actual))
                    if idx < 10:
                        rows.append({"期別": str(target['期別']), "盲測選號": "、".join(f"{n:02d}" for n in sorted(pick)), "實際開獎": "、".join(f"{n:02d}" for n in sorted(actual)), "命中": h})
                theory = 36 / max_num_bt
                st.markdown(
                    f"**彙總結果（100 期）**：合參策略一平均命中 **{sum(hits_list)/len(hits_list):.3f}** 碼，中 3 碼以上 {sum(1 for h in hits_list if h >= 3)} 期；"
                    f"隨機基準平均命中 **{sum(rand_hits)/len(rand_hits):.3f}** 碼，中 3 碼以上 {sum(1 for h in rand_hits if h >= 3)} 期；"
                    f"理論隨機平均 {theory:.3f} 碼。兩者接近即代表策略未贏過亂選，算牌價值在參與感。"
                )
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                st.caption("回測方式：每期僅用開獎前 100 期統計，權重與主程式相同（不含夢境）；隨機基準以固定種子模擬，僅供對照。")
    else:
        st.info("⚠️ 找不到 `lottery_data.db` 資料庫，回測暫時無法執行。")
