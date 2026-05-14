# AI 处理流水线
# 功能：对新内容执行粗筛→LLM 相关度评分→高相关内容生成摘要

import sys
import os
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db import get_connection
from prefilter import is_potentially_relevant
from ai import judge_relevance, generate_summary

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# 单独配置 pipeline 日志
pipeline_logger = logging.getLogger("pipeline")
pipeline_logger.setLevel(logging.INFO)
if not pipeline_logger.handlers:
    fh = logging.FileHandler(os.path.join(LOG_DIR, "pipeline.log"), encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    pipeline_logger.addHandler(fh)


def run_pipeline():
    """
    运行完整的 AI 处理流水线

    Returns:
        dict: 统计摘要
    """
    conn = get_connection()
    cursor = conn.cursor()

    stats = {
        "total_pairs": 0,
        "prefilter_passed": 0,
        "llm_scored": 0,
        "high_relevance": 0,
        "summaries_generated": 0,
        "errors": [],
    }

    # a. 取出所有激活订阅
    cursor.execute("SELECT * FROM subscriptions WHERE is_active = 1;")
    subscriptions = [dict(row) for row in cursor.fetchall()]
    pipeline_logger.info(f"活跃订阅数: {len(subscriptions)}")

    if not subscriptions:
        pipeline_logger.warning("没有活跃订阅，流水线空返回")
        conn.close()
        return stats

    # b. 取出尚未被任何订阅处理过的新内容
    cursor.execute("""
        SELECT * FROM contents
        WHERE content_id NOT IN (
            SELECT DISTINCT content_id FROM content_subscription_match
        );
    """)
    new_contents = [dict(row) for row in cursor.fetchall()]
    pipeline_logger.info(f"新内容数: {len(new_contents)}")

    if not new_contents:
        pipeline_logger.info("没有新内容需要处理")
        conn.close()
        return stats

    # c. 对每个 (content, subscription) 组合处理
    total_pairs = len(new_contents) * len(subscriptions)
    stats["total_pairs"] = total_pairs
    pipeline_logger.info(f"总待处理对数: {total_pairs}")

    for content in new_contents:
        for sub in subscriptions:
            content_id = content["content_id"]
            sub_id = sub["sub_id"]
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            try:
                # i. 粗筛
                passed = is_potentially_relevant(content, sub)

                if not passed:
                    # 粗筛未通过：写入 score=0，避免下次重复处理
                    cursor.execute("""
                        INSERT INTO content_subscription_match
                        (content_id, sub_id, relevance_score, reason, matched_at)
                        VALUES (?, ?, ?, ?, ?);
                    """, (content_id, sub_id, 0, "filtered_by_prefilter", now_str))
                    conn.commit()
                    pipeline_logger.debug(f"粗筛过滤: content_id={content_id}, sub_id={sub_id}")
                    continue

                stats["prefilter_passed"] += 1

                # ii. LLM 相关度评分
                result = judge_relevance(content, sub)
                score = result["score"]
                reason = result["reason"]
                stats["llm_scored"] += 1

                if score >= 7:
                    stats["high_relevance"] += 1

                    # iii. 生成摘要（只对高相关内容）
                    summary = generate_summary(content)
                    if summary:
                        stats["summaries_generated"] += 1
                        # 回填到 contents 表
                        cursor.execute("""
                            UPDATE contents SET one_line_summary = ? WHERE content_id = ?;
                        """, (summary, content_id))

                # iv. 写入 match 记录
                cursor.execute("""
                    INSERT INTO content_subscription_match
                    (content_id, sub_id, relevance_score, reason, matched_at)
                    VALUES (?, ?, ?, ?, ?);
                """, (content_id, sub_id, score, reason, now_str))
                conn.commit()

            except Exception as e:
                error_msg = f"content_id={content_id}, sub_id={sub_id}: {type(e).__name__}: {e}"
                pipeline_logger.error(f"处理失败: {error_msg}")
                stats["errors"].append(error_msg)
                # 尝试写入失败记录，避免下次重试
                try:
                    cursor.execute("""
                        INSERT INTO content_subscription_match
                        (content_id, sub_id, relevance_score, reason, matched_at)
                        VALUES (?, ?, ?, ?, ?);
                    """, (content_id, sub_id, 0, f"llm_error: {type(e).__name__}: {e}", now_str))
                    conn.commit()
                except Exception:
                    pass

    conn.close()
    pipeline_logger.info(
        f"流水线完成: total_pairs={stats['total_pairs']}, "
        f"prefilter_passed={stats['prefilter_passed']}, "
        f"llm_scored={stats['llm_scored']}, "
        f"high_relevance={stats['high_relevance']}, "
        f"summaries_generated={stats['summaries_generated']}, "
        f"errors={len(stats['errors'])}"
    )
    return stats


if __name__ == "__main__":
    result = run_pipeline()
    print("\n=== Pipeline 结果 ===")
    for k, v in result.items():
        print(f"{k}: {v}")
