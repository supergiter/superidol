# 数据库检查工具
# 功能：列出所有表的名称、行数、字段结构，方便快速核对

from db import get_connection, DB_PATH
import os


def inspect_database():
    """检查数据库结构，输出所有表的详细信息"""
    # 先检查数据库文件是否存在
    if not os.path.exists(DB_PATH):
        print(f"数据库文件不存在: {DB_PATH}")
        return

    print(f"=" * 50)
    print(f"数据库路径: {DB_PATH}")
    print(f"文件大小: {os.path.getsize(DB_PATH)} bytes")
    print(f"=" * 50)

    conn = get_connection()
    cursor = conn.cursor()

    # 获取所有表名
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = [row["name"] for row in cursor.fetchall()]

    print(f"\n表总数: {len(tables)}")
    print(f"表名列表: {', '.join(tables)}")
    print()

    # 遍历每张表
    for table_name in tables:
        # 行数
        cursor.execute(f"SELECT COUNT(*) as cnt FROM {table_name};")
        row_count = cursor.fetchone()["cnt"]

        print(f"--- 表: {table_name} ({row_count} 行) ---")

        # 字段结构
        cursor.execute(f"PRAGMA table_info({table_name});")
        columns = cursor.fetchall()

        for col in columns:
            cid = col["cid"]
            name = col["name"]
            col_type = col["type"]
            notnull = "NOT NULL" if col["notnull"] else ""
            dflt = f"DEFAULT {col['dflt_value']}" if col["dflt_value"] else ""
            pk = "PRIMARY KEY" if col["pk"] else ""
            parts = [p for p in [col_type, notnull, dflt, pk] if p]
            print(f"  字段 {cid}: {name} ({' '.join(parts)})")

        print()

    # 获取所有索引
    cursor.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type='index' ORDER BY tbl_name, name;")
    indexes = cursor.fetchall()

    if indexes:
        print("--- 索引 ---")
        for idx in indexes:
            print(f"  {idx['name']} ON {idx['tbl_name']}")
        print()

    conn.close()
    print("检查完毕。")


if __name__ == "__main__":
    inspect_database()
