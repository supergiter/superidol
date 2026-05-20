# 事件聚类生成模块
# 功能: 对指定订阅生成"昨天"的事件卡片列表
import sys
import os
import json
import logging
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db import get_connection
from ai import generate_events as ai_generate_events
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logger = logging.getLogger("events")
if not logger.handlers:
    fh = logging.FileHandler(os.path.join(LOG_DIR, "events.log"), encoding="utf-8")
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
def _query_high_relevance_contents(cursor, sub_id, start, end):
    """查询指定日期范围内 score>=7 的内容
    注意: 必须返回 content_id (events 表的 source_content_ids 需要)
    """
    cursor.execute("""
        SELECT c.content_id, c.source, c.title, c.one_line_summary,
               c.source_url, c.fetched_at, m.relevance_score
        FROM contents c
        JOIN content_subscription_match m ON c.content_id = m.content_id
        WHERE m.sub_id = ? AND m.relevance_score >= 7
          AND c.fetched_at >= ? AND c.fetched_at <= ?
        ORDER BY m.relevance_score DESC, c.fetched_at DESC;
    """, (sub_id, start, end))
    return [dict(row) for row in cursor.fetchall()]
def _deactivate_old_events(cursor, sub_id):
    """把指定订阅下所有 events 设为 is_current=0"""
    cursor.execute("""
        UPDATE events SET is_current = 0 WHERE sub_id = ?;
    """, (sub_id,))
    return cursor.rowcount
def _insert_event(cursor, sub_id, event, event_date, generated_at):
    """插入单个事件到 events 表"""
    cursor.execute("""
        INSERT INTO events
        (sub_id, event_name, key_points_json, tags_json, source_content_ids,
         cluster_reason, event_date, importance_score, generated_at, is_current)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1);
    """, (
        sub_id,
        event.get("event_name", ""),
        json.dumps(event.get("key_points", []), ensure_ascii=False),
        json.dumps(event.get("tags", []), ensure_ascii=False),
        json.dumps(event.get("source_content_ids", []), ensure_ascii=False),
        event.get("cluster_reason", ""),
        event_date,
        event.get("importance_score", 0),
        generated_at,
    ))
    return cursor.lastrowid
def generate_yesterday_events(sub_id):
    """对指定订阅生成昨天的事件卡片
    流程:
    1. 取订阅信息
    2. 查询昨天 score>=7 的内容
    3. 调 generate_events
    4. 事务: deactivate 旧 events + insert 新 events
    5. 返回执行结果
    """
    conn = get_connection()
    cursor = conn.cursor()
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
    logger.info(f"生成 {date_str} 的 events, 订阅: {sub['keyword']}")
    contents = _query_high_relevance_contents(cursor, sub_id, start, end)
    logger.info(f"高分内容数: {len(contents)}")
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    if not contents:
        logger.info("无高分内容, 跳过 LLM, 仅 deactivate 旧 events")
        try:
            deactivated = _deactivate_old_events(cursor, sub_id)
            conn.commit()
            logger.info(f"deactivate {deactivated} 条旧 events")
            conn.close()
            return {
                "sub_id": sub_id,
                "date": date_str,
                "empty": True,
                "content_count": 0,
                "events_generated": 0,
                "events_deactivated": deactivated,
            }
        except Exception as e:
            conn.rollback()
            conn.close()
            logger.error(f"deactivate 失败: {e}")
            return {"error": str(e)}
    # 调 LLM 生成事件
    try:
        events = ai_generate_events(sub, contents, today_str, yesterday_str, weekday_str)
        logger.info(f"LLM 返回事件数: {len(events)}")
    except Exception as e:
        logger.error(f"generate_events 调用失败: {e}")
        conn.close()
        return {"error": str(e)}
    if not events:
        logger.warning("LLM 返回空事件列表, 仅 deactivate 旧 events")
        try:
            deactivated = _deactivate_old_events(cursor, sub_id)
            conn.commit()
            conn.close()
            return {
                "sub_id": sub_id,
                "date": date_str,
                "empty": False,
                "content_count": len(contents),
                "events_generated": 0,
                "events_deactivated": deactivated,
            }
        except Exception as e:
            conn.rollback()
            conn.close()
            logger.error(f"deactivate 失败: {e}")
            return {"error": str(e)}
    # 事务: deactivate + insert
    try:
        deactivated = _deactivate_old_events(cursor, sub_id)
        logger.info(f"deactivate {deactivated} 条旧 events")
        inserted_ids = []
        for event in events:
            event_id = _insert_event(cursor, sub_id, event, date_str, now_str)
            inserted_ids.append(event_id)
        conn.commit()
        logger.info(f"insert {len(inserted_ids)} 条新 events: {inserted_ids}")
        conn.close()
        return {
            "sub_id": sub_id,
            "date": date_str,
            "empty": False,
            "content_count": len(contents),
            "events_generated": len(inserted_ids),
            "events_deactivated": deactivated,
            "event_ids": inserted_ids,
        }
    except Exception as e:
        conn.rollback()
        conn.close()
        logger.error(f"事务失败, 已回滚: {e}")
        return {"error": str(e)}
def run_all_subscriptions():
    """对所有活跃订阅生成事件"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT sub_id FROM subscriptions WHERE is_active = 1;")
    sub_ids = [row["sub_id"] for row in cursor.fetchall()]
    conn.close()
    logger.info(f"对 {len(sub_ids)} 个活跃订阅生成事件")
    results = []
    for sub_id in sub_ids:
        result = generate_yesterday_events(sub_id)
        results.append(result)
    return results
if __name__ == "__main__":
    results = run_all_subscriptions()
    print("\n=== Events 生成结果 ===")
    for r in results:
        print(r)
