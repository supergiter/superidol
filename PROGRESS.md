# Radar 进度快照

## 最后更新：2026-05-15 凌晨

## 当前完成度（按主文档任务编号）

- [x] A 环境搭建
- [x] B 账号 API Key
- [x] C 数据库初始化
- [x] D 信息源接入（仅 36氪，机器之心/量子位因 RSSHub 超时跳过）
- [x] E AI 处理链路（含 prefilter + 关键词粗筛 + LLM 评分 + 摘要）
- [x] F 每日汇总生成
- [ ] G 定时任务（跳过，留待阶段二）
- [x] H 文档与交付（部分，详见下方）
- [x] I 前端实现（批次 1-5 完成）
  - [x] I1 基础框架
  - [x] I2 左侧栏 + 顶部栏
  - [x] I3-I4 汇总卡片 + 内容列表（带 DEBUG 模式）
  - [x] I5 单条信息项
  - [ ] I6 模态框 + Toast
  - [ ] I7 加载/错误状态
  - [ ] I8 验收

## 今日完成的关键事项

1. 跑通 36氪 RSS → AI 评分 → 单句摘要 → 每日汇总 → 前端展示完整链路
2. 修复两个数据质量问题：
   - source 笔误 "36氯"→"36氪"（D 阶段笔误，潜伏 5 天）
   - raw_content HTML 标签污染（kr36.py 未做标签剥离）
3. 数据库备份：`data/radar.db.backup_20260515_013244`
4. 添加 assert 防御，防止 source 字段笔误再发生
5. 前端实现 Linear 风格 UI、深色模式、汇总折叠、相对时间

## 明天需要继续的事

### 优先级 P0：信息源扩充

- 当前只有 36氪一个源，AI Agent 订阅每天只能筛出 1-2 条
- 候选方案：
  a. 自建 RSSHub（Docker 部署）
  b. arXiv API
  c. GitHub Trending
  d. 其他垂直 AI 媒体
- 待明天讨论决策

### 优先级 P0：每日汇总质量

- "值得关注"段当前为空/无意义文字
- 需要改 prompts/digest.txt 的结构

### 优先级 P1：多日展示逻辑

- 默认显示几天内容？历史 digest 在哪里查看？

### 优先级 P2：DEBUG 模式

- `DEBUG_SHOW_ALL_CONTENTS = True`，信息源扩充后需切回 False 验证生产逻辑

## 当前服务状态

- Flask 服务已停止（明天手动启动）
- 数据库：`D:\radar\data\radar.db`
- 数据库备份：`D:\radar\data\radar.db.backup_20260515_013244`
- 30 条 contents、1 条 daily_digests、1 条 active subscription

## 启动命令

```powershell
D:\radar\venv\Scripts\Activate.ps1; cd D:\radar\src\web; python app.py
```

浏览器：http://localhost:5000/
