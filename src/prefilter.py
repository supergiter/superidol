# 关键词粗筛层
# 功能：用纯字符串匹配快速过滤明显无关内容，避免浪费 LLM 调用
# 成本：0

import re

# 内置 AI 通用关键词词典（用于"AI Agent"类订阅的补充）
DEFAULT_AI_KEYWORDS = [
    "AI", "人工智能", "大模型", "LLM", "GPT", "Claude", "Llama", "Gemini",
    "Agent", "智能体", "多模态", "推理", "RAG", "微调", "训练", "模型",
    "Anthropic", "OpenAI", "谷歌", "DeepMind", "Meta", "英伟达", "NVIDIA",
    "Transformer", "神经网络", "机器学习"
]


def _extract_keywords(keyword, description):
    """
    从订阅的 keyword + description 中提取关键词列表
    
    策略：
    1. 把 keyword 和 description 拼接
    2. 按非字母数字分割成词
    3. 过滤掉短于 2 个字符的词
    4. 与内置 AI 词典合并
    """
    text = f"{keyword or ''} {description or ''}"
    # 分割成词：非字母数字中文都作为分隔符
    tokens = re.split(r"[^\w\u4e00-\u9fff]+", text)
    # 过滤：长度 >= 2 的词
    extracted = [t for t in tokens if len(t) >= 2]
    # 去重后与内置词典合并
    combined = list(set(extracted + DEFAULT_AI_KEYWORDS))
    return combined


def is_potentially_relevant(content_dict, subscription_dict):
    """
    粗筛检查内容与订阅是否可能相关

    Args:
        content_dict: dict, 必须包含 'title' 和 'raw_content'
        subscription_dict: dict, 必须包含 'keyword' 和 'description'

    Returns:
        bool: 命中任意关键词返回 True，否则 False
    """
    keywords = _extract_keywords(
        subscription_dict.get("keyword"),
        subscription_dict.get("description")
    )

    # 构建检索文本：title + raw_content 前 500 字
    title = content_dict.get("title", "")
    raw = content_dict.get("raw_content", "")
    search_text = f"{title} {raw[:500]}"

    # 大小写不敏感匹配
    search_text_lower = search_text.lower()

    for kw in keywords:
        if kw.lower() in search_text_lower:
            return True

    return False
