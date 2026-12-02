#!/usr/bin/env python3
"""
面板曝光数据上报机器人
每小时上报：各窗口曝光 + 总曝光
"""
import json
import urllib.request
import urllib.parse
import os
import time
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
    # Try to get from updates
    try:
        updates = api_call("getUpdates")
        for u in updates.get("result", []):
            msg = u.get("message") or u.get("channel_post") or {}
            chat = msg.get("chat", {})
            if chat.get("id"):
                cid = str(chat["id"])
                with open(CHAT_FILE, "w") as f:
                    f.write(cid)
                return cid
    except Exception as e:
        print(f"getUpdates error: {e}")
    return None

def load_desk():
    with open(DESK_FILE) as f:
        return json.load(f)

def build_report(desk):
    accounts = desk.get("accounts", [])
    totals = desk.get("totals", {})
    
    # Group by window (groups 0-19 = window1, 20-39 = window2, 40-59 = window3)
    windows = {1: [], 2: [], 3: []}
    for a in accounts:
        if a.get("vacant"):
            continue
        g = a.get("group", 0)
        if g < 20:
            win = 1
        elif g < 40:
            win = 2
        else:
            win = 3
        stats = a.get("stats") or {}
        windows[win].append({
            "label": a.get("label", ""),
            "handle": stats.get("handle", ""),
            "impressions": stats.get("impressions", 0) or 0,
            "posts": stats.get("posts", 0) or 0,
        })
    
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"📊 99999 曝光数据  {now}", ""]
    
    total_imp = 0
    total_posts = 0
    for win in [1, 2, 3]:
        items = windows[win]
        win_imp = sum(x["impressions"] for x in items)
        win_posts = sum(x["posts"] for x in items)
        total_imp += win_imp
        total_posts += win_posts
        lines.append(f"【{win}窗口】账号 {len(items)} 个")
        lines.append(f"  曝光: {win_imp}  帖子: {win_posts}")
        # top 5 by impressions
        top = sorted(items, key=lambda x: x["impressions"], reverse=True)[:5]
        for t in top:
            if t["impressions"] > 0:
                h = t["handle"] or t["label"]
                lines.append(f"    @{h}: {t['impressions']}")
        lines.append("")
    
    lines.append("━━━━━━━━━━━━")
    lines.append(f"📈 总曝光: {totals.get('impressions', total_imp)}")
    lines.append(f"📝 总帖子: {totals.get('posts', total_posts)}")
    lines.append(f"📅 统计日: {totals.get('day', '-')}")
    
    return "\n".join(lines)

def send_message(chat_id, text):
    api_call("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": ""})

def main():
    chat_id = get_chat_id()
    if not chat_id:
        print("No chat_id yet. Please send a message to the bot first.")
        return
    try:
        desk = load_desk()
        report = build_report(desk)
        send_message(chat_id, report)
        print(f"Report sent to {chat_id}")
    except Exception as e:
        print(f"Error: {e}")
        try:
            send_message(chat_id, f"⚠️ 上报失败: {e}")
        except:
            pass

if __name__ == "__main__":
    main()
