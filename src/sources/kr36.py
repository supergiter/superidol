# 36氪 RSS 抓取模块
# 功能：抓取 36氪官方 RSS，返回标准化的 dict 列表
# 注意：'氪' 字易与'氯' 混淆，修改时请仔细核对

import feedparser
import requests
import html
import re
import sys
import os

# 引入通用工具
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import clean_html


def fetch_kr36():
    """
    抓取 36氪 RSS，返回标准化的内容列表

    Returns:
        list[dict]: 每个 dict 包含 source, source_url, title, raw_content, author, published_at
    """
    url = "https://36kr.com/feed"

    # 1. 发起请求，10 秒超时
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()

    # 2. 解析 RSS
    feed = feedparser.parse(resp.text)

    # 如果解析出错且没有任何 entries，抛出异常
    if feed.bozo and not feed.entries:
        raise Exception(f"RSS 解析失败: {feed.bozo_exception}")

    results = []
    for entry in feed.entries:
        # 标题：先解码 HTML 实体，再清洗 HTML 标签
        title_raw = html.unescape(entry.get("title", "")).strip()
        title = clean_html(title_raw)

        # 链接：直接取 link，不做处理
        link = entry.get("link", "")

        # 作者：可能缺失，清洗 HTML
        author = entry.get("author", None)
        if author:
            author = clean_html(author).strip()
            if not author:
                author = None

        # 发布时间：转换为 ISO 8601 格式（去掉时区）
        published_raw = entry.get("published", None)
        published_at = _normalize_time(published_raw)

        # 原始内容：优先用 summary，次之 description，清洗 HTML
        raw = entry.get("summary", entry.get("description", ""))
        raw_content = clean_html(raw)

        results.append({
            "source": "36氪",
            "source_url": link,
            "title": title,
            "raw_content": raw_content,
            "author": author,
            "published_at": published_at,
        })

    # 防御：确保 source 字段没被污染
    assert all(item['source'] == '36氪' for item in results), \
        "source field corrupted, expected '36氪'"

    return results


def _normalize_time(raw):
    """
    将 RSS 时间字符串转换为不带时区的 ISO 8601 格式

    例如："2026-05-14 14:45:15  +0800" -> "2026-05-14 14:45:15"
    """
    if not raw:
        return None

    raw = raw.strip()

    # 去掉末尾的时区标识，如 " +0800"，支持 "+0800" 或 "-0000"
    cleaned = re.sub(r"\s+[+-]\d{4}\s*$", "", raw)

    # 如果是 RFC 2822 格式（如 "Thu, 14 May 2026 14:45:15 +0800"）
    # 通常 feedparser 已经处理过，但为了兼容性也尝试解析
    if cleaned.startswith(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
        # 尝试提取日期部分，常见格式如 "Thu, 14 May 2026 14:45:15"
        match = re.search(r"\d{1,2}\s+\w+\s+\d{4}\s+\d{2}:\d{2}:\d{2}", cleaned)
        if match:
            try:
                from datetime import datetime
                dt = datetime.strptime(match.group(), "%d %b %Y %H:%M:%S")
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass

    return cleaned if cleaned else None
