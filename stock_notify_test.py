"""
測試版：每 5 分鐘推送一次，30 分鐘後自動結束
"""

import sys
import time
from datetime import datetime
from stock_notify import get_stock_data, send_line_message, STOCK_NAME

INTERVAL = 1 * 60  # 1 分鐘
TOTAL = 6 * 60     # 6 分鐘（共約 7 次）

def log(msg):
    print(f"[{datetime.now()}] {msg}", flush=True)

def main():
    start = time.time()
    run_count = 0
    total_runs = TOTAL // INTERVAL + 1  # 預計 7 次（第0、5、10、15、20、25、30分鐘）

    log(f"啟動測試：每 5 分鐘推送一次，共約 {total_runs} 次，30 分鐘後結束")

    while time.time() - start < TOTAL:
        run_count += 1
        elapsed = int((time.time() - start) / 60)
        log(f"第 {run_count} 次執行")

        # 第 2 次開始加入 KD 值
        include_kd = run_count >= 2
        message = get_stock_data(include_kd=include_kd)
        if message:
            kd_tag = "（含KD）" if include_kd else ""
            header = f"【第 {run_count}/{total_runs} 次{kd_tag}｜已過 {elapsed} 分鐘】\n"
            send_line_message(header + message)
            log("LINE 發送成功")
        else:
            send_line_message(f"第 {run_count} 次：無法取得 {STOCK_NAME} 股價資料")
            log("無法取得股價")

        # 等 5 分鐘
        remaining = TOTAL - (time.time() - start)
        if remaining > INTERVAL:
            log(f"等待 5 分鐘後進行下一次...")
            time.sleep(INTERVAL)
        else:
            break

    log(f"測試結束，共執行 {run_count} 次")

if __name__ == "__main__":
    main()
