# store-guide
AI Product Knowledge Hub for Retail

## 启动导入 API

安装 `requirement.txt` 中的依赖，并按 `.env.sample` 配置模型、MinIO 和 Milvus。支持 PDF（`.pdf`）、Word（`.docx`）和 UTF-8 Markdown（`.md`）。

```sh
python -m uvicorn api.main:app
```

上传和查询均返回 HTTP `200`，响应顶层包含 `code` 和 `message`。前端用 `code == "success"` 判断成功。上传成功时还会返回 `task_id`。

```sh
curl -i -F "file=@guide.pdf" http://127.0.0.1:8000/api/v1/ingestion/tasks
```

将上传响应里的 `task_id` 设为 `TASK_ID` 后查询状态。

```sh
curl "http://127.0.0.1:8000/api/v1/ingestion/tasks/${TASK_ID}"
```

任务经历 `queued`、`running`，最后进入 `succeeded` 或 `failed`。查询响应提供 `stage` 和 `completed_nodes`。每个已完成节点包含 `name` 和 `duration_seconds`。用 `completed_nodes` 的长度获取已完成节点数。`total_execution_seconds` 是已完成节点耗时的累计值，单位为秒。导入失败时，`code` 和 `message` 提供失败原因，响应仍包含任务状态和进度。

请求本身发生异常时，响应只包含 `code` 和 `message`。
