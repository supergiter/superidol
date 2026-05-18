# Radar 进度快照

## 最后更新：2026-05-17

## ⚠️ 产品方向变更（2026-05-17 晚）

产品形态从"信息列表 + 汇总卡片"转向"事件卡片列表"。
详见 NOTES.md "产品方向决策"段。
本周（5/18-5/24）目标：跑通事件卡片版本。
C2/C3 模态框 + 边缘交互：合并到新阶段一的整体规划中。

## ✅ PRD v2 完成(5/18)

事件卡片版本 PRD 已完成, 5 个文档产物已落地:

1. ✅ prompts/events.txt - 事件聚类 prompt
2. ✅ docs/01-project-spec.md - 新增 events 表 schema 章节
3. ✅ docs/02-frontend-spec.md - 新增第十章事件卡片 UI 规范
4. ✅ WEEK_PLAN.md - 周计划 + 工程纪律
5. ✅ PROGRESS.md - 本进度更新

明天(5/19)开始按 WEEK_PLAN 执行: 模块 1 + 模块 2 前半。

## 当前完成度（按主文档任务编号）

- [x] A 环境搭建
- [x] B 账号 API Key
- [x] C 数据库初始化
- [x] D 信息源接入（36氪、arxiv）
- [x] E AI 处理链路（含 prefilter + 关键词粗筛 + LLM 评分 + 摘要）
- [x] F 每日汇总生成
- [ ] G 定时任务（跳过，留待阶段二）
- [x] H 文档与交付
- [x] I 前端实现（批次 1-5 + C1 完成）
  - [x] I1 基础框架
  - [x] I2 左侧栏 + 顶部栏
  - [x] I3-I4 汇总卡片 + 内容列表（带 DEBUG 模式）
  - [x] I5 单条信息项
  - [x] I6 模态框 + Toast
  - [ ] I7 加载/错误状态
  - [ ] I8 验收
- [x] C1 后端 API：✅ 已完成（POST /api/subscriptions）
- [ ] C2 前端模态框 + Toast：合并到新阶段一规划
- [ ] C3 边缘交互：合并到新阶段一规划

## 今日完成的关键事项

1. 跑通 36氪 RSS → AI 评分 → 单句摘要 → 每日汇总 → 前端展示完整链路
2. 修复两个数据质量问题：
   - source 笔误 "36氯"→"36氪"（D 阶段笔误，潜伏 5 天）
   - raw_content HTML 标签污染（kr36.py 未做标签剥离）
3. 数据库备份：`data/radar.db.backup_20260515_013244`
4. 添加 assert 防御，防止 source 字段笔误再发生
5. 前端实现 Linear 风格 UI、深色模式、汇总折叠、相对时间
6. C1 后端 API 完成：POST /api/subscriptions + _get_latest_digest 升级
7. app.py 重建事故修复 + 记录

## 明天需要继续的事

### 优先级 P0：新版 PRD 编写

- 增量补充到 01-project-spec.md
- 事件卡片形态的完整产品定义

### 优先级 P1：信息源扩充

- 当前有 36氪 + arxiv 两个源
- 候选方案：
  a. 自建 RSSHub（Docker 部署）
  b. GitHub Trending
  c. 其他垂直 AI 媒体

### 优先级 P1：每日汇总质量

- "值得关注"段当前为空/无意义文字
- 需要改 prompts/digest.txt 的结构

## 当前服务状态

- Flask 正在运行（PID 19648）
- 数据库：`D:\radar\data\radar.db`
- 30 条 contents、1 条 daily_digests、1 条 active subscription

## 启动命令

```powershell
D:\radar\venv\Scripts\Activate.ps1; cd D:\radar\src\web; python app.py
```

浏览器：http://localhost:5000/
