# 每日汇总生成模块
# 功能：对指定订阅生成"昨天"的每日汇总

import sys
import os
import json
import logging
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db import get_connection
from ai import generate_daily_digest as ai_generate_daily_digest

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("digest")
if not logger.handlers:
    fh = logging.FileHandler(os.path.join(LOG_DIR, "digest.log"), encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(fh)
    logger.setLevel(logging.INFO)


def _get_weekday_cn(dt):
    """返回中文星期几"""
    weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    return weekdays[dt.weekday()]


def _get_yesterday_range():
    """获取昨天 00:00:00 到 23:59:59 的时间范围"""
    yesterday = datetime.now() - timedelta(days=1)
    date_str = yesterday.strftime("%Y-%m-%d")
    return f"{date_str} 00:00:00", f"{date_str} 23:59:59", date_str


def _get_today_range():
    """获取今天 00:00:00 到 23:59:59 的时间范围（仅供测试用）"""
    today = datetime.now()
    date_str = today.strftime("%Y-%m-%d")
    return f"{date_str} 00:00:00", f"{date_str} 23:59:59", date_str


def _query_high_relevance_contents(cursor, sub_id, start, end):
    """查询指定日期范围内 score>=7 的内容，按 fetched_at 排序"""
    cursor.execute("""
        SELECT c.title, c.source, c.one_line_summary, c.source_url, c.fetched_at
        FROM contents c
        JOIN content_subscription_match m ON c.content_id = m.content_id
        WHERE m.sub_id = ? AND m.relevance_score >= 7
          AND c.fetched_at >= ? AND c.fetched_at <= ?
        ORDER BY c.fetched_at DESC;
    """, (sub_id, start, end))
    return [dict(row) for row in cursor.fetchall()]


def _build_highlights_json(contents):
    """从真实内容构造 highlights_json，包含 source_url 以便前端跳转"""
    highlights = []
    for c in contents:
        highlights.append({
            "title": c.get("title", ""),
            "source": c.get("source", ""),
            "summary": c.get("one_line_summary") or "",
            "source_url": c.get("source_url", "")
        })
    return json.dumps(highlights, ensure_ascii=False)


def generate_yesterday_digest(sub_id):
    """
    生成昨天的每日汇总

    Args:
        sub_id: 订阅 ID

    Returns:
        dict: 执行结果摘要
    """
    conn = get_connection()
    cursor = conn.cursor()

    # 获取订阅信息
    cursor.execute("SELECT * FROM subscriptions WHERE sub_id = ?;", (sub_id,))
    row = cursor.fetchone()
    if not row:
        logger.warning(f"订阅 {sub_id} 不存在")
        conn.close()
        return {"error": f"subscription {sub_id} not found"}

    sub = dict(row)
    now = datetime.now()
    yesterday_dt = now - timedelta(days=1)
    today_str = now.strftime("%Y-%m-%d")
    yesterday_str = yesterday_dt.strftime("%Y-%m-%d")
    weekday_str = _get_weekday_cn(now)

    start, end, date_str = _get_yesterday_range()
    logger.info(f"生成 {date_str} 的 digest，订阅: {sub['keyword']}")

    # 查询高分内容（按 fetched_at）
    contents = _query_high_relevance_contents(cursor, sub_id, start, end)
    logger.info(f"高分内容数: {len(contents)}")

    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    if not contents:
        # 空数据：不调 LLM，直接写入空值
        core_progress_json = "[]"
        tech_thread_text = ""
        further_reading_json = "[]"
        logger.info("无高分内容，跳过 LLM")
    else:
        # 调 AI 生成新结构 digest
        ai_result = ai_generate_daily_digest(sub, contents, today_str, yesterday_str, weekday_str)
        core_progress_json = json.dumps(ai_result["core_progress"], ensure_ascii=False)
        tech_thread_text = ai_result["tech_thread"]
        further_reading_json = json.dumps(ai_result["further_reading"], ensure_ascii=False)
        logger.info("AI digest 生成完成")

    # 写入数据库：新字段写入新列，旧列留 NULL
    cursor.execute("""
        INSERT OR REPLACE INTO daily_digests
        (sub_id, digest_date, trend_text, highlights_json, watchlist_text,
         core_progress_json, tech_thread_text, further_reading_json, generated_at)
        VALUES (?, ?, NULL, NULL, NULL, ?, ?, ?, ?);
    """, (sub_id, date_str, core_progress_json, tech_thread_text, further_reading_json, now_str))
    conn.commit()

    digest_id = cursor.lastrowid
    conn.close()

    logger.info(f"digest {digest_id} 已写入")
    return {
        "digest_id": digest_id,
        "date": date_str,
        "empty": len(contents) == 0,
        "content_count": len(contents),
    }


def generate_today_digest_for_test(sub_id):
    """
    测试用：生成今天的 digest（查今天数据）
    注意：仅用于测试，正式生成请用 generate_yesterday_digest
    关键点：测试函数查的是今天数据，所以 prompt 里 "昨天"应该对应数据的实际日期
    即 today 和 yesterday 参数都用今天，确保 LLM 看到的日期与数据一致
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM subscriptions WHERE sub_id = ?;", (sub_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return {"error": f"subscription {sub_id} not found"}

    sub = dict(row)
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    # 测试函数查的是今天数据，但 prompt 里 "昨天"应该对应数据的实际日期（即今天）
    yesterday_str = today_str
    weekday_str = _get_weekday_cn(now)

    start, end, date_str = _get_today_range()
    logger.info(f"[测试] 生成 {date_str} 的 digest，订阅: {sub['keyword']}")

    contents = _query_high_relevance_contents(cursor, sub_id, start, end)
    logger.info(f"[测试] 高分内容数: {len(contents)}")

    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    if not contents:
        core_progress_json = "[]"
        tech_thread_text = ""
        further_reading_json = "[]"
        logger.info("[测试] 无高分内容，跳过 LLM")
    else:
        ai_result = ai_generate_daily_digest(sub, contents, today_str, yesterday_str, weekday_str)
        core_progress_json = json.dumps(ai_result["core_progress"], ensure_ascii=False)
        tech_thread_text = ai_result["tech_thread"]
        further_reading_json = json.dumps(ai_result["further_reading"], ensure_ascii=False)
        logger.info("[测试] AI digest 生成完成")

    cursor.execute("""
        INSERT OR REPLACE INTO daily_digests
        (sub_id, digest_date, trend_text, highlights_json, watchlist_text,
         core_progress_json, tech_thread_text, further_reading_json, generated_at)
        VALUES (?, ?, NULL, NULL, NULL, ?, ?, ?, ?);
    """, (sub_id, date_str, core_progress_json, tech_thread_text, further_reading_json, now_str))
    conn.commit()

    digest_id = cursor.lastrowid
    conn.close()

    logger.info(f"[测试] digest {digest_id} 已写入")
    return {
        "digest_id": digest_id,
        "date": date_str,
        "empty": len(contents) == 0,
        "content_count": len(contents),
    }


if __name__ == "__main__":
    # 默认生成昨天的汇总
    result = generate_yesterday_digest(2)
    print(result)
