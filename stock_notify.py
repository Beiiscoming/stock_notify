"""
可口可樂（KO）股價通知腳本
定時抓取股價並透過 LINE Messaging API 推送到 LINE
"""

import yfinance as yf
import requests
from datetime import datetime, timedelta

# === LINE Messaging API 設定 ===
CHANNEL_ACCESS_TOKEN = "rUpoHi1EG2iZdOhHduvxgT48i47gDnaXreJzNFnLmIcB0zxzQ3w1kis8GZ0Xfb8qMHeDDeW8VEpoctsue8mrFIkJ3T00Mj2GRPInYyvfv6qV2F6ZzRajzRcNIEnxVG8yvT5wVZXmVX2ue26v34sdZQdB04t89/1O/w1cDnyilFU="
USER_ID = "Uf192f83f5e0ec6cc719417cc85b0b94c"

# === 股票設定 ===
STOCK_SYMBOL = "KO"  # 可口可樂
STOCK_NAME = "可口可樂"


def calc_kd(hist, n=9):
    """計算 KD 值（隨機指標），n 為 RSV 週期，預設 9 日"""
    if len(hist) < n:
        return None, None

    low_min = hist["Low"].rolling(window=n).min()
    high_max = hist["High"].rolling(window=n).max()

    # RSV = (收盤 - N日最低) / (N日最高 - N日最低) * 100
    rsv = (hist["Close"] - low_min) / (high_max - low_min) * 100

    # K、D 初始值設為 50
    k_values = [50.0]
    d_values = [50.0]

    for i in range(n - 1, len(rsv)):
        if pandas_isna(rsv.iloc[i]):
            continue
        k = 2 / 3 * k_values[-1] + 1 / 3 * rsv.iloc[i]
        d = 2 / 3 * d_values[-1] + 1 / 3 * k
        k_values.append(k)
        d_values.append(d)

    if len(k_values) < 2:
        return None, None

    return k_values[-1], d_values[-1]


def pandas_isna(val):
    """檢查是否為 NaN"""
    try:
        import math
        return math.isnan(val)
    except (TypeError, ValueError):
        return False


def find_last_decline_info(hist):
    """
    找出前次下跌的最低點，以及該次下跌前的最高點。
    回傳：(最高點價格, 最高點日期, 最低點價格, 最低點日期)
    """
    closes = hist["Close"].values
    dates = hist.index
    n = len(closes)

    if n < 3:
        return None, None, None, None

    # 從最新往回找，跳過目前上漲或持平的段落
    i = n - 1
    while i > 0 and closes[i] >= closes[i - 1]:
        i -= 1

    # 現在 i 是最近一次下跌段的結尾
    # 繼續往回找，走過下跌段，直到開始上漲
    decline_end = i
    while i > 0 and closes[i] <= closes[i - 1]:
        i -= 1

    # 下跌段的範圍是 i ~ decline_end
    decline_start = i
    if decline_start >= decline_end:
        return None, None, None, None

    # 下跌段最低點
    decline_segment = closes[decline_start:decline_end + 1]
    decline_dates = dates[decline_start:decline_end + 1]
    min_idx = decline_segment.argmin()
    low_price = decline_segment[min_idx]
    low_date = decline_dates[min_idx].strftime("%Y-%m-%d")

    # 下跌前的最高點：從 decline_start 再往回找上漲段的頂點
    j = decline_start
    while j > 0 and closes[j] >= closes[j - 1]:
        j -= 1

    # j ~ decline_start 就是下跌前的上漲段
    peak_segment = closes[j:decline_start + 1]
    peak_dates = dates[j:decline_start + 1]
    max_idx = peak_segment.argmax()
    high_price = peak_segment[max_idx]
    high_date = peak_dates[max_idx].strftime("%Y-%m-%d")

    return high_price, high_date, low_price, low_date


def get_stock_data(include_kd=False):
    """取得股票資料，include_kd=True 時包含 KD 值"""
    stock = yf.Ticker(STOCK_SYMBOL)

    # 取得最近 5 天的資料（確保有交易日數據）
    hist = stock.history(period="5d")
    if hist.empty:
        return None

    # 最新一筆
    latest = hist.iloc[-1]
    latest_date = hist.index[-1].strftime("%Y-%m-%d")
    close_price = latest["Close"]
    volume = latest["Volume"]

    # 計算漲跌
    if len(hist) >= 2:
        prev_close = hist.iloc[-2]["Close"]
        change = close_price - prev_close
        change_pct = (change / prev_close) * 100
    else:
        change = 0
        change_pct = 0

    # 取得近一個月資料計算月漲跌
    hist_month = stock.history(period="1mo")
    if len(hist_month) >= 2:
        month_start = hist_month.iloc[0]["Close"]
        month_change_pct = ((close_price - month_start) / month_start) * 100
    else:
        month_change_pct = 0

    # 漲跌符號
    arrow = "🔺" if change >= 0 else "🔻"
    month_arrow = "📈" if month_change_pct >= 0 else "📉"

    message = (
        f"{'='*20}\n"
        f"📊 {STOCK_NAME}（{STOCK_SYMBOL}）股價通知\n"
        f"{'='*20}\n"
        f"\n"
        f"📅 日期：{latest_date}\n"
        f"💰 收盤價：${close_price:.2f}\n"
        f"{arrow} 日漲跌：{change:+.2f}（{change_pct:+.2f}%）\n"
        f"{month_arrow} 月漲跌：{month_change_pct:+.2f}%\n"
        f"📦 成交量：{volume:,.0f}\n"
    )

    # 前次下跌區間（高點→低點）
    hist_long = stock.history(period="6mo")
    high_price, high_date, low_price, low_date = find_last_decline_info(hist_long)
    if low_price is not None and high_price is not None:
        decline_pct = ((low_price - high_price) / high_price) * 100
        rebound_pct = ((close_price - low_price) / low_price) * 100
        message += (
            f"\n"
            f"📍 前次下跌區間\n"
            f"  下跌前高點：${high_price:.2f}（{high_date}）\n"
            f"  下跌最低點：${low_price:.2f}（{low_date}）\n"
            f"  跌幅：{decline_pct:+.2f}%\n"
            f"  距低點反彈：{rebound_pct:+.2f}%\n"
        )

    # KD 值（需要較長歷史資料來計算）
    if include_kd:
        hist_kd = stock.history(period="3mo")
        k_val, d_val = calc_kd(hist_kd)
        if k_val is not None:
            # KD 判讀
            if k_val > 80:
                kd_signal = "超買區（留意回檔）"
            elif k_val < 20:
                kd_signal = "超賣區（留意反彈）"
            elif k_val > d_val:
                kd_signal = "K 在 D 之上（偏多）"
            else:
                kd_signal = "K 在 D 之下（偏空）"

            message += (
                f"\n"
                f"📉 KD 指標（9日）\n"
                f"  K 值：{k_val:.2f}\n"
                f"  D 值：{d_val:.2f}\n"
                f"  訊號：{kd_signal}\n"
            )

    message += f"\n{'='*20}\n"

    return message


def send_line_message(message):
    """透過 LINE Messaging API 推送訊息"""
    url = "https://api.line.me/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {CHANNEL_ACCESS_TOKEN}",
    }
    payload = {
        "to": USER_ID,
        "messages": [
            {
                "type": "text",
                "text": message,
            }
        ],
    }

    response = requests.post(url, headers=headers, json=payload)

    if response.status_code == 200:
        print(f"[{datetime.now()}] 訊息發送成功！")
    else:
        print(f"[{datetime.now()}] 發送失敗：{response.status_code} - {response.text}")


def main():
    print(f"[{datetime.now()}] 開始抓取 {STOCK_NAME} 股價...")

    message = get_stock_data()
    if message:
        send_line_message(message)
        # Windows 終端機可能不支援 emoji，用 replace 避免錯誤
        try:
            print(message)
        except UnicodeEncodeError:
            print(message.encode("utf-8", errors="replace").decode("utf-8"))
    else:
        error_msg = "無法取得股價資料"
        send_line_message(error_msg)


if __name__ == "__main__":
    main()
