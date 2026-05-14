# Radar 前端入口
# 功能：Flask 服务器，渲染主页和订阅页

import os
import sys
import json
import re
from datetime import datetime, timedelta

# 添加 src 到路径，方便导入 db 等模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, redirect, url_for
from dotenv import load_dotenv
from db import get_connection

load_dotenv()

app = Flask(__name__, template_folder="templates", static_folder="static")

# 环境变量（前端暂时用不到，保持习惯）
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

# ============ 调试开关 ============
DEBUG_SHOW_ALL_CONTENTS = True


# ============ Jinja 过滤器 ============

def normalize_bullets(text):
    """把 Markdown 列表符号统一替换为 •"""
    if not text:
        return text
    lines = text.strip().split('\n')
    result = []
    for line in lines:
        line = line.strip()
        line = re.sub(r'^[\*\-]\s+', '• ', line)
        line = re.sub(r'^\d+\.\s+', '• ', line)
        result.append(line)
    return '\n'.join(result)


def relative_time(timestamp_str):
    """相对时间显示
    输入 'YYYY-MM-DD HH:MM:SS' 字符串
    输出：1 分钟内则"刚刚"，1 小时内则"X 分钟前"，
          24 小时内则"X 小时前"，昨天则"昨天 HH:MM"，更早则"M 月 D 日"
    """
    if not timestamp_str:
        return ""
    try:
        dt = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return timestamp_str

    now = datetime.now()
    delta = now - dt

    # 此时间函数在开发阶段相对粗糙，不做时区处理
    if delta.total_seconds() < 60:
        return "刚刚"
    elif delta.total_seconds() < 3600:
        return f"{int(delta.total_seconds() // 60)} 分钟前"
    elif delta.total_seconds() < 86400:
        return f"{int(delta.total_seconds() // 3600)} 小时前"
    elif delta.days == 1:
        return f"昨天 {dt.strftime('%H:%M')}"
    else:
        return f"{dt.month} 月 {dt.day} 日"


app.jinja_env.filters['normalize_bullets'] = normalize_bullets
app.jinja_env.filters['relative_time'] = relative_time


# ============ 数据查询 ============

def _get_active_subscriptions():
    """获取所有活跃订阅"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT sub_id, keyword, description FROM subscriptions WHERE is_active = 1 ORDER BY created_at;"
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def _get_subscription(sub_id):
    """获取指定订阅"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT sub_id, keyword, description FROM subscriptions WHERE sub_id = ? AND is_active = 1;",
        (sub_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def _get_latest_digest(sub_id):
    """获取指定订阅的最新 digest"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT digest_id, digest_date, trend_text, highlights_json, watchlist_text
        FROM daily_digests
        WHERE sub_id = ?
        ORDER BY digest_date DESC, digest_id DESC
        LIMIT 1;
        """,
        (sub_id,)
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    digest = dict(row)
    try:
        digest["highlights"] = json.loads(digest.get("highlights_json", "[]"))
    except (json.JSONDecodeError, TypeError):
        digest["highlights"] = []
    return digest


def _get_subscription_contents(sub_id):
    """获取订阅下的内容列表
    DEBUG_SHOW_ALL_CONTENTS=True: 显示该订阅全部内容
    DEBUG_SHOW_ALL_CONTENTS=False: 只显示昨日 score>=7 的内容
    """
    conn = get_connection()
    cursor = conn.cursor()

    if DEBUG_SHOW_ALL_CONTENTS:
        # 调试模式：显示全部内容（按抓取时间倒序）
        cursor.execute(
            """
            SELECT c.content_id, c.title, c.source, c.source_url,
                   c.one_line_summary, c.raw_content, c.fetched_at
            FROM contents c
            JOIN content_subscription_match m ON c.content_id = m.content_id
            WHERE m.sub_id = ?
            ORDER BY c.fetched_at DESC;
            """,
            (sub_id,)
        )
    else:
        # 生产模式：只显示昨日 score>=7 的内容
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        cursor.execute(
            """
            SELECT c.content_id, c.title, c.source, c.source_url,
                   c.one_line_summary, c.raw_content, c.fetched_at
            FROM contents c
            JOIN content_subscription_match m ON c.content_id = m.content_id
            WHERE m.sub_id = ? AND m.relevance_score >= 7
              AND c.fetched_at >= ? AND c.fetched_at <= ?
            ORDER BY c.fetched_at DESC;
            """,
            (sub_id, f"{yesterday} 00:00:00", f"{yesterday} 23:59:59")
        )

    rows = cursor.fetchall()
    conn.close()

    contents = []
    for row in rows:
        item = dict(row)
        # DEBUG 模式下，summary 为空时用 raw_content 前 60 字扶底
        if DEBUG_SHOW_ALL_CONTENTS and not item.get("one_line_summary"):
            raw = item.get("raw_content", "")
            if raw:
                item["display_summary"] = raw[:60] + "..." if len(raw) > 60 else raw
            else:
                item["display_summary"] = ""
        else:
            item["display_summary"] = item.get("one_line_summary", "")
        contents.append(item)

    return contents


# ============ 路由 ============

@app.route("/")
def index():
    """首页：重定向到第一个活跃订阅，或显示空状态"""
    subs = _get_active_subscriptions()
    if subs:
        first_sub = subs[0]
        return redirect(url_for("subscription_page", sub_id=first_sub["sub_id"]))
    return render_template("index.html", subscriptions=[], current_sub=None)


@app.route("/sub/<int:sub_id>")
def subscription_page(sub_id):
    """指定订阅页"""
    subs = _get_active_subscriptions()
    current_sub = _get_subscription(sub_id)
    digest = _get_latest_digest(sub_id) if current_sub else None
    contents = _get_subscription_contents(sub_id) if current_sub else []
    return render_template(
        "index.html",
        subscriptions=subs,
        current_sub=current_sub,
        sub_id=sub_id,
        digest=digest,
        contents=contents,
        debug_mode=DEBUG_SHOW_ALL_CONTENTS
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
