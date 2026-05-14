# 通用工具函数

from bs4 import BeautifulSoup
import re


def clean_html(text):
    """
    清洗 HTML 内容：剥离标签、处理 HTML 实体、合并多余空白

    Args:
        text: 可能含有 HTML 标签的字符串

    Returns:
        str: 纯文本
    """
    if not text or not isinstance(text, str):
        return text

    # 1. BeautifulSoup 解析，提取所有文本
    soup = BeautifulSoup(text, "html.parser")
    plain = soup.get_text()

    # 2. 合并多余空白（连续的换行/空格/制表符缩减为一个空格）
    plain = re.sub(r'\s+', ' ', plain)

    # 3. 去掉首尾空白
    return plain.strip()
