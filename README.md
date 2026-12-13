# Store Guide

**面向零售场景的商品知识库**

使用 LangGraph 将商品手册和店铺指南处理成可检索的文档向量。上传页支持批量选择或拖放文件，每个导入任务都有独立的流程图，展示当前节点和已完成节点的耗时。

[快速开始](#快速开始) · [项目结构](#项目结构) · [界面展示](#界面展示) · [导入流程](#导入流程) · [API 接口](#api-接口) · [运行测试](#运行测试)

## 快速开始

**1. 安装依赖**

在项目根目录执行以下命令。

```sh
python -m pip install -r requirements.txt
```

**2. 配置环境**

首次启动时，将 [`.env.sample`](.env.sample) 复制为 `.env`，填写模型密钥、嵌入模型路径和存储连接信息。

| 用途 | 配置项 |
| --- | --- |
| 产品名识别与图片摘要 | `DEEPSEEK_API_KEY`、`DASHSCOPE_API_KEY` |
| 文档向量化 | `EMBEDDING_MODEL`，可指定本地 BGE-M3 模型路径 |
| 图片存储 | `MINIO_ENDPOINT`、`MINIO_ACCESS_KEY`、`MINIO_SECRET_KEY`、`MINIO_BUCKET` |
| 向量存储 | `MILVUS_URI`、`MILVUS_DATABASE` |
| 历史会话 | `POSTGRES_URI`、`CHAT_HISTORY_TURNS`（默认 6 轮） |

本地开发可用仓库里的 [Docker Compose 配置](docker-compose.yml) 启动 Milvus 及其依赖 MinIO、etcd，以及 PostgreSQL。

```sh
docker compose up -d standalone postgres
```

**3. 启动服务**

```sh
python -m uvicorn main:app
```

启动后打开[店铺指南](http://127.0.0.1:8000/)，在顶部导航切换「商品问答」和「文档导入」。可在 [Swagger UI](http://127.0.0.1:8000/docs) 调试接口。

## 项目结构

| 目录 | 职责 |
|---|---|
| `api/`、`schemas/` | FastAPI 路由、请求依赖、异常处理和接口数据结构 |
| `services/` | 调度导入和问答任务，管理会话 |
| `graphs/` | 编排导入与问答流程，定义各自的状态、节点和回调 |
| `domain/` | 会话、任务、进度等业务对象，以及商品确认与候选筛选规则 |
| `retrieval/` | 商品名检索，普通检索与 HyDE 共用的文档块混合检索 |
| `infrastructure/` | 模型加载、存储、MinerU 进度和 SSE 推送 |
| `core/`、`prompts/`、`utils/` | 公共配置、日志、异常、提示词和图片处理 |
| `static/` | 前端工作区、商品问答和文档导入，使用浏览器原生 ES 模块 |

从 [导入图](graphs/ingestion/graph.py) 和 [问答图](graphs/query/graph.py) 查看执行顺序。调整商品确认规则时，查看 [商品匹配](domain/item_matching.py)。调整多商品检索时，查看 [混合检索](retrieval/hybrid_search.py)。

模型在首次调用时加载，同一服务进程内复用。首次提问或导入可能需要等待本地模型加载。

### 前端结构

FastAPI 直接提供 [静态页面](static/index.html)，无需单独安装前端依赖或执行构建。[workspace.js](static/workspace.js) 负责标签切换和地址栏状态，[workspace.css](static/workspace.css) 定义通用样式。

- [chat/](static/chat/) 管理会话侧栏、对话渲染、SSE 和刷新后的任务恢复。
- [ingestion/](static/ingestion/) 管理批量上传、流程示意、任务轮询和进度卡片。
- [shared/](static/shared/) 提供两个页面共用的 HTTP 请求、菜单定位和标签页存储。

问答和导入各自的 `index.js` 负责协调页面操作，`api.js` 集中定义接口调用。切换标签时，进行中的问答和导入任务仍会接收进度。

## 界面展示

### 商品问答

![商品问答页面，展示历史会话、商品确认和图文回复](docs/images/query.png)

### 文档导入

![文档导入页面，展示批量上传、导入流程和任务进度](docs/images/import.png)

## 导入流程

| 文档格式 | 解析方式 |
| --- | --- |
| PDF（`.pdf`） | MinerU Advanced |
| Word（`.docx`） | MinerU Flash |
| Markdown（`.md`） | 直接读取 UTF-8 文本 |

```mermaid
flowchart LR
    parse["校验文件<br/>解析文档"] --> images["生成图片摘要<br/>上传图片"]
    images --> chunks["切分文档<br/>识别产品名称"]
    chunks --> vectors["生成向量<br/>写入 Milvus"]
```

图片保存在 MinIO，商品名称与文档块的向量写入 Milvus。任务状态和进度保存在服务进程内存中，重启后清空。单文件大小由 `MAX_FILE_SIZE` 控制。导入任务最多同时执行 `MAX_WORKERS` 个。保存文件中、排队中和执行中的任务共用 `MAX_IN_FLIGHT_TASKS` 个名额。名额用完时，上传接口返回 `ingestion_queue_full`。失败任务可通过上传接口重新提交，每次提交都会创建新的任务 ID。

## API 接口

接口前缀为 `/api/v1/ingestion`。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `POST` | `/tasks` | 上传一个文件，成功后返回 `task_id` |
| `GET` | `/tasks/{task_id}` | 查询任务状态和节点耗时 |
| `POST` | `/tasks/{task_id}/cancel` | 取消排队中的任务并移除任务记录 |
| `GET` | `/graph` | 获取导入节点、中文标签和连线 |

上传时使用 `multipart/form-data` 的 `file` 字段。将 `guide.pdf` 替换为本地文件路径，再用上传响应中的 `task_id` 查询进度。

```sh
API_URL=http://127.0.0.1:8000/api/v1/ingestion
curl -sS -F 'file=@guide.pdf' "$API_URL/tasks"

TASK_ID='替换为上传响应中的 task_id'
curl -sS "$API_URL/tasks/$TASK_ID"
```

应用响应统一返回 HTTP `200`，并在顶层提供 `code` 和 `message`。`code` 为 `success` 时表示操作成功。请求处理失败时，响应仅包含 `code` 和 `message`。已受理的导入任务执行失败时，查询响应仍会提供当时的状态和进度。

| 查询字段 | 含义 |
| --- | --- |
| `status` | `queued`（排队）、`running`（执行中）、`succeeded`（成功）、`failed`（失败） |
| `stage` | 当前执行或失败的节点 ID |
| `completed_nodes` | 已完成节点列表，每项包含 `name` 和 `duration_seconds`，列表长度即完成节点数 |
| `total_execution_seconds` | 已完成节点耗时之和，单位为秒 |

## 历史会话

问答页支持新建会话、切换会话和分页查看消息。点击新建会话会打开空白对话页，发送首条问题时才由后端创建会话。服务启动时会检查并创建会话表。PostgreSQL 保存每轮原始提问、Markdown 答案、`session_id`、`task_id` 及时间。商品识别读取最近 `CHAT_HISTORY_TURNS` 轮供模型理解追问，页面可以翻看更早的记录。

会话按浏览器 Cookie 归属。同一浏览器可在刷新页面或重启服务后继续访问历史，跨浏览器或设备需要另接账号系统。通过接口调试时，同一客户端需保留返回的 Cookie。

问答接口前缀为 `/api/v1/query`。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `POST` | `/turns` | 提交首条问题，返回 `task_id` 和 `session_id`，由后台创建会话并执行查询 |
| `GET` | `/sessions` | 列出该浏览器的会话，支持 `limit` 和 `offset` |
| `PATCH` | `/sessions/{session_id}` | 更新当前用户的会话名称，请求体包含 `title` |
| `DELETE` | `/sessions/{session_id}` | 删除当前用户的会话及其全部问答记录 |
| `GET` | `/sessions/{session_id}/turns` | 读取问答记录，用 `next_before_id` 请求更早的记录 |
| `POST` | `/sessions/{session_id}/turns` | 在已有会话中提交问题，返回 `task_id` 和 `session_id` |
| `GET` | `/tasks/{task_id}` | 用任务编号订阅执行状态与答案预览 |

提问时请求体只需提供 `question`。后端返回任务和会话编号，随后由 FastAPI 的 `BackgroundTasks` 执行查询。前端按会话管理任务，用 `task_id` 订阅或重连状态流。状态流以 `status` 事件推送 JSON，包含 `code`、`message`、`task_id` 和 `status`。成功事件包含完整的 `turn`。成功或失败后服务端结束事件流。

不同会话可以同时提问，同一会话一次只生成一条回复。切换或新建会话时，原会话继续生成，切回即可查看最新进度和已生成的内容。

提问接口返回后，前端将会话编号、任务编号、问题和首轮标记保存在当前标签页的 `sessionStorage` 中。刷新问答页面时会自动重新订阅各会话的 SSE，恢复回答进度。任务结束后清除对应缓存。任务过期或服务重启时，前端会从会话记录中查找已保存的回答，未完成的问题需要重新发送。

查询节点通过 LangGraph 自定义事件更新进度。模型片段到达后，SSE 用 `answer_preview` 事件推送正文。载荷包含 `text` 和 `append`，每次连接的首个预览替换当前文本，后续预览追加正文。查询图保存答案并执行完成后，成功状态携带含 Markdown 和图片的最终 `turn`，前端用它替换预览。

SSE 返回的最终回复和历史消息都包含 `answer_type`。前端将 `item_clarification` 渲染为候选商品卡片，将 `text` 按普通 Markdown 展示，包括需要用户补充商品信息的提示。

任务状态由当前进程维护，部署问答服务时使用单个 Uvicorn worker。任务状态过期或服务重启后，已保存的答案仍可从历史会话读取。

删除会话时，PostgreSQL 在同一事务中删除会话和对应的问答记录。会话正在生成回复时返回 `query_in_progress`，待生成结束后可重试。

## 运行测试

在项目根目录执行 `pytest` 默认只运行离线单元测试。

| 命令 | 范围 |
|---|---|
| `pytest` | 文件校验、Markdown 切分 |
| `pytest tests/integration` | 服务连接、模型调用、存储和检索节点 |
| `pytest tests/e2e` | 完整导入图和问答图 |
| `pytest tests` | 全部测试 |

集成和端到端测试使用真实服务，部分用例会调用付费模型 API。未配置 `NEO4J_URI` 或 `TAVILY_API_KEY` 时，跳过对应的可选用例。

`tests/fixtures/` 下的文档、Markdown 和切片仅供读取。涉及写入的用例会创建独立的 Milvus 集合或 MinIO 桶，结束后自动清理，需要相应的创建和删除权限。检索测试自行准备 RS-12 数据，可以单独执行。

## 相关文档

- [MinerU 安装与使用](docs/MinerU安装使用.md)
- [Hugging Face 模型下载](docs/Hugging%20Face模型下载.md)
