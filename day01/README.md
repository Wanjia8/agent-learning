# Day 01 · LLM 应用基本功（3—4 小时）

> 日期：2026-12-01  
> 目标：跑通第一个 API 调用，做出一个能连续聊天的 CLI，理解"结构化输出"为什么不能只靠嘴说。  
> 今天的产出会是你 GitHub 仓库 `agent-learning` 的第一次提交。

---

## ⏱ 时间表（按 15:30 开始排，晚开始就整体往后平移）

| 时间 | 时长 | 做什么 | 产出 |
|---|---|---|---|
| 15:30—15:50 | 20 min | 准备：账号、API Key、Python 环境、建仓库 | `.env` 能读到 key |
| 15:50—16:50 | 60 min | **块 1**：第一个 API 调用 + 参数实验 | `hello_llm.py` 跑通 |
| 16:50—17:00 | 10 min | 休息（真的离开屏幕） | — |
| 17:00—18:10 | 70 min | **块 2**：多轮 + 流式 + token 统计 | `chat_cli.py` 能聊 10 轮 |
| 18:10—19:00 | 50 min | 晚饭 | — |
| 19:00—20:00 | 60 min | **块 3**：结构化输出 + JSON 校验重试 | `extract.py` 输出合法 JSON |
| 20:00—20:25 | 25 min | 写笔记、提交、打卡 | `notes.md` + 一次 commit |

**净学习时间约 3 小时 55 分**，中间两次休息不要省——第一天就硬扛，第三天必崩。

---

## 块 0：准备（20 分钟）

- [ ] 注册 **DeepSeek 开放平台**（platform.deepseek.com），实名，充 ¥50，创建 API Key（**创建后只显示一次，立刻复制**）
  - 备选：阿里百炼（bailian.console.aliyun.com），有免费额度，`qwen-plus`
  - 两家都是 OpenAI 兼容接口，代码只改 `base_url` 和 `model` 两行
- [ ] 确认 Python ≥ 3.10：`python --version`
- [ ] 进目录建虚拟环境：
  ```powershell
  cd D:\pywj\PythonProject\练习\agent-learning\day01
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  # 如果提示"禁止运行脚本"，先执行：
  # Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  pip install -r requirements.txt
  ```
- [ ] 复制 `.env.example` 为 `.env`，填入你的 key
- [ ] GitHub 新建仓库 `agent-learning`（public，方便写进简历），本地 `git init` 后关联

> 已经给你放好了脚手架：`hello_llm.py`（完整可运行）、`chat_cli.py`（3 个 TODO）、`extract.py`（3 个 TODO）、`requirements.txt`、`.env.example`、`.gitignore`。  
> **TODO 是留给你写的**，不要来要答案，也不要去搜现成实现。卡住超过 20 分钟再来问。

---

## 块 1：第一个 API 调用（60 分钟）

**先读 15 分钟文档**，只看三页：快速开始、Chat Completions 的参数表、价格与计费。

然后：

1. `python hello_llm.py` —— 先让程序跑起来，看到输出和 `usage`，这是今天的第一个正反馈。
2. 打开 `hello_llm.py`，把文件底部注释里 4 个实验逐个做完，每个实验记录一句观察：
   - temperature 0 / 0.7 / 1.5，同一问题各跑 3 次
   - `max_tokens=20` 时 `finish_reason` 变成什么
   - 删掉 system 里"不超过 100 字"，输出长度怎么变
   - 同一个问题用中文问 vs 英文问，`prompt_tokens` 差多少

**你要能回答（写进 notes.md）：**  
- temperature 和 top_p 分别控制什么？为什么不要两个一起调？
- 一次请求的钱怎么算？为什么多轮对话会越聊越贵？

---

## 块 2：多轮 + 流式（70 分钟）

打开 `chat_cli.py`，补完 3 个 TODO：

| TODO | 内容 | 关键点 |
|---|---|---|
| 1 | 从 chunk 里取增量文本并打印 | `chunk.choices` 可能是空列表，要判空；`flush=True` 才有打字机效果 |
| 2 | 每轮打印消息条数和累计花费 | 注意单位是"每百万 token" |
| 3 | 超过 20 条时裁剪最早一轮 | **必须 user + assistant 成对删**，否则消息角色交替会被破坏 |

**验收标准：**
- [ ] 能连续聊 10 轮不崩，上下文能记住前面说的话
- [ ] `/reset` 后模型确实"失忆"
- [ ] `/exit` 能正常退出并打印累计用量
- [ ] 第 11 轮左右能看到"已裁剪"的提示，且模型不再记得第一轮

> 思考题（面试原题）：裁剪为什么必须成对？如果只删一条 user 会怎样？—— 想不出来就去翻一下 API 文档里 messages 的角色约束。

---

## 块 3：结构化输出（60 分钟）

打开 `extract.py`，补完 3 个 TODO：设计 schema、打开 JSON 模式、解析并校验。

**这一步的真正目的不是"抽信息"，而是让你亲眼看见幻觉。**

做完后必须跑两个对比实验：
1. `use_json_mode` 改成 `False`，跑 5 次，数一数几次能直接 `json.loads` 成功
2. 把 `SAMPLE_TEXT` 换成一段**没有"求职意向"**的文字，看模型是乖乖填 `null`，还是自己编一个

第 2 个实验的观察结果，就是你后面做 RAG（拒绝回答、引用溯源）的动机来源。

**验收标准：**
- [ ] 正常文本能输出合法 JSON，字段类型正确
- [ ] 字段缺失时你看到的是 `null` 而不是编造
- [ ] 本地校验能拦住坏 JSON，并触发一次重试

---

## 块 4：收尾（25 分钟）

- [ ] 写 `notes.md`，回答上面 5 个问题（每条 2—3 句，不要抄概念，写你自己的观察）
- [ ] 写 `day01/README.md`（或改这份），三行说清"这是什么、怎么跑、我学到什么"
- [ ] 提交：
  ```powershell
  git add .
  git commit -m "day01: llm api basics, multi-turn cli, structured output"
  git push
  ```
- [ ] 在 12 周计划表上给第 1 周打第一个勾

**今日复盘三问（口头回答，不用写）：**
1. 我今天写的代码，每一行都能解释吗？
2. 如果面试官问"你怎么保证模型输出合法 JSON"，我能讲 1 分钟吗？
3. 有没有哪一段是复制粘贴但没看懂的？——有就现在去搞懂。

---

## 常见卡点

| 现象 | 原因 / 处理 |
|---|---|
| `401 AuthenticationError` | key 没读到。检查 `.env` 文件名（不能是 `.env.txt`）、是否在 `day01` 目录下运行 |
| `402 Insufficient Balance` | 没充值或额度用完 |
| `model not found` | 模型名写错，去官网文档抄当前推荐的名字 |
| 激活虚拟环境报"禁止运行脚本" | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| 终端里中文是乱码 | `chcp 65001` 切 UTF-8 |
| 卡在某个 TODO 超过 20 分钟 | 先看官方文档，再搜，最后问我——**但先写下你已经试过什么** |

---

## 时间不够的降级方案

只有 2 小时：块 0 + 块 1 + `chat_cli.py` 的 TODO 1，其余顺延到明天上午。  
**底线是 `hello_llm.py` 必须跑通**，第一天要拿到"我调通了"的确定感。

---

## 明天（Day 02）预告

Function Calling 与工具设计：让模型自己决定"该调用哪个函数、传什么参数"，手写一个不依赖任何框架的工具调用 Agent。
