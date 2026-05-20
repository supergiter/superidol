# Radar 前端入口
# 功能：Flask 服务器，渲染主页和订阅页

import os
import sys
import json
import re
from datetime import datetime, timedelta

# 添加 src 到路径，方便导入 db 等模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, redirect, url_for, request, jsonify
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
    """获取指定订阅的最新 digest
    从 daily_digests 表读取趋势、亮点、进度、技术线索、延伸阅读等字段，
    做 JSON 解析和 None 安全处理，返回模板可直接用的 dict。
    """
    conn = get_connection()
    cursor = conn.cursor()
    # 新增 core_progress_json / tech_thread_text / further_reading_json 三个字段
    cursor.execute(
        """
        SELECT digest_id, digest_date,
               trend_text, highlights_json, watchlist_text,
               core_progress_json, tech_thread_text, further_reading_json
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

    # highlights: 保留原逻辑，JSON 解析
    try:
        digest["highlights"] = json.loads(digest.get("highlights_json", "[]"))
    except (json.JSONDecodeError, TypeError):
        digest["highlights"] = []

    # trend_text / watchlist_text: None 时给空字符串
    digest["trend_text"] = digest.get("trend_text") or ""
    digest["watchlist_text"] = digest.get("watchlist_text") or ""

    # core_progress: JSON 解析，None 时给空列表
    cp_raw = digest.get("core_progress_json")
    if cp_raw is None:
        digest["core_progress"] = []
    else:
        try:
            digest["core_progress"] = json.loads(cp_raw)
        except (json.JSONDecodeError, TypeError):
            digest["core_progress"] = []

    # tech_thread: 纯文本，None 时给空字符串
    digest["tech_thread"] = digest.get("tech_thread_text") or ""

    # further_reading: JSON 解析，None 时给空列表
    fr_raw = digest.get("further_reading_json")
    if fr_raw is None:
        digest["further_reading"] = []
    else:
        try:
            digest["further_reading"] = json.loads(fr_raw)
        except (json.JSONDecodeError, TypeError):
            digest["further_reading"] = []

    # has_new_structure: 新 digest 才有 core_progress_json 字段
    digest["has_new_structure"] = digest.get("core_progress_json") is not None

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

def _get_today_events(sub_id):
    """获取指定订阅当前的事件列表(is_current=1)
    按 importance_score DESC, event_id ASC 排序
    JSON 字段已解析为 list
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT event_id, event_name, key_points_json, tags_json,
               source_content_ids, cluster_reason, event_date,
               importance_score, generated_at
        FROM events
        WHERE sub_id = ? AND is_current = 1
        ORDER BY importance_score DESC, event_id ASC;
    """, (sub_id,))
    rows = cursor.fetchall()
    conn.close()

    events = []
    for row in rows:
        e = dict(row)
        try:
            e["key_points"] = json.loads(e.get("key_points_json", "[]") or "[]")
        except (json.JSONDecodeError, TypeError):
            e["key_points"] = []
        try:
            e["tags"] = json.loads(e.get("tags_json", "[]") or "[]")
        except (json.JSONDecodeError, TypeError):
            e["tags"] = []
        try:
            e["source_content_ids"] = json.loads(e.get("source_content_ids", "[]") or "[]")
        except (json.JSONDecodeError, TypeError):
            e["source_content_ids"] = []
        events.append(e)
    return events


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
    events = _get_today_events(sub_id) if current_sub else []
    return render_template(
        "index.html",
        subscriptions=subs,
        current_sub=current_sub,
        sub_id=sub_id,
        digest=digest,
        contents=contents,
        events=events,
        debug_mode=DEBUG_SHOW_ALL_CONTENTS
    )

@app.route("/api/subscriptions", methods=["POST"])
def create_subscription():
    """创建新订阅
    接收 JSON: {"keyword": "...", "description": "..."}
    校验 keyword 非空且 ≤30 字符，description ≤200 字符
    成功后返回 201 + {"status": "ok", "sub_id": ...}
    """
    # 解析 JSON 请求体
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"status": "error", "message": "请求格式错误"}), 400

    # keyword 校验
    keyword = data.get("keyword", "").strip()
    if not keyword:
        return jsonify({"status": "error", "message": "关键词不能为空"}), 400
    if len(keyword) > 30:
        return jsonify({"status": "error", "message": "关键词最长 30 个字符"}), 400

    # description 校验（允许为空）
    description = data.get("description", "").strip()
    if len(description) > 200:
        return jsonify({"status": "error", "message": "描述最长 200 个字符"}), 400

    # 写入数据库
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO subscriptions (keyword, description, is_active, created_at) VALUES (?, ?, 1, datetime('now', 'localtime'));",
                (keyword, description)
            )
            new_id = cursor.lastrowid
        return jsonify({"status": "ok", "sub_id": new_id}), 201
    except Exception as e:
        # 数据库写入失败：记日志并返回 500
        import traceback
        print(f"[create_subscription] DB write error: {e}")
        traceback.print_exc()
        return jsonify({"status": "error", "message": "服务器错误"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
