
import feedparser
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import sys
import os
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import clean_html

CHINA_TZ = timezone(timedelta(hours=8))


def _create_session():
    """创建带重试机制的 requests Session，处理 arXiv SSL 握手不稳定问题"""
    session = requests.Session()
    retry = Retry(
        total=5,
        backoff_factor=1.5,
        status_forcelist=[500, 502, 503, 504, 429],
        allowed_methods=["GET"],
        raise_on_status=False
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def fetch_arxiv():
    """
    抓取 arXiv cs.AI / cs.CL / cs.LG 最新论文，返回标准化的内容列表

    Returns:
        list[dict]: 每个 dict 包含 source, source_url, title, raw_content, author, published_at
    """
    url = (
        "http://export.arxiv.org/api/query?"
        "search_query=cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG"
        "&sortBy=submittedDate&sortOrder=descending&max_results=30"
    )

    session = _create_session()
    resp = session.get(url, timeout=15)
    resp.raise_for_status()

    feed = feedparser.parse(resp.text)

    if feed.bozo and not feed.entries:
        raise Exception(f"arXiv Atom 解析失败: {feed.bozo_exception}")

    results = []
    for entry in feed.entries:
        title = clean_html(entry.get("title", "").strip())

        source_url = entry.get("id", "")

        authors_list = entry.get("authors", [])
        author_names = [a.get("name", "") for a in authors_list[:3]]
        if len(authors_list) > 3:
            author = ", ".join(author_names) + " et al."
        elif author_names:
            author = ", ".join(author_names)
        else:
            author = None

        published_raw = entry.get("published", None)
        published_at = _normalize_time(published_raw)

        raw_content = clean_html(entry.get("summary", ""))

        results.append({
            "source": "arXiv",
            "source_url": source_url,
            "title": title,
            "raw_content": raw_content,
            "author": author,
            "published_at": published_at,
        })

    assert all(item['source'] == 'arXiv' for item in results), \
        "source field corrupted, expected 'arXiv'"

    return results


def _normalize_time(raw):
    """将 arXiv ISO 8601 时间转换为中国时间字符串"""
    if not raw:
        return None

    raw = raw.strip()

    try:
        dt_utc = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        dt_china = dt_utc.astimezone(CHINA_TZ)
        return dt_china.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, AttributeError):
        return None
