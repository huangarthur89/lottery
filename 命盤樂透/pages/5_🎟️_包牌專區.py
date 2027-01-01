# -*- coding: utf-8 -*-
"""統一包牌專區：539／大樂透／威力彩系統組合（連碰），號碼可帶入其他頁已算好的結果。"""
import itertools
import math
import re

import streamlit as st

st.set_page_config(page_title="包牌專區", page_icon="🎟️", layout="wide")

GAMES = {
    "今彩539": {"max_num": 39, "pick": 5, "price": 50, "zone2": False},
    "大樂透": {"max_num": 49, "pick": 6, "price": 50, "zone2": False},
    "威力彩": {"max_num": 38, "pick": 6, "price": 100, "zone2": True},
}
MAX_POOL = 10


def _nums_from(res, *fields):
    out = []
    if isinstance(res, dict):
        for f in fields:
            v = res.get(f) or []
            out += [int(x) for x in v if str(x).isdigit() or isinstance(x, (int, float))]
    elif isinstance(res, (list, tuple)):
        out = [int(x) for x in res]
    return sorted(set(out))


def sources():
    ss = st.session_state
    return [
        ("🌙 夢境號碼（大樂透頁）", _nums_from(ss.get("lotto_dream_res"), "final_base", "dropped_nums", "ai_added_nums"), "pages/2_🎰_樂透分析.py"),
        ("🌙 夢境號碼（威力彩頁）", _nums_from(ss.get("super_dream_res"), "final_base", "dropped_nums", "ai_added_nums"), "pages/2_🎰_樂透分析.py"),
        ("🧭 自選＋八字微調（大樂透頁）", _nums_from(ss.get("lotto_custom_res"), "final_base", "user_input_nums"), "pages/2_🎰_樂透分析.py"),
        ("🧭 自選＋八字微調（威力彩頁）", _nums_from(ss.get("super_custom_res"), "final_base", "user_input_nums"), "pages/2_🎰_樂透分析.py"),
        ("📊 AI 大數據母體（大樂透）", _nums_from(ss.get("ai_pool_lotto")), "pages/2_🎰_樂透分析.py"),
        ("📊 AI 大數據母體（威力彩）", _nums_from(ss.get("ai_pool_super")), "pages/2_🎰_樂透分析.py"),
        ("☯️ 命盤×樂透合參號碼池", _nums_from(ss.get("hecan_pool")), "pages/3_☯️_命盤_樂透合參.py"),
    ]


def comb(n, k):
    return math.comb(n, k) if 0 <= k <= n else 0


def prize_table(game, n, zone2_count=1):
    """回傳 (欄位, [(情境, [各獎注數], 總中獎注數), ...])，算法同彩券行對獎注數表。"""
    if game == "今彩539":
        cols = ["二星", "三星", "四星", "五星"]
        rows = []
        for h in range(2, 6):
            counts = [comb(h, j) * comb(n - h, 5 - j) for j in range(2, 6)]
            rows.append((f"中{h}顆", counts, sum(counts)))
        return cols, rows
    if game == "大樂透":
        cols = ["普獎", "七獎", "六獎", "五獎", "四獎", "三獎", "二獎", "頭獎"]
        rows = []
        for h in range(2, 7):
            for s in (0, 1):
                if h == 6 and s == 0:
                    label = "中6顆"
                elif s:
                    label = f"中{h}+特別號"
                else:
                    label = f"中{h}顆"
                if h < 3 and not s:
                    continue
                def cnt(j, with_sp):
                    if s:
                        return comb(h, j) * comb(n - h - 1, 6 - j - 1) if with_sp else comb(h, j) * comb(n - h - 1, 6 - j)
                    return comb(h, j) * comb(n - h, 6 - j) if not with_sp else 0
                counts = [cnt(3, False), cnt(2, True), cnt(3, True), cnt(4, False),
                          cnt(4, True), cnt(5, False), cnt(5, True), cnt(6, False) + cnt(6, True)]
                rows.append((label, counts, sum(counts)))
        return cols, rows
    # 威力彩
    cols = ["普獎", "玖獎", "捌獎", "柒獎", "陸獎", "伍獎", "肆獎", "參獎", "貳獎", "頭獎"]
    rows = []
    m = zone2_count
    for h in range(1, 7):
        for hit2 in (False, True):
            if h == 1 and not hit2:
                continue
            def cnt(j, with2):
                base = comb(h, j) * comb(n - h, 6 - j)
                if hit2:
                    return base * 1 if with2 else base * (m - 1)
                return base * m if not with2 else 0
            counts = [cnt(1, True), cnt(3, False), cnt(2, True), cnt(3, True), cnt(4, False),
                      cnt(4, True), cnt(5, False), cnt(5, True), cnt(6, False), cnt(6, True)]
            rows.append((f"第一區中{h}顆{'＋第二區中' if hit2 else '、第二區未中'}", counts, sum(counts)))
    return cols, rows


st.title("🎟️ 包牌專區（系統組合／連碰）")
st.caption("把最多 10 個號碼全部組合都買下來。號碼可以帶入其他頁已經算好的夢境、八字微調、AI 大數據與合參結果，不用重算。包牌不提高每注中獎機率，只是買更多注，僅供娛樂。")
if st.button("← 返回整合首頁", key="back_home_baopai"):
    st.switch_page("app.py")

game = st.radio("選擇彩券", list(GAMES.keys()), horizontal=True, key="baopai_game")
cfg = GAMES[game]
st.caption(f"{game}：1～{cfg['max_num']} 選 {cfg['pick']} 個"
           + ("＋第二區 1～8 選 1 個" if cfg["zone2"] else "")
           + f"，每注 NT${cfg['price']}。")

st.markdown("### 1️⃣ 號碼來源（勾選要帶入的）")
picked = []
for i, (label, nums, page) in enumerate(sources()):
    usable = [x for x in nums if 1 <= x <= cfg["max_num"]]
    dropped = [x for x in nums if x > cfg["max_num"]]
    c1, c2 = st.columns([4, 1])
    with c1:
        if usable:
            use = st.checkbox(
                f"{label}：{'、'.join(f'{x:02d}' for x in usable)}"
                + (f"（{ '、'.join(f'{x:02d}' for x in dropped)} 超過{game}範圍，不帶入）" if dropped else ""),
                key=f"baopai_src_{i}")
            if use:
                picked += usable
        else:
            st.markdown(f"{label}：尚未計算")
    with c2:
        if not usable and st.button("去算一次", key=f"baopai_go_{i}"):
            st.switch_page(page)

manual_str = st.text_input("✏️ 手動加號碼（空格或逗號分隔）", placeholder="例如: 01 05 12 24 38", key="baopai_manual")
manual = sorted(set(int(x) for x in re.findall(r"\d+", manual_str) if 1 <= int(x) <= cfg["max_num"]))
picked = sorted(set(picked + manual))

st.markdown("### 2️⃣ 包牌號碼（最多 10 個）")
if len(picked) > MAX_POOL:
    st.warning(f"目前有 {len(picked)} 個號碼，超過上限 10 個。請取消勾選一些來源，或在下方移除號碼。")
_pool_key, _prev_key = f"baopai_pool_{game}", f"baopai_prev_{game}"
if st.session_state.get(_prev_key) != picked:
    st.session_state[_pool_key] = picked[:MAX_POOL]
    st.session_state[_prev_key] = picked
pool = st.multiselect("確認要包的號碼（可點 × 移除）", options=list(range(1, cfg["max_num"] + 1)),
                      format_func=lambda x: f"{x:02d}", key=_pool_key)
pool = sorted(set(pool))

zone2 = []
if cfg["zone2"]:
    zcol1, zcol2 = st.columns([3, 1])
    with zcol1:
        zone2 = st.multiselect("第二區號碼（1～8，可多選包牌）", options=list(range(1, 9)),
                               default=[1], format_func=lambda x: f"{x:02d}", key="baopai_zone2")
    with zcol2:
        if st.button("第二區全包 1～8", key="baopai_zone2_all"):
            st.session_state["baopai_zone2"] = list(range(1, 9))
            st.rerun()
    zone2 = sorted(set(zone2))

n, k = len(pool), cfg["pick"]
if n < k:
    st.info(f"還需要至少 {k} 個號碼才能包{game}（目前 {n} 個）。先去其他頁算號碼再回來勾選，或手動輸入。")
elif cfg["zone2"] and not zone2:
    st.info("請至少選 1 個第二區號碼。")
else:
    tickets_first = comb(n, k)
    total = tickets_first * (len(zone2) if cfg["zone2"] else 1)
    cost = total * cfg["price"]
    st.success(f"🎯 包牌號碼：{'、'.join(f'{x:02d}' for x in pool)}"
               + (f"｜第二區：{'、'.join(f'{x:02d}' for x in zone2)}" if cfg["zone2"] else "")
               + f"\n\n💰 共 **{total:,} 注**，總金額 **NT${cost:,}**")
    if cost >= 10000:
        st.warning(f"⚠️ 金額已達 NT${cost:,}，請確認預算再到彩券行投注。")

    combos = list(itertools.combinations(pool, k))
    lines = []
    for c in combos:
        base = " ".join(f"{x:02d}" for x in c)
        if cfg["zone2"]:
            lines += [f"{base} ＋ 第二區 {z:02d}" for z in zone2]
        else:
            lines.append(base)
    with st.expander(f"📋 全部組合清單（{total:,} 注）", expanded=total <= 56):
        cols = st.columns(4)
        for i, line in enumerate(lines):
            with cols[i % 4]:
                st.markdown(f"**第 {i + 1:03d} 注**：`{line}`")
    st.download_button("📥 下載注單清單（txt）",
                       data=f"{game} 包牌注單\n號碼：{'、'.join(f'{x:02d}' for x in pool)}\n"
                            + (f"第二區：{'、'.join(f'{x:02d}' for x in zone2)}\n" if cfg["zone2"] else "")
                            + f"共 {total} 注，NT${cost:,}\n\n"
                            + "\n".join(f"第{i + 1:03d}注 {line}" for i, line in enumerate(lines)),
                       file_name=f"{game}包牌注單.txt", mime="text/plain", key="baopai_dl")

    st.markdown("### 3️⃣ 對獎注數表（同彩券行那張表）")
    st.caption("看你的包牌號碼中了幾顆，各獎項會中幾注。")
    cols, rows = prize_table(game, n, len(zone2) if cfg["zone2"] else 1)
    md = "| 中獎情形 | " + " | ".join(cols) + " | 中獎總注數 |\n| :--- | " + " | ".join([":---:"] * len(cols)) + " | :---: |\n"
    for label, counts, tot in rows:
        md += f"| {label} | " + " | ".join(str(c) if c else "" for c in counts) + f" | {tot} |\n"
    st.markdown(md)
