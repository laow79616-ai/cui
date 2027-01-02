#!/usr/bin/env python3
"""Local report-stats endpoint for central aggregator"""
import json, datetime  # gb210-rollover-fix
from http.server import HTTPServer, BaseHTTPRequestHandler

DESK_FILE = "/var/lib/tuitegl/desk.json"

def get_stats():
    with open(DESK_FILE) as f:
        desk = json.load(f)
    accounts = desk.get("accounts", [])
    totals = desk.get("totals", {})
    today_day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d")
    
    windows = {1: {"accounts": 0, "online": 0}, 2: {"accounts": 0, "online": 0}, 3: {"accounts": 0, "online": 0}}
    total_accounts = 0
    online = 0
    today_imp = 0
    total_imp = 0
    today_posts = 0
    total_posts = 0
    
    for a in accounts:
        if a.get("vacant"):
            continue
        total_accounts += 1
        g = a.get("group", 0)
        win = 1 if g < 20 else (2 if g < 40 else 3)
        windows[win]["accounts"] += 1
        if a.get("status") == "online" or a.get("sessionAt"):
            online += 1
            windows[win]["online"] += 1
        stats = a.get("stats") or {}
        imp = stats.get("impressions", 0) or 0
        posts = stats.get("posts", 0) or 0
        total_imp += imp
        total_posts += posts
        day = stats.get("day", "")
        raw_base = stats.get("dayBase")
        if day == today_day and isinstance(imp, (int, float)) and isinstance(raw_base, (int, float)):
            today_imp += max(0, imp - raw_base)
        # today posts: if day matches and posts > 0, rough estimate
        if day == today_day and posts > 0:
            today_posts += posts  # simplified
    
    return {
        "name": "99999",
        "windows": 3,
        "accounts": total_accounts,
        "online": online,
        "today_posts": today_posts,
        "today_impressions": today_imp,
        "total_impressions": total_imp,
        "total_posts": total_posts,
        "day": today_day,
        "window_detail": windows
    }

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/report-stats" or self.path == "/api/report-stats":
            try:
                data = get_stats()
                body = json.dumps(data, ensure_ascii=False).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", len(body))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404)
            self.end_headers()
    def log_message(self, format, *args):
        pass

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 3101), Handler)
    print("report-stats on 127.0.0.1:3101")
    server.serve_forever()
