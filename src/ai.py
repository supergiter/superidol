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
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return match.group(1)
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
        score = max(0, min(10, score))
        reason = result.get("reason", "")
        return {"score": score, "reason": reason}
    except (json.JSONDecodeError, ValueError, KeyError) as e:
        logger.error(f"Relevance parse error: {e} | raw={raw[:200]}")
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
        summary = raw.strip().strip('"').strip("'").strip()
        return summary
    except Exception as e:
        logger.error(f"Summary generation error: {e}")
        return ""


def generate_daily_digest(subscription, contents, today, yesterday, weekday):
    """
    生成每日汇总

    Args:
        subscription: dict, 必须含 'keyword' 和 'description'
        contents: list[dict], 每个 dict 必须含 'title', 'source', 'one_line_summary'
        today: str, YYYY-MM-DD 格式的今天日期
        yesterday: str, YYYY-MM-DD 格式的昨天日期
        weekday: str, 中文星期几（如"星期三"）

    Returns:
        dict: {
            "core_progress": [{"point":..., "source":..., "title_ref":...}],
            "tech_thread": str,
            "further_reading": [{"item":..., "why_worth":...}]
        }
    """
    safe_default = {
        "core_progress": [],
        "tech_thread": "",
        "further_reading": [],
    }

    if not contents:
        return safe_default

    content_lines = []
    for i, c in enumerate(contents[:20], 1):
        line = f"{i}. [{c.get('source', '?')}] {c.get('title', '')} - {c.get('one_line_summary', '')}"
        content_lines.append(line)

    template = _load_prompt("digest")
    prompt = template.format(
        today=today,
        weekday=weekday,
        yesterday=yesterday,
        keyword=subscription.get("keyword", ""),
        description=subscription.get("description", ""),
        n=len(contents),
        contents_list="\n".join(content_lines),
    )

    try:
        raw = _call_llm(prompt, max_tokens=1500)
        # 尝试直接解析 JSON
        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            # 尝试用正则提取 {...}
            json_str = _extract_json(raw)
            if json_str:
                result = json.loads(json_str)
            else:
                raise ValueError(f"无法从 LLM 返回中提取 JSON: {raw[:200]}")

        return {
            "core_progress": result.get("core_progress", []),
            "tech_thread": result.get("tech_thread", ""),
            "further_reading": result.get("further_reading", []),
        }
    except Exception as e:
        logger.error(f"Digest generation error: {e} | raw first 300 chars: {raw[:300]}")
        return safe_default


def _extract_json_array(text):
    """从 LLM 返回中提取 JSON 数组,
    用正则提取最外层 [...] 块, 再 json.loads
    失败返回 []
    """
    import re
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        logger.warning("_extract_json_array: 未找到 [...] 模式")
        return []
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        logger.warning(f"_extract_json_array: JSON 解析失败: {e}")
        return []


def generate_events(subscription, contents, today, yesterday, weekday):
    """从昨日高相关内容聚类生成事件列表

    参数:
        subscription: dict, 至少含 keyword 和 description
        contents: list of dict, 每条含 content_id / source /
                  title / one_line_summary / fetched_at
        today: str "YYYY-MM-DD"
        yesterday: str "YYYY-MM-DD"
        weekday: str "周一" / "周二" / ...

    返回:
        list of dict, 失败返回 []
    """
    if not contents:
        logger.info("generate_events: contents 为空, 返回 []")
        return []

    try:
        template = _load_prompt("events")
    except Exception as e:
        logger.error(f"generate_events: 加载 prompt 失败: {e}")
        return []

    # 构造 contents_block
    contents_lines = []
    for c in contents:
        line = (
            f"[ID:{c.get('content_id')} | {c.get('source')} | "
            f"{c.get('fetched_at', '')[:16]}] {c.get('title', '')}\n"
            f"摘要: {c.get('one_line_summary') or ''}"
        )
        contents_lines.append(line)
    contents_block = "\n\n".join(contents_lines)

    # 填充模板
    try:
        filled = template.format(
            today=today,
            weekday=weekday,
            keyword=subscription.get("keyword", ""),
            description=subscription.get("description", ""),
            n=len(contents),
            contents_block=contents_block,
        )
    except KeyError as e:
        logger.error(f"generate_events: prompt 模板字段缺失: {e}")
        return []

    # 调 LLM
    try:
        raw = _call_llm(filled, max_tokens=3000)
    except Exception as e:
        logger.error(f"generate_events: LLM 调用失败: {e}")
        return []

    # 解析 JSON
    events = None
    try:
        events = json.loads(raw)
    except json.JSONDecodeError:
        logger.info("generate_events: 直接 json.loads 失败, 尝试 fallback")
        events = _extract_json_array(raw)

    if not isinstance(events, list):
        logger.error(f"generate_events: 返回不是 list, 是 {type(events)}")
        return []

    # 验证每条事件含必要字段
    valid_events = []
    required = {"event_name", "key_points", "tags", "source_content_ids"}
    for i, e in enumerate(events):
        if not isinstance(e, dict):
            logger.warning(f"generate_events: 事件 {i} 不是 dict, 跳过")
            continue
        missing = required - set(e.keys())
        if missing:
            logger.warning(f"generate_events: 事件 {i} 缺字段 {missing}, 跳过")
            continue
        valid_events.append(e)

    logger.info(f"generate_events: LLM 返回 {len(events)} 条, 有效 {len(valid_events)} 条")
    return valid_events
