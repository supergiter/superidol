
"""步骤 1：为 daily_digests 新增 3 个字段"""
import sqlite3
conn = sqlite3.connect("D:/radar/data/radar.db")
cur = conn.cursor()

# 新字段
cols = [
    ("core_progress_json", "TEXT"),
    ("tech_thread_text", "TEXT"),
    ("further_reading_json", "TEXT"),
]

for name, typ in cols:
    try:
        cur.execute(f"ALTER TABLE daily_digests ADD COLUMN {name} {typ}")
        print(f"✅ ADD COLUMN {name} {typ}")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print(f"⚠️  {name} already exists, skipped")
        else:
            print(f"❌ {name} failed: {e}")

conn.commit()

# 验证
print()
print("=== daily_digests 表结构 ===")
for row in cur.execute("PRAGMA table_info(daily_digests)"):
    print(f"  {row[1]:25s} {row[2]:8s}  nullable={not row[3]}  default={row[4]}")

conn.close()
