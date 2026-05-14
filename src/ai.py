# AI 处理模块
# 功能：调用 DeepSeek API 完成相关性判断、单句摘要、每日汇总

import os
import re
import json
import logging
import time
from dotenv import load_dotenv
import openai

# 加载环境变量
load_dotenv()

API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

client = openai.OpenAI(api_key=API_KEY, base_url=BASE_URL)

logger = logging.getLogger("ai")

# 确保 ai logger 有文件 handler
if not logger.handlers:
    _log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _fh = logging.FileHandler(os.path.join(_log_dir, "ai.log"), encoding="utf-8")
    _fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(_fh)
    logger.setLevel(logging.INFO)

# 读取 prompt 模板
_PROMPT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")


def _load_prompt(name):
    """读取 prompts 目录下的 .txt 文件"""
    path = os.path.join(_PROMPT_DIR, f"{name}.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _call_llm(prompt, model="deepseek-chat", max_tokens=500, retries=1):
    """
    调用 LLM，带错误处理和日志

    Returns:
        str: LLM 返回的原始文本
    """
    for attempt in range(retries + 1):
        try:
            start = time.time()
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                timeout=30,
            )
            elapsed = time.time() - start
            usage = response.usage
            if usage:
                logger.info(
                    f"LLM call success | model={model} | prompt_tokens={usage.prompt_tokens} | "
                    f"completion_tokens={usage.completion_tokens} | total={usage.total_tokens} | "
                    f"elapsed={elapsed:.2f}s"
                )
            else:
                logger.info(f"LLM call success | model={model} | no usage | elapsed={elapsed:.2f}s")
            return response.choices[0].message.content
        except openai.APITimeoutError:
            logger.warning(f"LLM timeout (attempt {attempt + 1}/{retries + 1})")
            if attempt == retries:
                raise
            time.sleep(1)
        except Exception as e:
            logger.error(f"LLM error: {type(e).__name__}: {e}")
            raise


def _extract_json(text):
    """从 LLM 返回的文本中提取 JSON 字符串"""
    # 尝试找被 ```json ... ``` 包围的部分
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return match.group(1)
    # 尝试找单个大括号
    match = re.search(r"(\{.*?\})", text, re.DOTALL)
    if match:
        return match.group(1)
    return text.strip()


def judge_relevance(content, subscription):
    """
    判断内容与订阅的相关度

    Args:
        content: dict, 必须含 'title' 和 'raw_content'
        subscription: dict, 必须含 'keyword' 和 'description'

    Returns:
        dict: {"score": int (0-10), "reason": str}
    """
    template = _load_prompt("relevance")
    prompt = template.format(
        keyword=subscription.get("keyword", ""),
        description=subscription.get("description", ""),
        title=content.get("title", ""),
        content=content.get("raw_content", "")[:500],
    )

    try:
        raw = _call_llm(prompt, max_tokens=200)
        json_str = _extract_json(raw)
        result = json.loads(json_str)
        score = int(result.get("score", 0))
        score = max(0, min(10, score))  # 限制 0-10
        reason = result.get("reason", "")
        return {"score": score, "reason": reason}
    except (json.JSONDecodeError, ValueError, KeyError) as e:
        logger.error(f"Relevance parse error: {e} | raw={raw[:200]}")
        # 尝试正则提取数字
        nums = re.findall(r"\b(\d{1,2})\b", raw)
        if nums:
            score = max(0, min(10, int(nums[0])))
            return {"score": score, "reason": "parsed_fallback"}
        return {"score": 0, "reason": f"parse_error: {e}"}
    except Exception as e:
        logger.error(f"Relevance LLM error: {e}")
        return {"score": 0, "reason": f"llm_error: {type(e).__name__}: {e}"}


def generate_summary(content):
    """
    为单条内容生成一句话摘要

    Args:
        content: dict, 必须含 'title' 和 'raw_content'

    Returns:
        str: 一句话摘要，失败时返回空字符串
    """
    template = _load_prompt("summary")
    prompt = template.format(
        title=content.get("title", ""),
        content=content.get("raw_content", "")[:500],
    )

    try:
        raw = _call_llm(prompt, max_tokens=100)
        # 去掉可能的引号和前后空白
        summary = raw.strip().strip('"').strip("'").strip()
        return summary
    except Exception as e:
        logger.error(f"Summary generation error: {e}")
        return ""


def generate_daily_digest(subscription, contents):
    """
    生成每日汇总

    Args:
        subscription: dict, 必须含 'keyword' 和 'description'
        contents: list[dict], 每个 dict 必须含 'title', 'source', 'one_line_summary'

    Returns:
        dict: {"trend_text": str, "highlights_json": str, "watchlist_text": str}
    """
    if not contents:
        return {
            "trend_text": "昨日无重要进展",
            "highlights_json": "[]",
            "watchlist_text": "",
        }

    # 构建内容列表字符串
    content_lines = []
    for i, c in enumerate(contents[:20], 1):  # 最多 20 条
        line = f"{i}. [{c.get('source', '?')}] {c.get('title', '')} - {c.get('one_line_summary', '')}"
        content_lines.append(line)

    template = _load_prompt("digest")
    prompt = template.format(
        keyword=subscription.get("keyword", ""),
        description=subscription.get("description", ""),
        n=len(contents),
        content_list="\n".join(content_lines),
    )

    try:
        raw = _call_llm(prompt, max_tokens=1500)
        # 解析三个部分：趋势 / 重点 / 值得关注
        trend = ""
        highlights = "[]"
        watchlist = ""

        # 尝试简单分割
        parts = raw.split("\n")
        current_section = None
        trend_lines = []
        highlight_lines = []
        watchlist_lines = []

        for line in parts:
            line = line.strip()
            if not line:
                continue
            if "趋势" in line and len(line) < 20:
                current_section = "trend"
                continue
            elif "重点" in line and len(line) < 20:
                current_section = "highlights"
                continue
            elif "值得关注" in line and len(line) < 20:
                current_section = "watchlist"
                continue

            if current_section == "trend":
                trend_lines.append(line)
            elif current_section == "highlights":
                highlight_lines.append(line)
            elif current_section == "watchlist":
                watchlist_lines.append(line)

        trend = "\n".join(trend_lines).strip()
        watchlist = "\n".join(watchlist_lines).strip()

        # highlights 存为 JSON 列表
        import json as _json
        hl_items = [re.sub(r"^[\d\-\*\•]\.?\s*", "", l) for l in highlight_lines if l]
        highlights = _json.dumps(hl_items, ensure_ascii=False)

        return {
            "trend_text": trend,
            "highlights_json": highlights,
            "watchlist_text": watchlist,
        }
    except Exception as e:
        logger.error(f"Digest generation error: {e}")
        return {
            "trend_text": "昨日无重要进展",
            "highlights_json": "[]",
            "watchlist_text": "",
        }
