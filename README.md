# 拾光市集

一个可以在本地跑起来的小型商城，包含买家端和店铺后台。前端用 Vue 3，后端用 FastAPI，商品、订单和店铺规则存放在 MySQL。

我把商城里的问答分成了两个入口。「待发货还能取消吗？」可以直接查店铺规则，点开引用就能核对原文。「我刚买的耳机发货了吗？」则需要登录后查本人的订单。这样即使没有配置大模型，买家也能查规则，照常下单。

[快速启动](#快速启动) · [系统架构](docs/ARCHITECTURE.md) · [模型配置](docs/AI.md) · [接口文档](server-python/docs/openapi.json)

![买家端购物指南展示答案与原文](docs/buyer-guide.png)

## 可以用它做什么

- **逛店**　按分类和价格选商品，上传图片找相似款，选规格、用券结算，在订单页跟踪发货和收货。支付流程为本地模拟。
- **管店**　维护商品、库存和优惠券，在知识库里发布店铺规则。运营助手可以起草下架、发货等操作，由发起人核对后确认或取消。
- **排查问答问题**　在后台查看检索结果、用户反馈、调用耗时和 Token 用量。也可以用同一组问题和资料比较两版提示词。

<details>
<summary>查看图片搜索和后台监控截图</summary>

![上传耳机照片后返回的商品](docs/image-search.png)

![后台查看问答请求和检索评测](docs/ai-monitor.png)

</details>

## 快速启动

需要 PowerShell 7.2+、Docker Linux 容器引擎和支持 `up --wait` 的 Compose v2 或以上。以下命令从本目录执行。首次构建需联网拉取镜像及依赖，前端在容器内构建。

```powershell
pwsh -File scripts/demo.ps1
```

打开 [商城](http://127.0.0.1:18080/) 或 [管理后台](http://127.0.0.1:18080/admin/login)。演示账号只用于本机开发种子库。

| 角色 | 账号 | 密码 |
| --- | --- | --- |
| 买家 | 13800004210 | 123456 |
| 管理员 | admin@shiguang.com | admin123 |
| 超级管理员 | super@shiguang.com | super123 |

脚本使用独立的 shiguang-demo 项目和命名卷，首次生成已被 Git 忽略的 `.env.demo`。保留此文件以便连接原数据卷。它与本地开发的 `server-python/.env` 分开。默认只绑定本机 Web 18080 和 Kafka 19092，可传入 `-Port 18081 -KafkaPort 19093` 改端口。

```powershell
pwsh -File scripts/demo.ps1 check    # 生成缺失的演示配置，检查引擎、Compose 和端口
pwsh -File scripts/demo.ps1 status
pwsh -File scripts/demo.ps1 logs
pwsh -File scripts/demo.ps1 stop     # 停止演示项目，保留数据卷
```

### 按需开启 AI 能力

- 默认可试购物流程、BM25 检索、原文摘录与 12 题检索评测。演示配置没有云模型密钥。
- 对话、专家分派、文案改写和回答评测需要在对应环境文件填写 `DEEPSEEK_API_KEY` 后重新启动。请求会发送到配置的模型服务，可能产生费用。
- 语义检索、重排和图片检索需要本地权重。在 `server-python` 下依次运行 `uv sync --locked`、`uv run python -m scripts.fetch_guide_models`、`uv run python -m scripts.fetch_vision_models`。演示容器只读挂载 models 目录。下载后重启服务以清除加载缓存。
- [MCP 接入](docs/MCP.md)使用独立 stdio 进程。外部客户端可调用两个公开查询工具。

## 本地开发

准备 Node.js 24、pnpm 12、Python 3.13、uv 和 MySQL 8。首次将 `server-python/.env.example` 复制为 `server-python/.env`，填写 MySQL 密码和 JWT_SECRET。下方第一条命令可生成 JWT_SECRET，请将结果保存在本机配置中。

```powershell
python -c "import secrets,base64; print(base64.b64encode(secrets.token_bytes(48)).decode())"
pnpm install --frozen-lockfile
uv sync --locked --directory server-python
pnpm server:python
# 在另一个终端运行
pnpm dev
```

打开 [本地前端](http://localhost:5273/)，Vite 代理到 8080。后端启动时运行 Alembic 和可选种子。开发库账号需要对应库建库和迁移权限。Redis、Kafka 可留空。更多配置见 [后端手册](server-python/README.md)。

## 测试

```powershell
pnpm build
node --test scripts/test-guide-stream.mjs scripts/test-knowledge.mjs scripts/test-vision.mjs
Set-Location server-python
uv run pytest
uv run python scripts/export_openapi.py --check
uv run python -m scripts.bench_ai
```

pytest 使用独立 MySQL 测试库。离线压测通过 ASGI 调用购物指南，模型延迟由脚本模拟。完整验收需要额外的本地模型，详见 [验收报告](docs/ACCEPTANCE.md)。历史业务脚本会重置演示数据，请先阅读 [业务联调手册](docs/COMMERCE.md)。

## 开发笔记

我在处理取消订单的问题时保留了一条限制。只有几组固定的公共问法可以复用回答。「已发货」和「待发货」只差一个字，处理方式却不同，所以带订单状态的问题每次都重新检索。具体规则见 [faq.py](server-python/app/modules/ai/faq.py)。

- [商品、规则和库存查询如何分工](docs/AI.md#多任务协作)
- [检索实验](docs/AI.md#复现实验) · [回答评测](docs/AI.md#回答评测) · [缓存与调用预算](docs/AI.md#缓存与调用预算)
- [业务联调](docs/COMMERCE.md) · [持续集成](.github/workflows/ci.yml)

演示部署使用单节点基础设施、单个 API 工作进程和公开测试账号。请勿直接对公网开放。历史 Java 实现保存在 server-java，当前开发与部署使用 server-python。
