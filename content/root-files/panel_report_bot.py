#!/usr/bin/env python3
"""面板曝光数据上报 - 99999 单行格式（与老版本一致）"""
import json
import urllib.request
import urllib.parse
import os
from datetime import datetime

BOT_TOKEN = "9251519894:AAFGNgnaKnescEgky4R0x0UKeZxiJnWhphY"
DESK_FILE = "/var/lib/tuitegl/desk.json"
CHAT_FILE = "/var/lib/tuitegl/telegram_chat_id.txt"
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

def api_call(method, data=None):
    url = f"{API}/{method}"
    if data:
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())

def get_chat_id():
    if os.path.exists(CHAT_FILE):
        with open(CHAT_FILE) as f:
            cid = f.read().strip()
            if cid:
                return cid
    return None

def load_desk():
    with open(DESK_FILE) as f:
        return json.load(f)

def build_report(desk):
    accounts = desk.get("accounts", [])
    totals = desk.get("totals", {})
    today_day = totals.get("day", "")
    
    today_imp = 0
    total_imp = 0
    for a in accounts:
        if a.get("vacant"):
            continue
        stats = a.get("stats") or {}
        imp = stats.get("impressions", 0) or 0
        total_imp += imp
        day = stats.get("day", "")
        day_base = stats.get("dayBase", 0) or 0
        if day == today_day:
            today_imp += max(0, imp - day_base)
        else:
            today_imp += imp
    
    # 单行格式，与老版本一致
    return f"99999：今日 {today_imp:,} / 总 {total_imp:,}"

def send_message(chat_id, text):
    api_call("sendMessage", {"chat_id": chat_id, "text": text})

def main():
    chat_id = get_chat_id()
    if not chat_id:
        print("No chat_id")
        return
    try:
        desk = load_desk()
        report = build_report(desk)
        send_message(chat_id, report)
        print(f"Sent: {report}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
