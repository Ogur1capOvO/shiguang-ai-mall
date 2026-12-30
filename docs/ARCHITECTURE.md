# 从用户请求到业务操作

## 系统边界

```mermaid
flowchart LR
  B[买家 · Vue] --> N[Nginx]
  A[运营后台 · Vue] --> N
  N -->|HTTP / SSE| F[FastAPI · 身份和限流]
  F --> O[订单、商品与账户服务]
  F --> S[LangGraph 主管]
  F --> G[购物指南]
  F --> V[CLIP 图片搜索]
  S --> P[商品专家]
  S --> K[规则专家]
  S --> I[运营专家]
  S -->|仅管理员| D[待确认草案]
  P --> O
  I --> M[(MySQL)]
  K --> R[混合检索]
  G --> R
  R --> M
  R -.可选.-> X[(sqlite-vec)]
  S --> L[兼容 OpenAI 协议的模型服务]
  G --> L
  V --> M
  O --> M
  D --> M
  F --> C[(Redis 缓存与限流)]
  O --> E[Kafka 订单事件]
  T[外部 MCP 客户端] -->|stdio| U[本机只读工具]
  U --> R
  U --> O
```

Nginx、API、MySQL、Redis、Kafka 是五个 Compose 服务。专家是同一进程中按需执行的子图，模型权重通过只读目录挂载。MCP 需要独立启动，使用自己配置的数据库连接。Redis 负责共享的通用缓存和限流，指南同义问答保存在各 API 进程的内存中。

## 买家问「待发货还能撤单吗」

```mermaid
flowchart TD
  Q[问题和当前已发布语料] --> H{公共意图缓存命中?}
  H -->|是| Y[返回可引用的最终答案]
  H -->|否| B[BM25 关键词召回]
  B -->|启用本地模型| V[BGE 向量召回]
  B --> R[RRF 融合]
  V --> R
  R --> T[可选交叉编码器重排]
  T --> C{证据足够?}
  C -->|否| Z[提示资料不足]
  C -->|是| G[依据候选片段生成 JSON]
  G --> J{格式与引用校验}
  J -->|合法| Y
  J -->|空答案| Z
  J -->|异常| A[显示原文摘录]
  C -->|未配置密钥且有证据| A
```

这个问题带有订单状态，不在公共缓存白名单。缺少 BGE 时只走 BM25。混合检索将向量前四与关键词排名按 1/(60+排名) 累加，取最多五条送重排，最终最多三条。流式 preview 是草稿，前端以 done 为准。服务端从命中文档补回原文与路径，拒绝模型提供的越界引用。引用 ID 合法仍可能出现错误解读。

代码可从 [入口](../server-python/app/modules/ai/router.py) 追到 [检索](../server-python/app/modules/ai/retrieval.py)、[生成](../server-python/app/modules/ai/guide.py) 和 [监控](../server-python/app/modules/ai/metrics.py)。

## 管理员请求下架商品

```mermaid
sequenceDiagram
  actor Admin as 管理员
  participant Agent as 运营助手
  participant API as 审批服务
  participant DB as MySQL
  Admin->>Agent: 为选定商品生成下架草案
  Agent->>DB: 保存操作参数、发起人、失效时间和 pending
  Agent-->>Admin: 展示草案，等待人工选择
  Admin->>API: 发送令牌和批准决定
  API->>DB: 校验发起人、状态与有效期
  alt 取消
    API->>DB: 仅将 pending 更新为 cancelled
  else 确认
    API->>DB: 条件更新 pending 为 confirmed 并提交
    alt 抢占成功
      API->>DB: 调用商品服务并记录执行结果
    else 已被处理
      API-->>Admin: 409 拒绝重复执行
    end
  end
```

[审批实现](../server-python/app/modules/ai/actions.py) 只允许已登记的方法。模型看到摘要，令牌留给前端。确认状态先提交，执行结果后写入。如果进程中断，需核对 confirmed 且缺少执行时间的草案与实际业务状态，避免直接重放。后续可增加业务幂等键和对账任务。

## 部署取舍

单工作进程减少了迁移竞争和模型内存占用。扩容前应独立运行迁移、核对定时任务和消费者分工，再压测模型推理、数据库连接池与缓存命中。sqlite-vec 当前采用精确扫描，适合小语料。模型服务的 Token 上报可能缺失，费用阈值仅约束下一次调用。

