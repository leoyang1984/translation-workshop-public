# 翻译约定（术语 + 排版）

翻译任何一本书前先读本文件。下面分"通用规则"和"全局术语表"。每本书再在
`books/<slug>/GLOSSARY.md` 里维护该书特有术语（从全局表派生 + 增补）。

## 术语方针

- **核心技术名词保留英文，每章首次出现加中文注**，括号形式。
  例：生成式 AI（Generative AI，简称 GenAI）；大语言模型（large language models，LLM）。
- 同一术语**每章**首次注一次即可，章内后续直接用英文/已确立译名。
- 缩写首次给全称+中文：检索增强生成（RAG）、机器人流程自动化（RPA）。
- 形容词形态保留：`agentic`（具能动性的）按语境处理，常直接保留。
- 拿不准某领域核心词是否该译 → 用 AskUserQuestion 问用户一次，记进该书 GLOSSARY.md。

## 排版规则

- **图片**：`![图 X-Y：译注](../images/fig-X-Y.png)`，紧接下一行斜体图注 `*图 X-Y：译注*`。
- **表格**：提取成平铺文字的表格，在译文里**还原为 markdown 表格**。多问题/多项单元格用 `<br>` 换行。
- **边栏/补充框**（原书侧栏、sidebar）：用 `> **标题**` 引用块；若被分页打散，先在 en 里拼回完整再译。
- **章首导读**：原书"In This Chapter"→ `> 本章导读` 引用块（条目即该章各节预览）。
- **列表**：一级 `-`，二级缩进 `  -`。原书 `»`=一级、`•`=二级。
- **交叉引用**：`Chapter N`→`第 N 章`；`see the section "X"`→`见"X"一节`；`Part N`→`第 N 部分`。
- **原样保留**：URL、GitHub 地址、API 名、代码、产品/公司名、人名（首次可加中文音译+英文）。
- **书名**：斜体 `*Book Title*`，可加中文译名，如《生成式 AI 傻瓜书》（*Generative AI For Dummies*）。
- **致谢/署名行**（如 "Generated with AI using OpenAI"）：译为斜体小字 `*使用 OpenAI 借助 AI 生成*`。

## 语气

- 通顺、地道的中文科普风；For Dummies 系列尤其口语化、带点幽默，**保留这种调子**，不要译得僵硬。
- 长英文从句拆成短句；被动多转主动。
- 例："GenAI is all talk, and Agentic AI is all action." → "GenAI 只会'说'，而 Agentic AI 会'做'。"

## 全局术语表（AI / 技术类，可按书增删）

| 英文 | 中文处理 |
|---|---|
| Agentic AI | 保留不译 |
| AI agent / agent | 保留 agent；agentic 形容词保留 |
| GenAI / Generative AI | 保留；首注"生成式 AI" |
| AGI | 保留；首注"通用人工智能" |
| LLM / large language model | 保留；首注"大语言模型" |
| LRM / large reasoning model | 保留；首注"大型推理模型" |
| SLM / small language model | 保留；首注"小语言模型" |
| prompt / prompt engineering | 提示 / 提示工程 |
| context engineering | 上下文工程 |
| reasoning | 推理 |
| autonomy / autonomous | 自主性 / 自主 |
| alignment | 对齐 |
| guardrail | 护栏 |
| hallucination | 幻觉 |
| chain-of-thought (CoT) | 思维链 |
| RAG | 保留；首注"检索增强生成" |
| MCP / Model Context Protocol | 保留；首注"模型上下文协议" |
| A2A / ANP / ACP | 保留；首注全称 |
| world model | 世界模型 |
| multi-agent / swarm | 多 agent / 集群 |
| human-in-the-loop (HITL) | 人类在闭环 |
| RLHF | 保留；首注"基于人类反馈的强化学习" |
| fine-tuning | 微调 |
| A-commerce | 保留；首注"自主商务" |
| e-commerce | 电子商务 |
| SEO | 保留；首注"搜索引擎优化" |
| NLP | 保留；首注"自然语言处理" |
| RPA | 保留；首注"机器人流程自动化" |
| API | 保留 |
| red teaming | 红队 / 红队测试 |
| For Dummies（书名系列） | 傻瓜书 |
