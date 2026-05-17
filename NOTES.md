# Radar 项目笔记

---

## 待办：中文 description 关键词提取无效（记录于 2026-05-15）

- **现象**：`_extract_keywords` 用 `re.split` 切分时，中文部分保留为长字符串，
  substring 匹配无法命中
- **影响范围**：用户订阅描述的中文部分对粗筛"哑火"，
  实际生效的只有 `DEFAULT_AI_KEYWORDS` 词典
- **当前不修原因**：不导致错误结果、需要引入分词库、阶段一不优先
- **修复方案候选**：引入 jieba 分词、或限定中文用户必须用英文关键词、
  或允许用户在订阅里手动列关键词列表
- **建议处理时机**：阶段二（接更多源、数据多到能感知出 prefilter 召回不足时）

---

## 今日修复事故 - app.py 重建（记录于 2026-05-17）

- **起因**：实施 C 阶段时 Agent 重写整个 app.py 导致：
  1. 中文变 Unicode 转义
  2. 注释 / docstring 删除
  3. 违规多写 DELETE 路由
  4. 后续 str_replace 叠加损坏行尾符
- **修复路径**：git checkout 3063267 干净底版 →
  Python 脚本 bytes 模式 3 处精确 replace → dry run +
  hexdump 硬验证 → --apply 写入 → A/B/C/D/E 五重验证 → commit
- **教训**：
  1. 不要 write_file 重写整个文件
  2. str_replace 失败时不要"自我判定误报"，必须给硬证据
  3. Windows CRLF + Python 文件操作必须用 bytes 模式
  4. dry run + MD5 + hexdump 是不可省略的验证手段
