# MCP 与持久化向量检索

在 server-python 目录运行 `uv sync --locked`。按项目启动说明配置 .env，首次启动后端完成 MySQL 迁移和演示数据初始化。MCP 进程直接读取同一数据库，可独立于 Web 服务运行。

## 给本地 AI 客户端添加工具

以下是支持 mcpServers 配置的客户端示例。将 --directory 后的值换成本机后端绝对路径，确保客户端能找到 uv。stdio 由客户端启动，未开放网络端口。

```json
{
  "mcpServers": {
    "shiguang": {
      "command": "uv",
      "args": ["--directory", "D:/projects/shiguang-ai-mall/server-python", "run", "--locked", "python", "-m", "app.mcp_server"]
    }
  }
}
```

| 工具 | 示例输入 | 返回内容 |
| --- | --- | --- |
| search_products | `{"keyword":"耳机","max_price":350,"limit":1}` | 在售且有库存的商品、价格和库存，最多 10 条 |
| search_guide | `{"question":"怎样取消订单？"}` | 检索路径与已发布原文，包括标题和片段 ID |

只向可信客户端提供工具。客户端可能把查询结果发给其模型供应商。服务自身无需调用云模型，不提供订单、账号或写操作。商城内置 Agent 继续直接调用业务函数。

## 开启持久化向量检索

按 [模型安装说明](AI.md) 安装 BGE 模型。将以下两行写入后端 .env，重启后端和 MCP 客户端。

```dotenv
GUIDE_HYBRID=true
GUIDE_VECTOR_PATH=vectors/guide.db
```

默认路径为空，使用内存索引。启用后首次检索或后台重建会创建文件。请为不同环境和 MySQL 库分配独立路径，存放在静态资源目录之外。该文件仅保存片段 ID、摘要和向量，可从 MySQL 与内置指南重建。

查询按本次读取的已发布语料同步索引。标题、片段内容或模型版本变更会触发重新编码，缺失的片段会删除。sqlite-vec 在同一事务中计算余弦距离，取前 4 条候选，再与 BM25 排名融合并重排。向量库查询失败时回退到内存索引，本地模型不可用时使用 BM25。

这里采用精确扫描，每次查询都要核对全量片段，写事务会串行执行。适合本机演示和小型知识库，大规模并发场景尚未压测。

## 验证

在 server-python 目录执行以下命令，第一条使用项目测试库和实际 stdio 子进程，第二条使用独立临时库和本地模型。

```powershell
uv run pytest tests/test_mcp_vectors.py tests/test_guide.py --no-cov
uv run python -m scripts.accept_ai
```

重点检查工具列表、结构化返回、超限参数拒绝、向量复用、片段更新与删除，以及验收输出中的 `PASS sqlite-vec persisted knowledge chunk`。
