# Radar 进度快照

## 最后更新：2026-05-14 晚

## 当前完成度（按主文档任务编号）

- [x] A 环境搭建
- [x] B 账号 API Key
- [x] C 数据库初始化
- [x] D 信息源接入（仅 36氪，机器之心/量子位因 RSSHub 超时跳过）
- [x] E AI 处理链路（含 prefilter + 关键词粗筛 + LLM 评分 + 摘要）
- [x] F 每日汇总生成
- [ ] G 定时任务（跳过，留待阶段二）
- [x] H 文档与交付（部分，详见下方）
- [x] I 前端实现（批次 1-4 完成）
- [x] I1 基础框架
- [x] I2 左侧栏 + 顶部栏
- [x] I3-I4 汇总卡片 + 内容列表（带 DEBUG 模式）
- [ ] I5 模态框 + Toast
- [ ] I6 其他交互
- [ ] I7 加载/错误状态
- [ ] I8 验收

## 今日完成的关键事项

- 跑通 36氪 RSS → AI 评分 → 单句摘要 → 每日汇总 → 前端展示完整链路
- 修复了两个数据质量问题：source 笔误 "36氯"→"36氪"、raw_content HTML 标签污染
- 数据库做了一次完整备份：data/radar.db.backup_20260515_013244
- 添加了 assert 防御，防止 source 字段笔误再发生
- 前端实现了 Linear 风格 UI、深色模式、汇总折叠、相对时间

## 明天需要继续的事（用户已识别的产品问题）

### 优先级 P0：信息源扩充

- 当前只有 36氪 一个源，AI Agent 订阅每天只能筛出 1-2 条
- 候选方案：
  a. 自建 RSSHub（Docker 部署，恢复机器之心/量子位）
  b. 接 arXiv API（cs.AI / cs.CL / cs.LG）
  c. 接 GitHub Trending（开放 API）
  d. 接其他垂直 AI 媒体（新智元、AI 前线等）
- 用户倾向：明天讨论

### 优先级 P0：每日汇总质量

- "值得关注"段当前为空 / 无意义文字
- 用户希望汇总按"时间线、关键节点、重要结论"结构生成
- 需要改 prompts/digest.txt 的 prompt 结构

### 优先级 P1：多日展示逻辑

- 当前只展示"昨日"，缺少历史 digest 浏览
- 待决策：
  a. 默认显示几天的内容？
  b. 历史 digest 在哪里查看（侧栏时间线？日期切换？）
  c. 是否做"周报"汇总？

### 优先级 P2：DEBUG 模式后续

- 当前 DEBUG_SHOW_ALL_CONTENTS = True，显示全部内容
- 信息源扩充后需要切回 False 验证生产逻辑

## 当前服务状态

- Flask 服务在端口 5000 运行
- 数据库：D:\radar\data\radar.db
- 数据库备份：D:\radar\data\radar.db.backup_20260515_013244
- 30 条 contents、1 条 daily_digests、1 条 active subscription

## 启动命令

```powershell
D:\radar\venv\Scripts\Activate.ps1; cd D:\radar\src\web; python app.py
```

浏览器：http://localhost:5000
