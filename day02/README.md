# Day 02 · Function Calling（15:10—19:00）

> 目标：让模型自己决定"该调哪个函数、传什么参数"，并亲手跑通一次完整的工具调用闭环。
> 这是整个 Agent 的地基。**后面所有框架（LangChain / LangGraph / MCP）做的都是同一件事**，只是封装得更厚。

---

## 今日三个产出

1. `day02/probe_tools.py` 跑通，能说清 `tool_calls` 的结构
2. `day02/weather_agent.py` 单工具闭环跑通
3. `notes.md` 记录 5 个观察 + 三个扩展实验的结论

---

## 时间表

| 时间 | 时长 | 做什么 |
|---|---|---|
| 15:10—15:20 | 10' | 热身：`git status`、把 `.env` 复制到 day02 |
| 15:20—15:50 | 30' | **块 A**：收尾 Day01 的 `extract.py`（块 3） |
| 15:50—16:00 | 10' | 休息 |
| 16:00—16:20 | 20' | **块 B**：读文档 + 跑 `probe_tools.py`，看见 `tool_calls` |
| 16:20—17:20 | 60' | **块 C**：`weather_agent.py` 打通单工具闭环（TODO 1—5） |
| 17:20—17:30 | 10' | 休息 |
| 17:30—18:15 | 45' | **块 D**：三个扩展实验 |
| 18:15—18:45 | 30' | 写 `notes.md` + `git commit` |
| 18:45—19:00 | 15' | 复盘 + 明日预习 |

净学习约 3 小时 30 分。**19:00 必须停**，今天没有晚上时段。

---

## 块 A：收尾 `extract.py`（30 分钟）

`day01/extract.py` 里有 3 个 TODO：打开 JSON 模式、解析校验、重试。

**不要纠结写得多漂亮，只要能跑。** 关键是最后那个实验：

```
把 SAMPLE_TEXT 换成一段没有"求职意向"的文字
→ 看模型填 null 还是自己编一个
```

这个观察是今天的前置知识：**模型的"编造"倾向，正是 Function Calling 要解决的问题**——与其让它凭记忆答"武汉 15 度"，不如让它调用一个真正能查到数据的函数。

做完在 `notes.md` 的 Q3 / Q5 补上答案。

---

## 块 B：Function Calling 到底在干什么（20 分钟）

### 一句话

> **模型不执行工具，它只是"提出调用申请"。真正执行的是你的代码。**

这是理解一切 Agent 框架的起点。模型能做的只有两件事：**输出文本**、**输出结构化的调用意图**。它永远碰不到你的数据库、你的浏览器、你的文件系统。

### 一轮完整闭环，4 次交接

```
① 第一次请求
   messages = [system, user:"武汉今天天气怎么样？"]
   tools    = [get_weather 的 JSON Schema]
        ↓
② 模型返回一条 assistant 消息
   content    = None            ← 注意：没有回答内容
   tool_calls = [{
       id: "call_abc123",
       type: "function",
       function: {
           name: "get_weather",
           arguments: '{"city": "武汉"}'   ← 注意：这是字符串，不是 dict
       }
   }]
        ↓
③ 你的代码干活
   a. 把上面这条 assistant 消息 append 回 messages（漏了会 400）
   b. json.loads(arguments) → {"city": "武汉"}
   c. 调 get_weather("武汉") → {"temp": 12, "condition": "多云"}
   d. append {"role": "tool", "tool_call_id": "call_abc123", "content": "..."}
        ↓
④ 第二次请求（同一个 messages 数组，只是长了两条）
        ↓
   模型返回最终回答："武汉今天 12 度，多云。"
```

### 五个必须记住的点

| # | 点 | 为什么 |
|---|---|---|
| 1 | `arguments` 是 **JSON 字符串** | 直接 `args["city"]` 会 `TypeError`，必须先 `json.loads` |
| 2 | 必须把 **assistant 的 tool_calls 消息** 放回历史 | 否则 `role="tool"` 的消息没有"上家"，接口直接 400 |
| 3 | `role="tool"` 必须带 **`tool_call_id`** | 模型靠它把"结果"对应到"哪次调用"，一次调多个时尤其重要 |
| 4 | 一次可能返回 **多个** `tool_calls` | 并行调用，你要 for 循环处理，每条都回填 |
| 5 | `finish_reason` 会变成 **`tool_calls`** | 用它判断"该不该执行工具"，比看 content 是否为空更可靠 |

### 跑 probe（20 分钟）

```powershell
cd D:\pywj\PythonProject\练习\agent-learning\day02
Copy-Item ..\day01\.env .
python probe_tools.py
```

三个场景跑完，把脚本末尾那 5 个问题的答案写进 `notes.md`。

> 这一步是专门治你昨天说的"看不懂代码"的：**先看见数据长什么样，再写处理它的代码。** 养成这个顺序，以后读任何新库都快。

---

## 块 C：打通单工具闭环（60 分钟）

打开 `weather_agent.py`，5 个 TODO：

| TODO | 内容 | 卡点 |
|---|---|---|
| 1 | 补全 tool schema + 加 `get_time` + 补 `DISPATCH` | `parameters.properties` 里的字段格式，照抄 probe |
| 2 | 第一次请求带上 `tools=TOOLS` | 忘了传 `tools`，模型根本不知道有工具 |
| 3 | `json.loads(tool_call.function.arguments)` | 要 `try/except`，模型可能生成非法 JSON |
| 4 | append `role="tool"` 消息 | 必须带 `tool_call_id`，且是 `tool_call.id` |
| 5 | 第二次请求拿最终回答 | 还是同一个 `messages` 数组，不要新建 |

### 每完成一个 TODO，打印一次中间状态

这是今天的核心训练：**不要一次写完再跑**。

```
[1] finish_reason=tool_calls
[1] content=None
[2] 模型想调用 get_weather，参数：{'city': '武汉'}
[2] 工具执行结果：{'city': '武汉', 'temp': 12, 'unit': 'celsius', 'condition': '多云'}
[4] 最终回答：武汉今天 12 度，多云。
```

每打印一行，都要能解释"这行说明了什么"。

### 报错速查

| 报错 | 原因 | 处理 |
|---|---|---|
| `400 ... messages with role 'tool' must be a response to a preceding message with 'tool_calls'` | 忘了 append assistant 的 tool_calls 消息 | 补 `messages.append(msg)` |
| `400 ... tool_call_id 不存在` | id 填错或漏填 | 用 `tool_call.id` |
| `json.JSONDecodeError` | `arguments` 不是合法 JSON | `try/except` + 把错误回灌给模型 |
| `TypeError: get_weather() missing ...` | 模型少传参数 | 说明 `description` 写得不够清楚，去改描述 |
| `KeyError: 'city'` | 模型用了别的键名 | 打印 `args` 看实际键名，再改 schema |
| `content` 一直是 None 且没有 tool_calls | 请求没带 `tools` | 检查参数 |

---

## 块 D：三个扩展实验（45 分钟）

按顺序做，每个 15 分钟：

**实验 1：加第二个工具，看并行调用**
```python
get_time(city) -> {"city": "武汉", "time": "15:42"}
```
然后问：**"武汉现在几点，天气怎么样？"**
看它是不是一次返回两个 `tool_calls`。如果是，你的 for 循环要能处理——这就是"并行工具调用"。

**实验 2：让工具永远失败，看模型怎么反应**
把 `get_weather` 里的 `table` 清空，让它永远返回 `{"error": "..."}`。
观察：它是老实告诉你"查不到"，还是编一个温度糊弄你？

> 这一条最重要。它决定了你后面写 Agent 时，**要不要在 prompt 里专门写"如果工具报错就说不知道"**。

**实验 3：把 description 改烂，看模型会不会调错**
把 `get_weather` 的 `description` 改成 `"查东西"`，再问天气。
观察：它还调得对吗？参数还传得全吗？

> 结论你大概率会得到：**工具的 description 就是给模型看的"使用说明书"，写得烂 = 用错工具。** 这是工具设计的第一课。

---

## 验收标准

- [ ] `probe_tools.py` 三个场景跑通，能说出场景 1 的 `content` 为什么是 None
- [ ] `weather_agent.py`：问"武汉天气"→ 调工具 → 回答带 12 度
- [ ] 问"1+1"→ 不调工具，直接回答
- [ ] 一次问两件事 → 返回两个 tool_calls，都被处理
- [ ] 工具报错时，模型说的是"查不到"而不是编造
- [ ] `notes.md` 有 5 个观察 + 3 个实验结论
- [ ] `git commit`

---

## notes.md 要记的 5 个问题

1. `tool_calls[0].function.arguments` 是 `str` 还是 `dict`？为什么不直接给 dict？
2. 为什么必须把 assistant 的 `tool_calls` 消息放回历史？不放会怎样？
3. `finish_reason` 从 `stop` 变成 `tool_calls`，这个变化的意义是什么？
4. 三个场景里，服务端有没有真的查过天气？那"12 度"这个数字从哪来的？
5. 实验 3 里 description 改烂之后，模型的行为变了多少？这说明工具设计的关键是什么？

---

## 明日预告

Day 03：把今天的单工具闭环，扩成**会自己决定"要不要继续调"的多步循环**——也就是真正的 Agent Loop。
今天你写的是"一次调用"，明天你要写的是"while 循环 + 终止条件"。
