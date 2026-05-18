# 给 Hermes Agent 的执行清单与项目上下文 v1.1

> 使用方式：把整份文档发给你的 Hermes Agent，让它先读完"项目上下文"理解全局，再按"执行清单"逐项完成准备工作。
> v1.1 更新：嵌入完整《前端与交互设计规范》，新增任务 I 专门用于前端实现
> 文档更新日期：2026-05-13

---

# 第一部分：项目上下文（Agent 必须先读懂）

## 1.1 我是谁，我要做什么

我是一名产品经理，不懂技术开发。我打算用 vibe coding 方式（AI 辅助编程，主力工具 Cursor + Claude/DeepSeek）独立开发一款产品。

**产品名（暂定）**：Radar（关键词雷达）

**一句话定义**：让用户订阅自定义关键词，由 AI 自动抓取多源信息并生成每日垂直摘要的工具。

**目标用户**：AI 从业者与爱好者（开发者、PM、研究员、AI 创业者）

**核心价值**：在信息过载的环境下，为有明确追踪目标的专业人群提供高信噪比的垂直信息雷达。

## 1.2 产品核心功能

1. 用户创建订阅，输入"关键词 + 描述"（描述选填，用于精准化筛选）
2. 后台定时抓取多个信息源（MVP 阶段全部为合规、友好的 RSS 与开放 API 源）
3. AI 对每条内容判断与订阅的相关度（0-10 分），≥7 分入库
4. 每条入库内容生成一句话摘要
5. 每天早晨生成"前一天的多源汇总摘要"（含趋势、重点事件、值得关注）
6. 用户在 App 内浏览信息流，可点击跳转原文

## 1.3 MVP 阶段的信息源清单（A 方案：仅友好源）

| 信息源 | 接入方式 |
|--------|---------|
| 36氪 | RSS |
| 机器之心 | RSS |
| 量子位 | RSS |
| 少数派 | RSS |
| InfoQ 中文 | RSS |
| 雷锋网 | RSS |
| arXiv (cs.AI / cs.CL / cs.LG) | 官方 API |
| GitHub Trending | 官方 API |
| Hugging Face Papers | 网页抓取 |
| 知乎 AI 话题 | 第三方 RSS |

**明确不在 MVP 阶段做**：微信公众号、微博、小红书、X/Twitter（反爬严重或需要梯子）

## 1.4 开发路径（三阶段）

**阶段一（2-3 周）**：个人版。本地 Python 脚本 + SQLite + 一个本地网页，只服务我自己，跑通完整链路。
**阶段二（4-6 周）**：上云。后端搬到 Supabase，前端做微信小程序，给 10-20 个朋友试用。
**阶段三**：根据留存数据决定迭代方向。

**当前所处阶段**：阶段一，准备启动。

## 1.5 技术选型（已确定）

- **编辑器**：Cursor
- **后端语言**：Python 3.11+
- **数据库**：阶段一 SQLite（本地零配置），阶段二 Supabase（PostgreSQL）
- **AI 模型**：DeepSeek-V3 为主（中文好、便宜），关键场景可用 Claude
- **RSS 解析**：feedparser
- **网页抓取**：requests + BeautifulSoup
- **版本控制**：Git + GitHub
- **阶段一前端**：Flask + Jinja2 + 原生 HTML/CSS/JS（**禁止引入 Tailwind / Bootstrap / React / Vue / 图标库**）
- **阶段二前端**：微信小程序
- **阶段二定时任务**：腾讯云函数或 GitHub Actions

## 1.6 数据模型（阶段一简化版）

```
subscriptions（订阅）
  - sub_id
  - keyword
  - description
  - created_at
  - is_active

contents（抓取的所有原始内容）
  - content_id
  - source
  - source_url
  - title
  - raw_content
  - one_line_summary
  - published_at
  - fetched_at

content_subscription_match（相关性匹配结果）
  - id
  - content_id
  - sub_id
  - relevance_score (0-10)
  - matched_at

daily_digests（每日汇总）
  - digest_id
  - sub_id
  - digest_date
  - trend_text
  - highlights_json
  - watchlist_text
  - generated_at
```

### events 表(新增,事件卡片版本)

事件卡片是阶段一收尾的核心数据模型。每个事件由 LLM 把
多条高相关内容聚类生成,代表"领域内发生的一件具体的事"。

```sql
CREATE TABLE events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sub_id INTEGER NOT NULL,
    event_name TEXT NOT NULL,
    key_points_json TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    source_content_ids TEXT NOT NULL,
    cluster_reason TEXT,
    event_date TEXT NOT NULL,
    importance_score INTEGER,
    generated_at TEXT NOT NULL,
    is_current INTEGER DEFAULT 1,
    FOREIGN KEY (sub_id) REFERENCES subscriptions(sub_id)
);
CREATE INDEX idx_events_sub_current ON events(sub_id, is_current);
CREATE INDEX idx_events_date ON events(event_date);
```

字段说明:
- event_id: 主键
- sub_id: 关联订阅
- event_name: 事件标题, 10-25 字
- key_points_json: 关键信息点 JSON 数组, 3-5 条
- tags_json: 标签 JSON 数组, 1-3 个
- source_content_ids: 支撑事件的 content_id JSON 数组
- cluster_reason: LLM 聚类理由(调试用, 不前端展示)
- event_date: 事件归属日期 YYYY-MM-DD
- importance_score: 重要性 0-10(仅内部排序用, 不前端展示)
- generated_at: LLM 生成时间
- is_current: 1=当前展示, 0=已被新一批事件替换

**状态机**

每次重新生成事件时:
1. 把 sub_id 下所有 events 的 is_current 改为 0
2. 插入新一批 events, is_current=1
3. 旧 events 保留(数据不删, 供未来"历史回顾"用)

前端只查 is_current=1 的事件。

**聚类 prompt**

详见 prompts/events.txt
## 1.7 核心 AI Prompt 设计

**相关性判断 Prompt**：
```
你是信息筛选助手。用户订阅了：
关键词：{keyword}
描述：{description}

判断以下内容相关度（0-10 整数）：
标题：{title}
内容前 500 字：{content}

输出 JSON：{"score": 数字, "reason": "一句话理由"}
```

**单条摘要 Prompt**：
```
用一句话（30-50 字）概括以下内容核心信息，
要求客观、信息密度高、无营销腔。
标题：{title}
正文：{content}
```

**每日汇总 Prompt**：
```
你是信息汇总编辑。用户订阅：{keyword} - {description}
昨天该订阅下相关内容（{n} 条）：
{内容列表}

生成汇总：
1. 趋势（2-3 句概括）
2. 重点事件（3-5 条，标注来源）
3. 值得关注（1-2 条）

要求：客观、信息密度高、避免幻觉、多源标注来源。
无内容时直接说"昨日无重要进展"。
```

---

# 第二部分：前端与交互设计规范（前端实现的唯一依据）

> ⚠️ Agent 注意：执行任务 I（前端实现）时，必须严格按本规范实现，每一项 CSS Variable、间距、字号、状态都不能自由发挥。完成后请按 2.9 节验收清单逐项自检。

## 2.1 设计原则

1. **克制优于丰富**：能不加的元素一律不加。每个像素都要有理由。
2. **信息密度优于留白**：工具型产品，用户一屏要看到尽量多有效信息，但用分隔线和层级让眼睛能呼吸。
3. **静态优于动效**：动效只在必要交互（hover、展开/收起）上做，且时长 ≤150ms。绝不做装饰性动画。
4. **黑白灰为主，强调色克制使用**：彩色只用于"需要立刻被注意到"的地方，全页面强调色出现不超过 3 处。
5. **可访问性**：所有可点击元素必须有 hover 态、focus 态；文字与背景对比度 ≥4.5:1。

**设计参考**：Linear（主）+ Notion（辅）。整体气质 Linear 多一点。

## 2.2 设计 Token（直接复制到 CSS）

### 颜色系统

```css
/* 浅色模式 */
--color-bg-primary: #FFFFFF;
--color-bg-secondary: #FAFAFA;
--color-bg-tertiary: #F4F4F5;
--color-bg-elevated: #FFFFFF;

--color-border-default: #E4E4E7;
--color-border-subtle: #F0F0F1;

--color-text-primary: #18181B;
--color-text-secondary: #52525B;
--color-text-tertiary: #A1A1AA;
--color-text-disabled: #D4D4D8;

--color-accent: #4F46E5;
--color-accent-hover: #4338CA;
--color-accent-subtle: #EEF2FF;

--color-success: #16A34A;
--color-warning: #EAB308;
--color-danger: #DC2626;

/* 深色模式：[data-theme="dark"] 下覆盖 */
--color-bg-primary-dark: #09090B;
--color-bg-secondary-dark: #18181B;
--color-bg-tertiary-dark: #27272A;
--color-bg-elevated-dark: #1F1F23;

--color-border-default-dark: #27272A;
--color-border-subtle-dark: #1F1F23;

--color-text-primary-dark: #FAFAFA;
--color-text-secondary-dark: #A1A1AA;
--color-text-tertiary-dark: #71717A;

--color-accent-dark: #818CF8;
--color-accent-hover-dark: #A5B4FC;
--color-accent-subtle-dark: #1E1B4B;
```

### 字体

```css
--font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC",
             "Source Han Sans CN", "Microsoft YaHei", "Segoe UI",
             system-ui, sans-serif;
--font-mono: "SF Mono", Menlo, Monaco, Consolas, monospace;

--text-xs: 12px;
--text-sm: 13px;
--text-base: 14px;
--text-md: 15px;
--text-lg: 18px;
--text-xl: 22px;
--text-2xl: 28px;

--font-normal: 400;
--font-medium: 500;
--font-semibold: 600;

--leading-tight: 1.3;
--leading-normal: 1.5;
--leading-relaxed: 1.65;
```

### 间距

```css
--space-1: 4px;
--space-2: 8px;
--space-3: 12px;
--space-4: 16px;
--space-5: 20px;
--space-6: 24px;
--space-8: 32px;
--space-10: 40px;
--space-12: 48px;
```

### 圆角与过渡

```css
--radius-sm: 4px;
--radius-md: 6px;
--radius-lg: 8px;

--transition-fast: 120ms ease-out;
--transition-base: 150ms ease-out;
```

## 2.3 整体布局

```
┌────────┬──────────────────────────────────────┐
│        │  顶部栏 高度 48px                       │
│        ├──────────────────────────────────────┤
│ 左侧   │                                       │
│ 边栏   │                                       │
│ 240px  │           主内容区                     │
│        │   最大宽度 880px，左对齐，左 padding 32px │
│        │                                       │
└────────┴──────────────────────────────────────┘
```

**约束**：
- 左侧边栏固定宽度 240px，不可拖拽
- 顶部栏高度固定 48px
- 整体最小支持宽度 1024px，阶段一不做响应式

## 2.4 左侧边栏

**结构**：
```
顶部 logo 区（48px 高，1px 底边）
├─ Radar 文字 logo
└─ 右侧 ⌘K（阶段一可只展示，不实现搜索）

订阅列表
├─ 分组标题 "订阅"
└─ 订阅项 × N

新建按钮 "+ 新建订阅"

底部（紧贴底部）
├─ ⚙ 设置
└─ ◐ 深色模式切换
```

**样式约束**：
- 背景 `--color-bg-secondary`
- 与主区之间 1px `--color-border-default` 分隔
- 分组标题 "订阅"：字号 `--text-xs`，颜色 `--color-text-tertiary`，padding 0 16px
- 订阅项：高度 32px，padding 0 12px，字号 `--text-sm`
- 选中态：背景 `--color-accent-subtle`，左侧 2px 强调色竖条，字重 `--font-medium`
- 默认态：hover 时背景 `--color-bg-tertiary`
- "+ 新建订阅"：文字按钮，颜色 `--color-accent`，padding 8px 12px

## 2.5 顶部栏

显示当前选中订阅的关键词 + 右侧操作按钮（刷新、更多菜单）。

- 关键词字号 `--text-lg`，字重 `--font-semibold`
- 1px 底边 `--color-border-default`
- 背景 `--color-bg-primary`
- 右侧"刷新"按钮：文字按钮带刷新图标（Unicode `↻`），hover 变色
- "更多"菜单按钮：`⋯`，下拉显示"编辑订阅"、"删除订阅"

## 2.6 主内容区结构

从上到下三个区块：

### 每日汇总卡片

```
┌────────────────────────────────────────────┐
│ 📅 5 月 12 日 · 每日汇总          [收起 ▲]    │
│                                              │
│ 趋势                                          │
│ 昨日 AI Agent 领域围绕…（2-3 句）             │
│                                              │
│ 重点                                          │
│ • OpenAI 发布 xxx（来源：机器之心）            │
│ • Anthropic 推出 xxx（来源：36氪）             │
│                                              │
│ 值得关注                                      │
│ • 某个不那么热但值得留意的进展                  │
└────────────────────────────────────────────┘
```

- 背景 `--color-bg-secondary`，圆角 `--radius-lg`，内边距 24px
- 无边框无阴影
- 与下方列表间距 32px
- 三段标题（趋势/重点/值得关注）：字号 `--text-sm`，字重 `--font-semibold`，颜色 `--color-text-tertiary`
- 正文字号 `--text-base`，行高 `--leading-relaxed`
- 列表符号用 `•`（U+2022），不要 `disc`
- 每段间距 16px
- "收起/展开"按钮在右上角，状态记忆到 localStorage（key: `radar-digest-collapsed-{sub_id}`）
- **空状态**：当日无内容时显示"昨日无重要进展"+灰色禁用图标，不展示三段结构

### 内容列表标题栏

```
昨日内容 · 12 条              [按时间 ▼]
```

- 上下 padding 12px，下方 1px `--color-border-default`
- 左侧文字 `--text-sm` `--color-text-secondary`
- 右侧排序切换阶段一可固定显示"按时间"，不做下拉

### 单条信息项（核心组件，必须精确实现）

```
┌────────────────────────────────────────────┐
│ [机器之心]  GPT-5 发布，性能提升 30%         │
│            模型在多项基准测试中超越前代...    │
│            2 小时前                          │
└────────────────────────────────────────────┘
```

**布局**：整行可点击，hover 时背景 `--color-bg-tertiary`，cursor: pointer
**点击行为**：在新标签页打开原文链接（`target="_blank" rel="noopener"`）

**结构**：
- 整体上下 padding 16px，左右 padding 0
- 单条之间用 1px `--color-border-subtle` 作为下边线（不要用 margin）

**来源标签**：
- 位置：标题前 inline
- 样式：`[机器之心]` 纯文本方括号，**不要做成 badge / pill**
- 字号 `--text-xs`，字重 `--font-medium`，颜色 `--color-text-tertiary`
- 与标题间距 8px

**标题**：
- 字号 `--text-md`（15px），字重 `--font-medium`
- 颜色 `--color-text-primary`
- hover 时颜色变 `--color-accent`
- 最多两行，超出 `text-overflow: ellipsis`

**摘要（一句话）**：
- 字号 `--text-sm`，颜色 `--color-text-secondary`
- 行高 `--leading-normal`
- 与标题间距 4px
- 最多两行省略

**元信息（时间）**：
- 字号 `--text-xs`，颜色 `--color-text-tertiary`
- 与摘要间距 8px
- 格式："2 小时前" / "昨天 14:30" / "5 月 10 日"
- 不显示秒级精度
- 实现一个 `relative_time(timestamp)` 工具函数

## 2.7 关键交互

### 切换订阅
- 点击左侧边栏订阅项 → 主区立即更新（无加载态）
- URL 同步 `/sub/<sub_id>`

### 新建订阅（模态框）
- 宽度 480px 居中，遮罩 `rgba(0,0,0,0.4)`
- 关键词输入框：单行 max 30 字符，字符计数右下角灰色
- 描述输入框：textarea min-height 100px，max 200 字符
- "创建订阅" 按钮靛蓝实心，关键词为空时禁用
- 创建后自动选中新订阅，主区显示"首次内容生成约需 10 分钟，去喝杯咖啡 ☕"空状态

### 编辑/删除订阅
- 顶部栏 `⋯` 菜单下拉
- 删除二次确认："确定删除「{关键词}」订阅？历史汇总将保留 7 天。"

### 手动刷新
- 顶部栏"刷新"按钮 → 旋转图标 + 文字"抓取中…"，禁用 30 秒
- 完成后顶部 toast："新增 {n} 条相关内容" 或 "暂无新内容"

### 深色模式切换
- 左侧边栏底部按钮点击切换
- 偏好存 localStorage（key: `radar-theme`，值: `light` / `dark`）

## 2.8 状态设计

### 空状态文案

| 场景 | 文案 |
|------|------|
| 无任何订阅 | 订阅你关心的关键词，让信息主动找你 |
| 当日无新内容 | 今天还没有相关内容 |
| 首次抓取等待 | 首次抓取约需 10 分钟，可以先去做别的 |
| 汇总无内容 | 昨日无重要进展 |

### 加载与错误
- 切换订阅：无加载态
- 页面初次加载：左侧边栏先出，主区显示 3-5 个灰色块骨架屏
- 手动刷新：按钮旋转
- API 失败：顶部红色 toast，3 秒消失
- 抓取失败：日志记录，前端不显眼提示

## 2.9 文案规范

**语气**：简洁、克制、专业、略带温度。不用感叹号，不用 emoji（除了空状态那个 ☕），不用"哦""啦""呀"。用"你"不用"您"。

**关键文案速查表**：

| 场景 | 文案 |
|------|------|
| 新建订阅按钮 | + 新建订阅 |
| 创建确认按钮 | 创建订阅 |
| 删除确认 | 确定删除「{关键词}」订阅？历史汇总将保留 7 天。 |
| 刷新成功 | 新增 {n} 条相关内容 |
| 刷新无新 | 暂无新内容 |
| 汇总段落标题 | 趋势 / 重点 / 值得关注 |
| 来源前缀格式 | [{source}] |
| 时间格式 | 2 小时前 / 昨天 14:30 / 5 月 10 日 |

## 2.10 前端验收清单（实现完成后逐项自检）

- [ ] 浅色 / 深色模式都正确，切换流畅，偏好持久化
- [ ] 左侧边栏选中态明显（2px 竖条 + 背景色）
- [ ] 单条信息 hover 有反馈，cursor: pointer
- [ ] 点击单条在新标签打开原文（不是本窗口跳转）
- [ ] 每日汇总卡片可折叠，折叠状态有记忆
- [ ] 新建订阅模态框，未填关键词时"创建"按钮禁用
- [ ] 字符计数实时更新
- [ ] 所有空状态都有对应文案，不出现 "undefined" 或英文兜底
- [ ] 1024px 宽度下布局正确，不出现横向滚动
- [ ] 字号、颜色、间距严格使用 CSS Variables，不写死值
- [ ] 没有使用任何外部图标库、CSS 框架、JS 框架
- [ ] 所有时间显示为相对时间（用 `relative_time` 函数）
- [ ] 来源标签为纯文本 `[来源]` 格式，不是 badge

---

# 第三部分：给 Agent 的执行清单

> 请按顺序执行，每完成一项向我汇报结果。遇到需要我决策的（比如账号注册需要我手机验证）就暂停等我。

## 任务 A：环境检查与搭建

- [ ] **A1** 检查我的机器是否已安装 Python 3.11+。已装则报告版本号，未装则给出安装指引（含 macOS / Windows 区分）
- [ ] **A2** 检查是否已安装 Git。未装则指导安装
- [ ] **A3** 检查是否已安装 Cursor。未装则给出下载链接（cursor.com）
- [ ] **A4** 在我的用户目录下创建项目文件夹 `radar/`，结构如下：
  ```
  radar/
    ├── src/
    │   ├── sources/        # 各信息源抓取脚本
    │   └── web/            # 前端 Flask 应用
    │       ├── templates/
    │       └── static/
    ├── data/               # SQLite 数据库与抓取数据
    ├── prompts/            # AI prompt 模板文件
    ├── logs/               # 运行日志
    ├── .env.example
    ├── .gitignore
    ├── requirements.txt
    └── README.md
  ```
- [ ] **A5** 在 `radar/` 目录下创建并激活 Python 虚拟环境（venv）
- [ ] **A6** 在 `requirements.txt` 中写入预期依赖并安装：
  ```
  feedparser
  requests
  beautifulsoup4
  openai
  python-dotenv
  schedule
  flask
  jinja2
  ```
- [ ] **A7** 初始化 Git 仓库，写好 `.gitignore`（必须包含 `.env`、`venv/`、`__pycache__/`、`*.db`、`data/`、`logs/`），完成首次 commit

## 任务 B：账号与 API Key 准备

- [ ] **B1** 检查我是否已有 DeepSeek API Key。没有则给我注册链接（platform.deepseek.com）和充值建议（首次充 ¥50 足够阶段一使用）。**这一步需要我亲自操作**
- [ ] **B2** 拿到 Key 后，指导我把它写入 `radar/.env` 文件（格式 `DEEPSEEK_API_KEY=xxx`），提醒我**永远不要把 .env 提交到 Git**
- [ ] **B3** 写一个 `src/test_llm.py`，调用 DeepSeek API 让它返回"Hello Radar"，验证 API 通了
- [ ] **B4** 检查我是否有 GitHub 账号。有则指导我新建 private 仓库 `radar`，把本地代码 push 上去

## 任务 C：数据库初始化

- [ ] **C1** 在 `src/db.py` 中实现 SQLite 数据库初始化脚本，按 1.6 的数据模型创建四张表
- [ ] **C2** 运行一次初始化，确保 `data/radar.db` 生成成功
- [ ] **C3** 写一个 `src/db_inspect.py`，可以列出所有表和当前行数

## 任务 D：信息源接入

- [ ] **D1** 在 `src/sources/` 下为 1.3 列表中的每个 RSS 源各写一个抓取函数（先实现 36氪、机器之心、量子位 这三个最简单的）
- [ ] **D2** 写 `src/fetch.py` 作为统一入口，调用所有源抓取最新内容并存入 `contents` 表，做好按 URL 去重
- [ ] **D3** 手动运行一次 `python src/fetch.py`，确认数据库里有几十条内容入库
- [ ] **D4** 把 arXiv、GitHub Trending、Hugging Face Papers 等剩余源也接入（可以分多次完成）

## 任务 E：AI 处理链路

- [ ] **E1** 把 1.7 的三个 Prompt 分别存为 `prompts/relevance.txt`、`prompts/summary.txt`、`prompts/digest.txt`
- [ ] **E2** 在 `src/ai.py` 中实现三个函数：`judge_relevance(content, sub)`、`generate_summary(content)`、`generate_daily_digest(sub, contents)`
- [ ] **E3** 写 `src/pipeline.py`：对每条新内容，遍历所有活跃订阅判断相关性，≥7 分则生成摘要并写入匹配表
- [ ] **E4** 写一个测试订阅（关键词：AI Agent，描述：我想看 AI agent 框架的技术进展、开源项目、论文，不想看融资和市场营销新闻）插入 subscriptions 表
- [ ] **E5** 跑一次完整 pipeline，确认匹配表里有结果

## 任务 F：每日汇总生成

- [ ] **F1** 写 `src/digest.py`，对每个活跃订阅生成"昨日汇总"并存入 `daily_digests`
- [ ] **F2** 手动运行一次，确认 `daily_digests` 表有数据

## 任务 G：定时任务

- [ ] **G1** 写 `src/scheduler.py`，用 `schedule` 库定义：每 30 分钟跑 `fetch.py + pipeline.py`，每天早 7:00 跑 `digest.py`
- [ ] **G2** 暂时**不要后台常驻**，先手动跑测试
- [ ] **G3** 在 `logs/` 目录下做好日志输出，至少记录每次抓取条数、AI 调用次数、错误信息

## 🎨 任务 I：前端实现（核心任务，严格按第二部分规范执行）

> ⚠️ **重要**：本任务的每一项都必须严格遵循"第二部分：前端与交互设计规范"的所有约束。完成后必须按 2.10 的验收清单逐项自检并向我汇报结果。

### I1：基础框架
- [ ] **I1.1** 创建 `src/web/app.py` Flask 入口，监听 5000 端口
- [ ] **I1.2** 创建 `src/web/templates/base.html`：实现整体骨架（左侧边栏 + 顶栏 + 主区），布局严格按 2.3
- [ ] **I1.3** 创建 `src/web/static/styles.css`：把 2.2 的所有 CSS Variables 完整写入 `:root`，深色模式变量放在 `[data-theme="dark"]` 下覆盖
- [ ] **I1.4** 创建 `src/web/static/app.js`：实现深色模式切换（持久化到 localStorage，key 为 `radar-theme`）

### I2：左侧边栏
- [ ] **I2.1** 按 2.4 实现边栏结构：顶部 logo 区、订阅列表、新建按钮、底部设置/主题切换
- [ ] **I2.2** 订阅项选中态：2px 强调色竖条 + `--color-accent-subtle` 背景 + `--font-medium`
- [ ] **I2.3** Hover 态：`--color-bg-tertiary` 背景
- [ ] **I2.4** 路由：点击订阅项跳转 `/sub/<sub_id>`

### I3：顶部栏
- [ ] **I3.1** 显示当前订阅关键词（`--text-lg` `--font-semibold`）
- [ ] **I3.2** 右侧"刷新"按钮（Unicode `↻` 图标），点击触发 fetch + pipeline，30 秒禁用防重复
- [ ] **I3.3** 右侧"更多"菜单（`⋯`），下拉"编辑订阅"、"删除订阅"

### I4：每日汇总卡片
- [ ] **I4.1** 按 2.6 实现卡片视觉：背景 `--color-bg-secondary`，圆角 `--radius-lg`，内边距 24px，无边框无阴影
- [ ] **I4.2** 三段结构（趋势/重点/值得关注），标题样式严格按规范
- [ ] **I4.3** 列表符号用 `•`（U+2022）
- [ ] **I4.4** 收起/展开按钮，状态持久化到 localStorage（key: `radar-digest-collapsed-{sub_id}`）
- [ ] **I4.5** 空状态："昨日无重要进展"

### I5：单条信息项（重点）
- [ ] **I5.1** 整行可点击，`target="_blank" rel="noopener"`，cursor: pointer
- [ ] **I5.2** Hover 背景 `--color-bg-tertiary`，标题颜色变 `--color-accent`
- [ ] **I5.3** 来源标签必须是**纯文本** `[机器之心]` 格式，不要做成 badge / pill
- [ ] **I5.4** 标题最多两行，超出省略
- [ ] **I5.5** 摘要最多两行，超出省略
- [ ] **I5.6** 时间显示用相对时间，实现 `relative_time(timestamp)` Python 工具函数

### I6：模态框（新建/编辑订阅）
- [ ] **I6.1** 宽度 480px 居中，遮罩 `rgba(0,0,0,0.4)`
- [ ] **I6.2** 关键词输入：单行，max 30 字符，右下角字符计数
- [ ] **I6.3** 描述输入：textarea，min-height 100px，max 200 字符，右下角字符计数
- [ ] **I6.4** "创建订阅"按钮：关键词为空时禁用（灰色），有值时靛蓝实心
- [ ] **I6.5** 创建后自动选中新订阅，显示"首次内容生成约需 10 分钟，去喝杯咖啡 ☕"

### I7：其他交互
- [ ] **I7.1** Toast 组件：顶部居中，3 秒自动消失，成功白底、失败红字
- [ ] **I7.2** 删除二次确认对话框，文案严格按 2.9 规范
- [ ] **I7.3** 骨架屏：页面初次加载时主区显示 3-5 个灰色块占位

### I8：验收
- [ ] **I8.1** 按 2.10 的验收清单逐项自检，输出一份 Markdown 自检报告
- [ ] **I8.2** 启动 `python src/web/app.py`，浏览器打开 localhost:5000，确认所有功能可用
- [ ] **I8.3** 浅色 / 深色模式分别截图给我看（如能力支持）

## 任务 H：文档与交付

- [ ] **H1** 完善 `README.md`，包含：
  - 项目简介
  - 目录结构说明
  - 如何启动（一步步命令）
  - 如何添加新订阅
  - 如何手动触发抓取与汇总
- [ ] **H2** 在仓库根目录创建 `NEXT_STEPS.md`，列出阶段二要做的事项
- [ ] **H3** 最终给我一份完成报告，包含：
  - 全部已完成的事项
  - 卡住或需要我介入的事项
  - 当前数据库已抓取条数、生成摘要条数、汇总条数
  - 前端实现的自检报告（任务 I8.1 的产出）

---

# 第四部分：协作规则（请 Agent 严格遵守）

1. **遇到需要扣费、注册账号、输入密码的环节，必须暂停等我**
2. **每完成一个大任务（A、B、C...），先汇报再继续下一个**
3. **代码必须多写注释，假设读者是不懂编程的产品经理**
4. **每次修改完代码必须运行一次确认能跑，不要交付未运行过的代码**
5. **重要节点提醒我手动 git commit**
6. **遇到选型分歧（比如选哪个库），先简短列出 2-3 个选项的优劣再推进，不要自作主张**
7. **AI 调用要做好错误处理**：API 失败、返回非 JSON、超时等情况都要 catch 住
8. **API 调用要控制成本**：阶段一总调用量限制在 ¥20 以内，超过提醒我
9. **前端实现必须严格按第二部分规范**：不要"我觉得这样更好看"，规范说什么就是什么。如果你认为规范有问题，先提出来等我决策，不要擅自改

---

**文档结束。Agent 请从任务 A1 开始执行。**
