# 模块 2 前半: 5/19 dry run LLM 输出

## 输入

- sub_id: 2 (AI Agent)
- 内容: 11 条 (10 arxiv + 1 36氪), 全部为 5/17 fetched
- 全部 score >= 7

## LLM 返回

返回 2 个事件 (期望 5-8 个), 通过 json.loads 直接解析成功。

### 事件 1 (有问题)

event_name: arXiv 发布17日多篇AI Agent相关论文
tags: ['论文', 'Agent框架', '推理']
source_content_ids: [128, 125, 145, 140, 138, 137, 131, 147, 136, 123]
importance_score: 8
cluster_reason: 这10条均为arXiv在2026-05-17同日发布的多篇...
可合并为一个多源事件展示当日技术前沿动态

问题: 这是典型的"主题级聚类", 直接违反 prompt 约束。
10 篇不同主题的论文 (ATLAS, OpenDeepThink, MeMo, Pelican 等)
被强行合并成 1 个事件, 仅因为"同一天发布"。

### 事件 2 (正确)

event_name: academic-research-skills 开源, 用 Claude Code 写论文
tags: ['开源项目', '工具', '社区动态']
source_content_ids: [65]
importance_score: 6
cluster_reason: 单源事件, 因该开源项目获得高星标
且与 AI Agent 应用紧密相关

评价: 单源事件处理正确, 主体明确, 动作清晰。

## 失败模式总结

1. 严重: LLM 做了"主题级聚类" (10 篇论文合并)
2. 中等: 事件数量严重不足 (2 个 vs 期望 5-8 个)
3. 中等: 事件名风格不符合"具体主体 + 动作 + 属性"

## 可能原因

1. prompt 里"不要主题级聚类"约束不够强 (只有 1 组正反例)
2. arXiv 内容相似度高, LLM 本能想"打包"
3. "5-8 个事件"约束遇到"只有 11 条内容"时, LLM 选择合并而非拆分

## 明天调 prompt 方向

1. 加强"不要主题级聚类"措辞 (重复 + 多反例)
2. 明确"内容相似 != 同一事件"
3. 重审"5-8 个"约束: 内容少时允许 3-4 个
4. 加示例: 同一天的多篇 arXiv 论文应该是 N 个独立事件
