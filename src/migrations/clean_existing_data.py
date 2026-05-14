"""
一次性数据清洗：修复'36氯'→'36氪'笔误 + 用 clean_html 重新清洗 title 和 raw_content。
执行时间：2026-05-15，对应 fix commit: <hash>
"""

import sys
import os
import shutil
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import clean_html

import sqlite3

DB_PATH = r"D:\radar\data\radar.db"


def backup_db():
    """备份数据库"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"D:\\radar\\data\\radar.db.backup_{timestamp}"
    shutil.copy2(DB_PATH, backup_path)
    return backup_path


def get_stats(cursor):
    """获取当前统计"""
    cursor.execute("SELECT COUNT(*) FROM contents WHERE source = '36氯';")
    chloro_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM contents WHERE source = '36氪';")
    correct_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM contents WHERE raw_content LIKE '%<%';")
    html_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM daily_digests WHERE highlights_json LIKE '%36氯%';")
    digest_chloro = cursor.fetchone()[0]

    return {
        "chloro_contents": chloro_count,
        "correct_contents": correct_count,
        "html_contents": html_count,
        "chloro_digests": digest_chloro,
    }


def main():
    print("=" * 60)
    print("Radar 数据清洗脚本")
    print("修复内容：'36氯' → '36氪' + HTML 标签清洗")
    print("=" * 60)

    # 1. 备份
    print("\n[1/4] 备份数据库...")
    backup_path = backup_db()
    backup_size = os.path.getsize(backup_path)
    print(f"备份完成: {backup_path}")
    print(f"备份大小: {backup_size:,} bytes")

    # 2. 统计清洗前
    print("\n[2/4] 清洗前统计:")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    before = get_stats(cursor)
    print(f"  contents.source='36氯': {before['chloro_contents']} 条")
    print(f"  contents.source='36氪': {before['correct_contents']} 条")
    print(f"  contents.raw_content 含 '<': {before['html_contents']} 条")
    print(f"  daily_digests.highlights_json 含 '36氯': {before['chloro_digests']} 条")

    # 3. 用户确认
    ans = input("\n继续执行清洗？(y/n): ").strip().lower()
    if ans != 'y':
        print("已取消，未做任何修改。")
        conn.close()
        return

    # 4. 事务清洗
    print("\n[3/4] 开始清洗（事务中）...")
    cleaned_contents = 0
    cleaned_digests = 0

    try:
        # 4a. 批量修复 source
        cursor.execute("UPDATE contents SET source = '36氪' WHERE source = '36氯';")
        source_fixed = cursor.rowcount
        print(f"  修复 source 字段: {source_fixed} 条")

        # 4b. 逐条清洗 contents.title 和 raw_content
        cursor.execute("SELECT content_id, title, raw_content FROM contents;")
        rows = cursor.fetchall()
        for cid, old_title, old_raw in rows:
            new_title = clean_html(old_title) if old_title else old_title
            new_raw = clean_html(old_raw) if old_raw else old_raw
            if new_title != old_title or new_raw != old_raw:
                cursor.execute(
                    "UPDATE contents SET title = ?, raw_content = ? WHERE content_id = ?;",
                    (new_title, new_raw, cid)
                )
                cleaned_contents += 1
        print(f"  清洗 contents title/raw_content: {cleaned_contents} 条")

        # 4c. 清洗 daily_digests.highlights_json
        cursor.execute("SELECT digest_id, highlights_json FROM daily_digests;")
        for digest_id, hj_str in cursor.fetchall():
            if not hj_str:
                continue
            try:
                highlights = json.loads(hj_str)
            except json.JSONDecodeError:
                continue

            modified = False
            for h in highlights:
                # 修复 source
                if h.get("source") == "36氯":
                    h["source"] = "36氪"
                    modified = True
                # 清洗 title
                old_h_title = h.get("title", "")
                new_h_title = clean_html(old_h_title)
                if new_h_title != old_h_title:
                    h["title"] = new_h_title
                    modified = True

            if modified:
                new_hj = json.dumps(highlights, ensure_ascii=False)
                cursor.execute(
                    "UPDATE daily_digests SET highlights_json = ? WHERE digest_id = ?;",
                    (new_hj, digest_id)
                )
                cleaned_digests += 1
        print(f"  清洗 daily_digests highlights: {cleaned_digests} 条")

        conn.commit()
        print("\n✅ 事务提交成功")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ 清洗失败，已回滚: {e}")
        raise

    # 5. 统计清洗后
    print("\n[4/4] 清洗后统计:")
    after = get_stats(cursor)
    print(f"  contents.source='36氪': {after['correct_contents']} 条")
    print(f"  contents.source='36氯': {after['chloro_contents']} 条 (应为 0)")
    print(f"  contents.raw_content 含 '<': {after['html_contents']} 条")
    print(f"  daily_digests.highlights_json 含 '36氯': {after['chloro_digests']} 条 (应为 0)")

    conn.close()
    print("\n" + "=" * 60)
    print("清洗完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
