# Radar 进度快照

## 最后更新：2026-05-20

## ✅ 阶段一收尾：事件卡片版本完成（5/18-5/20）

产品形态从"信息列表 + 汇总卡片"成功转向"事件卡片列表"。
8 个 commit，从 prompt 调优到前端交互全链贯通。

### 已完成模块

| 模块 | 内容 | Commit |
|------|------|--------|
| 模块 1 | 数据库 events 表、Event 模型 | `ab2b9c1` (前期) |
| 模块 2 前半 | generate_events + events prompt | `64e9a8f` |
| 模块 2 后半 | prompt 调优（4 轮迭代，零主题级聚类） | `47c3bcf` |
| 模块 3 | events.py pipeline 集成 | `5962811` |
| 模块 4a | app.py 后端 _get_today_events | `3bd1b09` |
| 模块 4b | event_card.html 模板组件 | `38c5066` |
| 样式修复 | styles.css 行尾归一化（672 CR 污染→纯 LF） | `a536659` |
| 模块 4c/4d/4e | CSS 样式 + JS 交互 + index.html 集成 | `2180167` |

### 当前数据

- events 表：8 条事件（sub_id=2, event_date=2026-05-17）
- contents 表：30 条
- 前端：8 张事件卡片渲染正常，展开/收起交互可用

## 当前完成度（按主文档任务编号）

- [x] A 环境搭建
- [x] B 账号 API Key
- [x] C 数据库初始化
- [x] D 信息源接入（36氪、arxiv）
- [x] E AI 处理链路（含 prefilter + 关键词粗筛 + LLM 评分 + 摘要）
- [x] F 每日汇总生成
- [ ] G 定时任务（跳过，留待阶段二）
- [x] H 文档与交付
- [x] I 前端实现（批次 1-5 + C1 + 事件卡片）
  - [x] I1 基础框架
  - [x] I2 左侧栏 + 顶部栏
  - [x] I3-I4 汇总卡片 + 内容列表（带 DEBUG 模式）
  - [x] I5 单条信息项
  - [x] I6 模态框 + Toast
  - [ ] I7 加载/错误状态
  - [x] 事件卡片 UI（PRD v2 阶段一收尾）
- [x] C1 后端 API：✅ 已完成（POST /api/subscriptions）
- [ ] C2 前端模态框 + Toast：合并到阶段二
- [ ] C3 边缘交互：合并到阶段二

## 关键工程纪律

- styles.css 已修复为纯 LF（之前 CR+\r\n 混合污染）
- 所有新文件用纯 LF（通过 Python write 确保）
- commit 前 dry run → 字节验证 → 语法检查 → HTTP 验证 → 脚本删除

## 明天需要继续的事

### 阶段二规划

- 用户主导：确定阶段二范围和优先级
- 候选方向：C2/C3 补完、信息源扩充、定时任务、每日自动运行

## 当前服务状态

- Flask 已停止
- 数据库：`D:\radar\data\radar.db`

## 启动命令

```powershell
D:\radar\venv\Scripts\Activate.ps1; cd D:\radar\src\web; python app.py
```

浏览器：http://localhost:5000/
