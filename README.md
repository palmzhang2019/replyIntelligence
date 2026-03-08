# YouTube 自动回复 AI Agent

基于 RAG + 策略引擎的 YouTube 评论自动回复系统：评论拉取、内容分类、fan_score 优先级、1/3 greeting 抽样、RAG 问答、人工审核与完整审计日志。

## 功能概览

- **评论拉取**：通过 YouTube Data API v3 拉取视频评论并入库
- **内容分类**：greeting / joke / question / attack / spam / unknown
- **策略引擎**：按来源（评论/私信）、分类、fan_score、review_mode 决定 reply / skip / review / log_only
- **RAG 问答**：口播稿导入 → 切块 → 向量检索 → 生成简短回答
- **人工审核**：默认 review_mode 开启，回复候选需审核通过后才发送
- **Spam 日志**：广告/引流类评论只记录日志，不回复

## 技术栈

- Python 3.11+ / FastAPI / SQLAlchemy (async) / PostgreSQL
- Chroma 向量库 / sentence-transformers 或 OpenAI Embeddings
- YouTube Data API v3（评论）；私信接口预留（官方暂无 API）

## 环境准备

1. 创建虚拟环境并安装依赖（若尚未创建）：

```bash
# 在项目根目录下
python -m venv .venv

# 激活虚拟环境
.venv\Scripts\activate   # Windows
# source .venv/bin/activate   # Linux / macOS

# 在虚拟环境中安装依赖
pip install -r requirements.txt
```

后续运行项目、执行脚本或测试时，请先激活 `.venv` 再操作。

2. 复制 `.env.example` 为 `.env` 并填写：

- `DATABASE_URL`：PostgreSQL 连接串（asyncpg）
- `YOUTUBE_API_KEY`：YouTube Data API v3 密钥
- `REVIEW_MODE`：是否开启人工审核（默认 true）
- 可选：`OPENAI_API_KEY`、`EMBEDDING_MODEL`、`CHROMA_PERSIST_DIR`、`GREETING_SAMPLE_SALT`

3. 数据库迁移：

```bash
# 使用 Alembic（推荐）
alembic upgrade head

# 或仅建表（开发）
python -m scripts.init_db
```

## 运行

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- 健康检查：`GET /api/health`
- 拉取评论并跑 pipeline：`POST /api/comments/sync`（body: video_id, channel_id, video_title 等）
- 仅跑 pipeline：`POST /api/comments/pipeline?limit=50`
- 待审核列表：`GET /api/comments/candidates`
- 通过/驳回：`POST /api/comments/candidates/{id}/approve`，`POST /api/comments/candidates/{id}/reject`
- Spam 日志：`GET /api/audit/spam`
- 回复发送日志：`GET /api/audit/reply-logs`
- 导入口播稿：`POST /api/transcripts/import`（form: external_video_id, channel_id, video_title, file）或 `POST /api/transcripts/import/text`（JSON body）

## 命令行脚本

- 一次性同步指定视频评论并跑 pipeline：

```bash
python -m scripts.run_sync_once <video_id> <channel_id> [video_title]
```

## MVP 完成标准

- 能自动同步评论
- 能判断 greeting / joke / question / attack / spam / unknown
- 能对 question 走 RAG
- 能对 greeting 按 1/3 规则抽样回复
- 能对高 fan_score 用户优先处理
- 能对 spam 写入日志
- 能在 review_mode 下进入人工审核
- 能保留发送记录和审计记录

## 风险与扩展

- **YouTube 私信**：官方无收件箱 API，`dm_ingestor` 为抽象占位，便于后续扩展
- **API 配额**：注意 YouTube API 每日配额，可配置拉取频率与每视频条数
- 扩展 TikTok / X / Instagram：在 `app/services/` 下新增对应 ingestor，统一写入 `messages` 表并复用 classifier、policy_engine、reply_generator、audit

## 测试

```bash
pytest tests/ -v
```

## 项目结构

- `app/`：FastAPI 应用、API、core 配置与常量、db 模型与会话、services（各业务模块）、prompts、tasks
- `tests/`：单元与集成测试
- `scripts/`：init_db、run_sync_once 等
- `data/`：口播稿示例、Chroma 持久化目录
