
import sys
import os
import logging
from datetime import datetime

# 确保可以导入 src 下的模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from db import get_connection
from sources.kr36 import fetch_kr36
from sources.arxiv import fetch_arxiv

# ===== 日志配置 =====
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    filename=os.path.join(LOG_DIR, "fetch.log"),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    encoding="utf-8"
)
logger = logging.getLogger("fetch")

# ===== 源列表（future-proof：后续加源只需 append） =====
SOURCES = [
    ("kr36", fetch_kr36),
    ("arxiv", fetch_arxiv),
]


def run_fetch():
    """
    运行所有信息源的抓取，去重后存入数据库

    Returns:
        dict: 每个源的执行摘要，格式如：
        {
            'kr36': {'fetched': 30, 'inserted': 28, 'skipped': 2, 'errors': []}
        }
    """
    conn = get_connection()
    cursor = conn.cursor()
    summary = {}

    for name, fetch_func in SOURCES:
        logger.info(f"开始抓取源: {name}")

        try:
            # 调用单个源的抓取函数
            items = fetch_func()
            fetched = len(items)
            inserted = 0
            skipped = 0

            # 逐条存入数据库，按 source_url 去重
            for item in items:
                cursor.execute(
                    """
                    INSERT OR IGNORE INTO contents
                    (source, source_url, title, raw_content, author, published_at, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["source"],
                        item["source_url"],
                        item["title"],
                        item["raw_content"],
                        item["author"],
                        item["published_at"],
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                if cursor.rowcount > 0:
                    inserted += 1
                else:
                    skipped += 1

            conn.commit()

            summary[name] = {
                "fetched": fetched,
                "inserted": inserted,
                "skipped": skipped,
                "errors": [],
            }
            logger.info(
                f"源 {name} 完成: fetched={fetched}, inserted={inserted}, skipped={skipped}"
            )

        except Exception as e:
            error_msg = str(e)
            logger.error(f"源 {name} 抓取失败: {error_msg}")
            summary[name] = {
                "fetched": 0,
                "inserted": 0,
                "skipped": 0,
                "errors": [error_msg],
            }

    conn.close()
    return summary


if __name__ == "__main__":
    result = run_fetch()
    print("\n=== 抓取摘要 ===")
    for name, data in result.items():
        print(
            f"{name}: fetched={data['fetched']}, inserted={data['inserted']}, "
            f"skipped={data['skipped']}, errors={data['errors']}"
        )
