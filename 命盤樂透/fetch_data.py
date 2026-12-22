import pandas as pd
import requests
import urllib3
import datetime
import html
import re
import sqlite3
import os
import sys

# 隱藏不安全連線的警告提示
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DB_PATH = 'lottery_data.db'
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}


def save_to_db(new_df, table_name):
    if new_df.empty:
        raise RuntimeError(f"[{table_name}] 沒有抓到任何資料，視為抓取失敗。")
    conn = sqlite3.connect(DB_PATH)
    try:
        try:
            old_df = pd.read_sql(f'SELECT * FROM {table_name}', conn)
            old_df['日期'] = pd.to_datetime(old_df['日期']).dt.date
        except Exception:
            old_df = pd.DataFrame()

        # 合併新舊資料
        combined = pd.concat([old_df, new_df])
        # 根據「期別」去重複，保留最新的
        combined = combined.drop_duplicates(subset=['期別'], keep='last')
        combined = combined.sort_values('日期', ascending=False)

        # 存回資料庫
        combined.to_sql(table_name, conn, if_exists='replace', index=False)
        print(f"[{table_name}] 成功更新資料庫。目前總筆數: {len(combined)}，最新日期: {combined['日期'].max()}")
    finally:
        conn.close()


def _draw(period, date_obj, normal_nums, special_num):
    return {
        '期別': int(period),
        '日期': date_obj,
        'N1': normal_nums[0], 'N2': normal_nums[1], 'N3': normal_nums[2],
        'N4': normal_nums[3], 'N5': normal_nums[4], 'N6': normal_nums[5],
        '特別號': special_num,
        '和值': sum(normal_nums),
    }


def _valid(normal_nums, special_num, max_normal, max_special):
    return (
        len(normal_nums) == 6
        and len(set(normal_nums)) == 6
        and all(1 <= n <= max_normal for n in normal_nums)
        and 1 <= special_num <= max_special
    )


def fetch_official(year, month, endpoint, res_key, label, max_normal, max_special):
    """台灣彩券官方 API。失敗或被擋時回傳空清單，交給備援來源。"""
    url = (f'https://api.taiwanlottery.com/TLCAPIWeB/Lottery/{endpoint}'
           f'?period=&month={year}-{month:02d}&pageNum=1&pageSize=50')
    try:
        response = requests.get(url, headers=HEADERS, timeout=15, verify=False)
        if response.status_code != 200:
            print(f"[{label}] 官方 API 回傳 HTTP {response.status_code}，改用備援來源。")
            return []
        data = response.json()
        draws = []
        items = (data.get('content') or {}).get(res_key) or []
        for item in items:
            nums = item.get('drawNumberSize', [])
            if len(nums) < 7:
                continue
            normal_nums, special_num = nums[:6], nums[6]
            if not _valid(normal_nums, special_num, max_normal, max_special):
                continue
            date_obj = datetime.date.fromisoformat(item['lotteryDate'].split('T')[0])
            draws.append(_draw(item['period'], date_obj, normal_nums, special_num))
        return draws
    except Exception as e:
        print(f"[{label}] 官方 API 抓取 {year}/{month} 失敗: {e}，改用備援來源。")
        return []


def fetch_fallback(slug, label, max_normal, max_special, pages=2):
    """備援來源：彩券最前線歷史紀錄頁（https://top-lottery.com/history/<slug>）。

    官方 API 會擋 GitHub Actions 等機房 IP（回 403 純文字），
    因此官方抓不到時改解析此站的歷史表格。抓前兩頁約 30 期，
    足以涵蓋每日增量與短期缺口。
    """
    draws = []
    seen = set()
    for page in range(1, pages + 1):
        url = f'https://top-lottery.com/history/{slug}' + ('' if page == 1 else f'/{page}')
        response = requests.get(url, headers=HEADERS, timeout=20)
        if response.status_code != 200:
            raise RuntimeError(f"[{label}] 備援來源 {url} 回傳 HTTP {response.status_code}")
        text = re.sub(r'<script.*?</script>', '', response.text, flags=re.S)
        text = re.sub(r'<style.*?</style>', '', text, flags=re.S)
        text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
        text = re.sub(r'\s+', ' ', text)
        # 表格列格式：期別 [最新] 日期（週X） N1 N2 N3 N4 N5 N6 特別號
        pattern = re.compile(
            r'(\d{9})\s*(?:最新\s*)?(\d{4}-\d{2}-\d{2})\s*（[^）]*）\s*'
            r'((?:\d{1,2}\s+){6}\d{1,2})(?!\d)'
        )
        for period, date_str, nums_str in pattern.findall(text):
            if period in seen:
                continue
            nums = [int(n) for n in nums_str.split()]
            normal_nums, special_num = nums[:6], nums[6]
            if not _valid(normal_nums, special_num, max_normal, max_special):
                print(f"[{label}] 備援來源第 {period} 期號碼異常，跳過: {nums}")
                continue
            seen.add(period)
            draws.append(_draw(period, datetime.date.fromisoformat(date_str),
                               normal_nums, special_num))
    print(f"[{label}] 備援來源解析到 {len(draws)} 期。")
    return draws


def fetch_game(endpoint, res_key, slug, label, max_normal, max_special):
    today = datetime.date.today()
    months = [(today.year, today.month)]
    if today.month == 1:
        months.append((today.year - 1, 12))
    else:
        months.append((today.year, today.month - 1))

    draws = []
    for year, month in reversed(months):
        print(f"[{label}] 正在抓取 {year} 年 {month} 月資料...")
        draws.extend(fetch_official(year, month, endpoint, res_key, label,
                                    max_normal, max_special))
    if not draws:
        draws = fetch_fallback(slug, label, max_normal, max_special)
    if not draws:
        raise RuntimeError(f"[{label}] 官方 API 與備援來源都抓不到資料。")
    return draws


if __name__ == "__main__":
    print("🚀 開始執行自動抓取樂透資料任務...")
    # 確保資料庫在對的路徑
    work_dir = os.path.dirname(os.path.abspath(__file__))
    DB_PATH = os.path.join(work_dir, 'lottery_data.db')

    try:
        lotto_data = fetch_game('Lotto649Result', 'lotto649Res', 'big',
                                '大樂透', 49, 49)
        save_to_db(pd.DataFrame(lotto_data), 'lotto')

        super_lotto_data = fetch_game('SuperLotto638Result', 'superLotto638Res',
                                      'super', '威力彩', 38, 8)
        save_to_db(pd.DataFrame(super_lotto_data), 'super_lotto')
    except Exception as e:
        # 抓不到資料就讓 workflow 失敗亮紅燈，不要再靜默顯示成功
        print(f"❌ 任務失敗: {e}")
        sys.exit(1)

    print("✅ 任務執行完畢！")
