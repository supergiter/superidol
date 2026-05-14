# 数据库初始化脚本
# 功能：按文档 1.6 节数据模型创建四张表，支持幂等执行

import sqlite3
import os

# 数据库文件路径
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "radar.db")


def get_connection():
    """获取数据库连接，自动启用外键约束"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    # 让查询结果可以通过字段名访问
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库：创建所有表和索引（如果不存在）
    多次运行不会报错，已有表则跳过"""
    # 确保 data 目录存在
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    conn = get_connection()
    cursor = conn.cursor()

    # === 表 1：subscriptions （订阅） ===
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subscriptions (
            sub_id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT NOT NULL,
            description TEXT,
            created_at TEXT,
            is_active INTEGER DEFAULT 1
        );
    """)

    # === 表 2：contents （抓取的原始内容） ===
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contents (
            content_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            source_url TEXT NOT NULL UNIQUE,
            title TEXT,
            raw_content TEXT,
            one_line_summary TEXT,
            author TEXT,
            published_at TEXT,
            fetched_at TEXT
        );
    """
    )
    # === 表 3：content_subscription_match （相关性匹配结果） ===
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS content_subscription_match (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content_id INTEGER NOT NULL,
            sub_id INTEGER NOT NULL,
            relevance_score INTEGER NOT NULL CHECK(relevance_score >= 0 AND relevance_score <= 10),
            reason TEXT DEFAULT NULL,
            matched_at TEXT,
            FOREIGN KEY (content_id) REFERENCES contents(content_id) ON DELETE CASCADE,
            FOREIGN KEY (sub_id) REFERENCES subscriptions(sub_id) ON DELETE CASCADE,
            UNIQUE(content_id, sub_id)
        );
    """)

    # === 表 4：daily_digests （每日汇总） ===
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_digests (
            digest_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sub_id INTEGER NOT NULL,
            digest_date TEXT NOT NULL,
            trend_text TEXT,
            highlights_json TEXT,
            watchlist_text TEXT,
            generated_at TEXT,
            FOREIGN KEY (sub_id) REFERENCES subscriptions(sub_id) ON DELETE CASCADE,
            UNIQUE(sub_id, digest_date)
        );
    """)

    # === 索引创建 ===
    # 订阅表：按激活状态查询
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_subscriptions_is_active
        ON subscriptions(is_active);
    """)

    # 内容表：按 URL 去重、按抓取时间排序
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_contents_source_url
        ON contents(source_url);
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_contents_fetched_at
        ON contents(fetched_at);
    """)

    # 匹配表：按订阅 + 相关度查询
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_match_sub_score
        ON content_subscription_match(sub_id, relevance_score);
    """)

    # 汇总表：按订阅 + 日期查询
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_digest_sub_date
        ON daily_digests(sub_id, digest_date);
    """)

    conn.commit()
    conn.close()
    print(f"数据库初始化完成: {DB_PATH}")


if __name__ == "__main__":
    init_db()
