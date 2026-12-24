# 面试题与线上故障调研结果（2026-12-24）

没有改动仓库里的任何文件。频率全部按"我实际读到正文的独立来源数"计，只在搜索摘要里见到的另外标"摘要"。VLM 和文生图两块的真实面经很薄，排名只能当参考（见第 4 节）。

## 0. 来源编号

每条后面的 S / P 编号对应这里的 URL。

**面试类，读到正文的 23 个**
- S1 阿里云《65 题 AI Agent 全栈面试》，自称 2026 春招面经：https://developer.aliyun.com/article/1739618
- S2 掘金《2026 最新 AI agent 面试（0）概述篇》，66 题，逐题标公司：https://juejin.cn/post/7662545137146511402
- S3 CSDN《2026 大厂 AI Agent 高频面试题》，12 题：https://adg.csdn.net/6a7dd261662f9a54cb9c6c2d.html
- S4 GitHub amitshekhariitbhu/ai-engineering-interview-questions（英文题库，读了前 10 万字符）：https://github.com/amitshekhariitbhu/ai-engineering-interview-questions
- S5 GitHub KalyanKS-NLP RAG 题库，105 题：https://github.com/KalyanKS-NLP/RAG-Interview-Questions-and-Answers-Hub
- S6 VLM 面试 Cheat Sheet，25 题，页面没写题目出处：https://wanshuiyin.github.io/ARIS-in-AI-Offer/tutorials/vlm_multimodal_tutorial.html
- S7 阿里云《大模型面经：任务、clip、diffusion》，2025-07：https://developer.aliyun.com/article/1671349
- S8 牛客《大模型应用面经合集（已拿 offer）》，27 题，2025-08：https://www.nowcoder.com/feed/main/detail/0503d45073494879bbe91f5fccd6efbe
- S9 牛客 腾讯/百度面经总结，8 帖，2026-04：https://www.nowcoder.com/discuss/878600528970735616
- S10 牛客"大模型面经"话题页（网易、B 站、字节、百度、美团、中科闻歌等算法岗帖，2025）：https://www.nowcoder.com/creation/subject/8603768d1f224b6bbaa48c6b32880a1a
- S11 牛客 小鹏大模型实习，2025-11：https://www.nowcoder.com/feed/main/detail/187408f8834a4a01bdab5955fcca00d6
- S12 牛客 蚂蚁大模型，2025-12：https://www.nowcoder.com/feed/main/detail/2b27dfe1f1ab4efa87eb0aea70ffdc20
- S13 扩散模型面试 Cheat Sheet，25 题，没写出处：https://wanshuiyin.github.io/ARIS-in-AI-Offer/tutorials/diffusion_foundations_tutorial.html
- S14 CSDN 转载 字节 AML 大模型算法岗（多模态），2026-08：https://deepseek.csdn.net/6a7dc6c410ee7a33f29aa715.html
- S15 techinterview.org《What applied-AI engineer interviews test in 2026》：https://www.techinterview.org/post/3233476824/ai-engineer-interview-rag-agents-evals/
- S16 牛客《AI 岗 Agent 这 8 个问题快被问烂了》，作者自称翻了几十篇面经，没给统计：https://www.nowcoder.com/discuss/950446514847940608
- S17 牛客《16 道 Agent 面试题》：https://www.nowcoder.com/discuss/909465064803995648
- S18 牛客 小红书 AI Agent 开发一面，2026-08：https://www.nowcoder.com/discuss/919617105761165312
- S19 牛客 月之暗面 Agent 开发一面，2026-07（另一帖 https://www.nowcoder.com/discuss/909210322701942784 是同一场，只算一个来源）：https://www.nowcoder.com/discuss/922643334898647040
- S20 牛客 快手面经总结，10 帖，2026-04 至 05：https://www.nowcoder.com/discuss/882573284426932224
- S21 GitHub WeThinkIn/AIGC-Interview-Book（5.5k star；读了 README、多模态 3 个文件、AI 绘画 4 个文件的题目目录）：https://github.com/WeThinkIn/AIGC-Interview-Book
- S22 GitHub wdndev/llm_interview_note（15.5k star，只读了目录）：https://github.com/wdndev/llm_interview_note
- S23 CSDN 小米多模态算法工程师面经，2026-01：https://gitcode.csdn.net/69c3b08a0a2f6a37c59a3e2d.html

**故障类，读到正文的 11 个**
- P1 Arize《Why AI Agents Break》，2026-01，8 类故障，自称基于大量线上 trace：https://arize.com/blog/common-ai-agent-failures/
- P2 掘金《生产环境 Agent 实战：4 个真实踩坑场景》，2026-06：https://juejin.cn/post/7649293911445520399
- P3 阿里云《10 万文档 RAG 落地实战》，2026-01：https://developer.aliyun.com/article/1707263
- P4 dev.to《7 Production RAG Mistakes》，2026-04：https://dev.to/aashir04m/7-production-rag-mistakes-i-made-and-how-to-fix-them-26jl
- P5 dev.to《RAG in production: the failure modes…》，2026-06：https://dev.to/mridul_nagpal_e33b6be1260/rag-in-production-the-failure-modes-nobody-warns-you-about-62i
- P6 dev.to《5 AI Agent Failures in Production》，2026-03：https://dev.to/nebulagg/5-ai-agent-failures-in-production-and-how-to-fix-them-2nm0
- P7 dev.to《The 7 AI Agent Failures…》，2026-03：https://dev.to/utibe_okodi_339fb47a13ef5/the-7-ai-agent-failures-youll-never-see-coming-until-they-hit-production-fg8
- P8 UpGuard MCP 安全事件汇总，6 起：https://www.upguard.com/blog/mcp-security-incidents
- P9 人人都是产品经理《Agent 工具调用的 5 个坑》，2026-09：https://www.woshipm.com/ai/6468071.html
- P10 arXiv《Measuring Agents in Production》，只读摘要；20 个案例加 86 人问卷：https://arxiv.org/abs/2512.04123
- P11 arXiv《Failure Modes in LLM Systems》，只读摘要：https://arxiv.org/abs/2511.19933

**只在搜索摘要里见到、没读正文的**
- Q1 流式：https://redis.io/blog/streaming-llm-responses 、https://tianpan.co/blog/2025-11-07-streaming-ai-applications-production （后者抓取超时）
- Q2 限流与重试：https://dev.to/aakash_gour/rate-limiting-llm-apis-in-production-patterns-that-dont-lose-your-data-2g18
- Q3 结构化输出：https://towardsdatascience.com/your-json-is-valid-but-your-data-is-wrong-five-failure-modes-llm-structured-outputs-wont-catch/
- Q4 模型升级回归：https://arxiv.org/abs/2311.11123 、https://latitude.so/blog/catch-prompt-regressions-after-model-updates
- Q5 prompt cache：https://arxiv.org/abs/2601.06007 、https://dev.to/speed_engineer/your-ai-agents-bill-tripled-overnight-the-prompt-cache-broke-not-the-model-32b2
- Q6 提示注入：https://www.kaspersky.com/blog/ai-agents-under-attack-2026-incidents/56169/
- Q7 VLM 文档抽取：https://www.llamaindex.ai/blog/llm-ocr 、https://arxiv.org/abs/2506.20168
- Q8 RAG 线上事故（中文）：https://gitcode.csdn.net/6a0ef6c0662f9a54cb762362.html
- Q9 烧钱循环：https://dev.to/gabrielanhaia/tool-calling-loops-the-bug-that-burns-4000-overnight-and-the-7-line-fix-pp1
- Q10 牛客多模态和 AIGC 帖，正文抓不到，只有摘要：
  - 影石一面：https://www.nowcoder.com/discuss/858836573159206912
  - 淘天多模态：https://www.nowcoder.com/feed/main/detail/9a46afc53a6843ce8b7bd28eed3ca3f6
  - 字节多模态：https://www.nowcoder.com/feed/main/detail/8fcf609e1034407488070e4b5b6ed76e
  - AIGC 视觉大模型面经汇总：https://www.nowcoder.com/discuss/730099920601907200

## 1. 面试题 Top 40

频率标签：很高 = 8 个以上来源，高 = 5 到 7 个，中 = 2 到 4 个（满分 23）。

| # | 题目（常见问法） | 主题 | 频率与依据 | 典型追问 | 来源 |
|---|---|---|---|---|---|
| 1 | 讲一下 RAG 的完整流程，它为什么能减少幻觉 | RAG | 很高，9 个 | 检索不到或知识库没结果怎么办；最难的环节是哪 | S8 S11 |
| 2 | Agent 的记忆怎么设计，长短期记忆各怎么实现 | Agent | 很高，9 个 | 短期什么时候转长期；每轮都注入吗；新旧记忆冲突怎么办 | S19 S20 |
| 3 | Embedding 怎么选，向量相似度怎么算，向量库索引（HNSW 与 IVF）怎么选 | RAG | 很高，9 个 | 余弦和欧氏距离在工程上差在哪；维度为什么选 1024 | S19 S20 |
| 4 | 文档怎么切分，chunk 大小和重叠怎么定，怎么避免语义被切断 | RAG | 很高，8 个 | 表格和 PDF 怎么切；切太大或太小各有什么后果 | S8 S5 |
| 5 | 上下文快满了怎么办，压缩什么时候触发、怎么做 | Agent / 上下文 | 很高，8 个 | 摘要是叠加还是重算；原始上下文还留不留；阈值怎么定 | S19 S20 |
| 6 | 大模型为什么会幻觉，工程上怎么缓解 | 基础 / RAG | 很高，8 个 | 有了正确上下文还幻觉怎么办；怎么让模型说"不知道" | S20 S10 |
| 7 | 怎么量化评估 RAG 的检索效果和回答效果 | 评估 | 很高，8 个 | Recall@k、MRR、NDCG 怎么选；faithfulness 怎么测；LLM 当裁判有什么偏差 | S8 S5 |
| 8 | 讲 Transformer 和自注意力：Q、K、V 是什么，为什么除以 √d_k | 基础 | 很高，8 个 | 手写多头注意力；训练为什么要 mask；FFN 的作用 | S10 S20 |
| 9 | 微调有哪些方案，LoRA 的原理是什么 | 微调 | 很高，8 个 | rank 和 alpha 怎么设；全参还是 LoRA 怎么判断；灾难性遗忘怎么办 | S9 S10 |
| 10 | 多 Agent 系统怎么设计和编排，什么时候该从单体拆成多体 | Agent | 很高，8 个 | 中心化还是对等；并发的性能问题；共享记忆还是各自独立 | S9 S18 |
| 11 | Function Calling 的原理和完整流程；模型是怎么学会调工具的 | 工具调用 | 高，7 个 | 模型为什么不直接调 API；并行调用怎么管；怎么知道该调哪个 | S8 S20 |
| 12 | ReAct 是什么、怎么实现；和 Plan-and-Execute、Reflection 怎么选 | Agent | 高，7 个 | Planner、Executor、Critic 各做什么；循环什么时候停 | S18 S2 |
| 13 | MHA、MQA、GQA 的区别，为什么要改 | 基础（算法岗偏多） | 高，7 个 | 多头注意力开销大怎么解决；FlashAttention | S12 S11 |
| 14 | DPO、PPO、GRPO 的原理和区别 | 训练对齐（算法岗） | 高，7 个 | 写 DPO 的 loss；beta 起什么作用；做完 SFT 为什么还要 RL | S11 S12 |
| 15 | Skill 是什么、怎么渐进式披露；怎么理解 Harness；讲讲 Claude Code 的架构 | Agent 工程（2026 新题） | 高，7 个，全部是 2026 年的来源 | Skill 和 MCP 的区别；CLAUDE.md 怎么维护 | S20 S19 |
| 16 | MCP 是什么，和 Function Calling 有什么区别，解决什么痛点 | 工具调用 / MCP | 高，6 个；多篇称"最热考点" | Host、Client、Server 的角色；通信方式；和 A2A 的关系 | S8 S3 |
| 17 | 向量检索和 BM25 的区别，为什么要混合检索，多路召回怎么做 | RAG | 高，6 个 | 结果怎么融合；query 改写和 HyDE；什么场景不该用向量检索 | S12 S8 |
| 18 | Agent 死循环怎么防；工具调用失败或超时怎么重试和降级 | Agent / 生产 | 高，6 个 | 重试安全吗；涉及资金的场景怎么保证不重复执行 | S9 S3 |
| 19 | temperature、top-p、top-k 各是什么，怎么搭配 | 基础 | 高，6 个 | 贪心和 beam search 的区别；复读机问题怎么解 | S11 S8 |
| 20 | 为什么主流大模型都是 Decoder-only；BERT 和 GPT 的区别 | 基础 | 高，6 个 | Encoder 和 Decoder 各适合什么任务 | S10 S23 |
| 21 | Agent 和普通 Chatbot、Workflow 的本质区别 | Agent | 高，5 个 | 什么时候不该用 Agent | S9 S3 |
| 22 | 初筛之后为什么还要 Rerank；Embedding 和 Reranker 的实现差异 | RAG | 高，5 个 | cross-encoder 为什么不能预计算；延迟怎么控 | S14 S5 |
| 23 | Prompt Injection 的原理，架构上怎么防；高危操作怎么拦 | 安全 | 高，5 个 | 间接注入；敏感词护栏怎么实现；沙箱 | S3 S20 |
| 24 | 知识库更新怎么做增量，怎么做到不停服 | RAG | 高，5 个 | 换 embedding 模型后怎么办；版本管理 | S9 S10 |
| 25 | CoT 是什么，为什么有效，有什么缺点 | Prompt | 高，5 个 | CoT、ReAct、ToT 的递进关系 | S8 S20 |
| 26 | KV Cache 是什么；和 Prompt Caching 是什么关系 | 推理 | 高，5 个 | PagedAttention；显存怎么估 | S12 S8 |
| 27 | 为什么需要位置编码；RoPE 解决了什么 | 基础 | 高，5 个 | sin/cos、RoPE、ALiBi 对比 | S20 S10 |
| 28 | LangChain、LangGraph、LlamaIndex 的区别；为什么手搓而不用框架 | 框架 | 高，5 个 | LangGraph 的状态快照怎么实现 | S8 S20 |
| 29 | 怎么控制 Token 成本；工具太多带来的 token 消耗怎么降 | 生产 | 高，5 个 | 模型路由；缓存；单任务预算上限 | S19 S17 |
| 30 | 部署怎么选型（vLLM、SGLang 等）；量化是什么 | 推理部署 | 高，5 个 | 量化后掉点怎么办；7B 模型要多少显存 | S12 S2 |
| 31 | RAG 和微调各自的优劣，什么场景用哪个 | RAG / 微调 | 中，4 个 | 长上下文越来越便宜，还需要 RAG 吗 | S8 S2 |
| 32 | 怎么减少工具调用幻觉；模型怎么决定调工具还是直接答 | 工具调用 | 中，4 个 | 工具很多时怎么选；参数抽错怎么办 | S20 S9 |
| 33 | Agent 效果怎么评估 | 评估 | 中，4 个 | 规划能力和幻觉率怎么量化；评轨迹还是评结果 | S16 S20 |
| 34 | 长任务怎么做检查点和断点续传；失败中断后怎么恢复 | Agent / 生产 | 中，4 个 | 幂等键；什么时候要人工确认 | S9 S1 |
| 35 | Agent 的可观测性怎么做；怎么看模型召回了哪些块 | 生产 | 中，4 个 | 链路追踪记什么；监控哪些指标 | S19 S15 |
| 36 | 系统设计：企业知识库问答 / 客服 Agent | 系统设计 | 中，3 到 4 个 | 权限怎么做；怎么证明它有用 | S1 S15 |
| 37 | 什么是 tokenizer，BPE 怎么工作 | 基础 | 中，3 个 | 领域词被切碎怎么办 | S8 S4 |
| 38 | 流式输出用 SSE 还是 WebSocket，怎么实现 | 生产 / 全栈 | 中，3 个 | 流式里带 Function Call 有什么难点 | S1 S2 |
| 39 | 模型输出的 JSON 格式错或缺参数怎么处理 | 结构化输出 | 中，2 到 3 个 | 结构化输出和 function calling 的区别 | S1 S4 |
| 40 | 推理模型和普通模型有什么不同；RAG 里怎么选 | 推理模型 | 中，3 个，都是题库没有真面经 | 部分推理模型早期为什么不支持工具 | S2 S5 |

补充几点：
- 第 13、14 两题和 MoE、显存估算、手撕注意力主要出在算法岗面经里。应用开发岗面经里更多的是第 1 到 7、10 到 12、15 到 18 题。
- 几乎每篇牛客面经都以"项目拷打"开场（背景、难点、效果怎么量化、有没有真用户）。它不算知识题，但出现率比上表任何一题都高。
- 落在 40 名外的：意图识别、MoE、7B 显存估算各 3 个来源，HyDE 和 lost-in-the-middle 各 2 个来源。

## 2. 工作难题 / 线上故障 Top 25

"读"是读到正文的来源数，满分 11；"摘要"是搜索摘要里另外见到的。

| # | 症状 | 常见根因 | 主题 | 频率依据 | 来源 |
|---|---|---|---|---|---|
| 1 | 文档里明明有答案，系统答不出或答错 | 检索没命中：只用向量召回，embedding 不适配业务语料，切块破坏语义 | RAG | 读 5，摘要 3 | P3 P4 |
| 2 | 改了一处，别处悄悄变差，没人知道 | 没有固定评测集和回归测试，只凭感觉评估 | 评估 | 读 5（P10 称 74% 主要靠人工评估） | P5 P10 |
| 3 | Agent 反复调同一个工具或两个 Agent 互相转圈，步数和账单一起涨 | 没有步数、预算、无进展检测这类停止条件；重试逻辑交给了模型 | Agent | 读 4，摘要 5 以上 | P1 P2 |
| 4 | 工具调用参数是编的或类型不对，接口返回空或 4xx | 模型按习惯猜字段名；schema 里的 required 对模型不是硬约束；报错信息模型看不懂 | 工具调用 | 读 4 | P1 P9 |
| 5 | 复杂任务的 token 消耗是普通问答的几十倍，成本失控 | 工具返回全文反复回灌；长任务不压缩；每步都用最贵的模型 | 成本 | 读 4 | P2 P7 |
| 6 | 检索到了正确资料，回答仍然超出资料或与之矛盾 | 生成阶段没有约束和校验；模型"想帮忙"的倾向压过上下文；资料不足时不拒答 | RAG / 幻觉 | 读 4 | P1 P5 |
| 7 | 固定字数切块后检索回来的是半句话、半张表 | 切分不看文档结构；原始文档没清洗（页眉页脚、目录） | RAG | 读 3，摘要 2 | P3 P4 |
| 8 | 质量在没人改代码的情况下慢慢变差 | 模型或 embedding 版本被供应商更新；prompt 原地改、没有版本和回归 | 生产 / 评估 | 读 3，摘要 2 | P4 Q4 |
| 9 | 长会话后半段不再遵守开头的约束，或后面步骤自信地做错 | 累积的工具输出把关键信息挤到注意力弱的位置；近处内容压过系统提示 | 上下文 | 读 3 | P1 P7 |
| 10 | 模型输出的 JSON 解析失败（代码围栏、尾逗号、被截断），整步报错重试 | 没开强约束输出；下游没有"提取、校验、修复、降级"的容错链 | 结构化输出 | 读 2，摘要 5 以上 | P2 Q3 |
| 11 | 答案混用新旧版本文档，或给出已作废的政策 | 一次性入库，没有增量更新、去重和版本下线 | RAG | 读 2，摘要 2 | P4 Q8 |
| 12 | Agent 无视"禁止操作"的指令，执行了删库或删文件 | 护栏只写在 prompt 里，执行层没有确定性的拦截和沙箱 | 安全 / 权限 | 读 2，摘要多条（Replit 2025-07 事件被反复引用） | P1 P7 |
| 13 | 相关内容召回了，却没进最终上下文或被模型忽略 | 没有 rerank，正确块排在 top-k 之外；整篇塞入稀释了注意力 | RAG | 读 2，摘要 1 | P3 P1 |
| 14 | 回答慢，延迟和花费随功能叠加一路上涨 | embedding、rerank、大上下文、多步串行叠在一起；向量索引不合理 | 延迟 | 读 2，摘要 2 | P3 P5 |
| 15 | 线上质量或延迟出问题几个月没人发现 | 没有针对检索质量、每步调用的指标、追踪和告警 | 可观测 | 读 2 | P4 P7 |
| 16 | Agent 读了外部内容（issue、工单、邮件）后把私有数据或密钥发了出去 | 间接提示注入；MCP 工具描述被投毒；装了仿冒的 MCP 包 | 安全 / MCP | 读 1（内含 6 起事件，其中 PoC 和真实攻击混在一起），摘要 3 | P8 Q6 |
| 17 | 多 Agent 交接后下游产出"看起来完整"的错结果 | 交接时上下文被截断或丢失，没人对比发出和收到的内容 | 多 Agent | 读 1，摘要 2 | P7 |
| 18 | 工具挂到 10 个以上后首轮选对工具的比例明显下降 | 相似工具描述重叠；工具 schema 挤占上下文 | 工具调用 | 读 1，摘要 1；面试题里有 4 个来源在问 | P2 S19 |
| 19 | 外部 API 改了字段，Agent 把失败说成成功，或把空结果当真答案 | 模型分不清"任务失败"和"任务不可能"；错误处理不到位 | 工具调用 | 读 1 | P1 |
| 20 | Agent 没调工具，直接编了一个答案 | 模型选择生成而不是调用；追踪里看不出"该调没调" | Agent | 读 1 | P7 |
| 21 | 模型一次返回多个 tool_calls，代码只执行了第一个 | 接入代码没处理并行工具调用 | 工具调用 | 读 1 | P9 |
| 22 | 用户能问出自己无权查看的文档内容 | 权限在展示层做，没有下沉到检索层 | 权限 | 读 1；题库里也有这一题 | P4 S4 |
| 23 | 流式输出变成"白屏很久然后整段蹦出"，或中途断连丢内容 | Nginx 或 CDN 缓冲了响应；空闲超时；重连后落到没有会话状态的实例 | 流式 | 读 0，摘要 2，未核实 | Q1 |
| 24 | 高峰期大量 429；重试后重复扣款或重复发消息 | 只看 RPM 没看 TPM；退避不带抖动形成重试风暴；带副作用的调用不幂等 | 限流 / 重试 | 读 0，摘要 1，未核实；面试里腾讯问过同类场景（S9） | Q2 S9 |
| 25 | 没改模型，账单突然翻倍 | 系统提示里放了时间戳这类动态内容，或上下文压缩重写了前缀，prompt cache 全部失效 | 缓存 / 成本 | 读 0，摘要 2，未核实 | Q5 |

另有一条值得留意但没读到正文：用 VLM 直接做票据和表格抽取时，数字"差一点"和表格合并单元格出错；常见建议是 OCR 加 VLM 混合，再加确定性校验（如明细相加等于合计）。来源 Q7，仅摘要。

## 3. VLM 与文生图各 8 题

### VLM

多模态真面经只读到 4 个：S14（字节）、S23（小米）、S10 里的中科闻歌帖、S20 里的快手帖。其余是题库 S6、S21、S4。牛客上淘天、影石、新浪、字节的多模态面经正文抓不到，只有摘要（Q10）。

| # | 问题 | 依据 | 来源 |
|---|---|---|---|
| 1 | CLIP 的原理是什么：双塔结构、对比损失、为什么效果好 | 读 5（S6 S21 S23 S7 S4），摘要里字节两场都问 | S7 S23 |
| 2 | 一张图是怎么变成 token 的：ViT 切 patch、线性投影、位置编码；一张 224 的图有多少个 token | 读 4（S6 S21 S4 S23），摘要 1（影石） | S6 S21 |
| 3 | 视觉特征怎么接进 LLM：MLP 投影器和 Q-Former 各有什么取舍 | 读 4（S6 S21 S20 S23），摘要 1 | S20 S6 |
| 4 | Qwen-VL 系列的架构和设计亮点、训练分几个阶段 | 读 4（S10 S14 S21 S6），摘要 1（淘天） | S14 S10 |
| 5 | VLM 为什么会幻觉，怎么降低 | 读 3（S14 S6 S4） | S14 S6 |
| 6 | LLaVA 的结构和两阶段训练各做什么；训练时为什么冻结视觉塔 | 读 2（S6 S21），摘要 1 | S6 S21 |
| 7 | 高分辨率图怎么处理：动态分辨率、切图、视觉 token 爆炸怎么压 | 读 2（S6 S21） | S21 S6 |
| 8 | CLIP 为什么不擅长 OCR、计数和空间关系；定位任务里框坐标怎么表示 | 读 2 到 3（S6 S21，S4 有文档理解题） | S6 S21 |

"OCR 还是 VLM 怎么选"在面经里没有直接读到原题，只在题库（S4）和线上经验（Q7）里出现，标为未验证。视频怎么编码有 2 个来源在问（S14 S21），排在第 9。

### 文生图

真面经更薄：只读到 S7 和 S23 各一句，以及牛客摘要里一条淘天 AIGC 图像算法一面。主体靠题库 S21、S13、S4。

| # | 问题 | 依据 | 来源 |
|---|---|---|---|
| 1 | 扩散模型（DDPM）的前向加噪和反向去噪是怎么回事，训练目标是什么 | 读 4（S13 S21 S4 S7） | S13 S21 |
| 2 | Stable Diffusion 的原理：为什么在潜空间做扩散，VAE 起什么作用，文本怎么通过交叉注意力注入 | 读 4（S21 S4 S7 S23） | S7 S21 |
| 3 | Classifier-Free Guidance 怎么训练和采样；scale 太大为什么会过饱和；负面提示词的本质 | 读 3（S13 S21 S4） | S13 S21 |
| 4 | DDIM 和 DDPM 的区别；常见采样器和步数的影响；怎么加速（LCM、Turbo、蒸馏） | 读 3（S13 S21 S4），摘要 1（淘天） | S13 S21 |
| 5 | ControlNet 的原理；zero convolution 为什么初始化为 0 | 读 3（S13 S21 S4） | S21 S13 |
| 6 | U-Net 和 DiT 的区别；SD3 和 FLUX 为什么换成 flow matching / rectified flow | 读 2（S13 S21），摘要里有"DiT 是高频考点"的说法 | S13 S21 |
| 7 | SDXL 相比 SD 改了什么；提示词和出图对不上怎么优化；图里的文字怎么生成准 | 读 2（S21 S4），摘要 1（淘天） | S21 |
| 8 | LoRA 在扩散模型里注入哪些位置；rank、alpha 怎么设；和 DreamBooth、Textual Inversion 的区别 | 读 1（S21），依据最薄 | S21 |

GAN 和扩散模型的区别在 S21 和淘天摘要里各出现一次，可以作为第 9 题备选。

## 4. 排名可靠程度

- **读了多少**：面试类 23 个来源读到正文，其中真实面经 11 个（S8 到 S12、S14、S16 到 S20、S23 里的牛客帖和转载，合计约 30 多场面试），题库和整理文 12 个。故障类 11 个读到正文，另有约 12 个只见搜索摘要。
- **Agent 和 RAG 部分最可信**：前 20 题在真实面经和题库里互相印证，顺序的大方向可信；相邻几名之间差 1 个来源，不必当真。
- **来源并不完全独立**：S1、S2、S3 这类"高频题"文章彼此可能互抄，公司标注我没法核实。S16 的"翻了几十篇面经"没有给数据。
- **时间和岗位偏向**：样本偏国内大厂、偏 2026 年春招和秋招、偏实习和校招。Skill、Harness、Claude Code 架构这类题（第 15 题）只在 2026 年的来源里出现，是新趋势，不是长期高频。
- **英文一手面经几乎没有**：Reddit 和 Hacker News 上没搜到可用的帖子，搜索工具返回的全是博客和题库。英文侧只有 S4、S5、S15。
- **多模态和文生图很薄**：真面经只读到 4 个和 2 个，牛客上 5 篇相关帖正文抓不到。第 3 节的排序主要反映题库的编排，不是统计出来的面试频率。
- **故障排名的局限**：来源以个人博客和厂商文章为主，没有大厂正式复盘。第 23 到 25 条和 VLM 文档抽取那条没读到正文。各文里的金额数字（一夜烧 4000 美元、4.7 万美元等）都是二手说法，没有引用。
- **抓取失败的**：DigitalOcean 的 RAG 文、tianpan 的流式文、6 篇牛客帖、S4 的后 1.5 万字符（含基础设施和编码题部分）没读到。
