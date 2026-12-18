# Day 04 · 多轮 Agent + 上下文管理（21:00—22:00）

> 你已经完成：API 调用 → 多轮 + 裁剪 → Function Calling → Agent Loop。
> 今天把 Day03 的一次性 Agent 变成“能连续聊天、能记住上下文”的 Agent。

---

## 今天要理解的三件事

1. **多轮和单轮的区别**：`messages` 不是每次提问都新建，而是在整个会话期间保留。
2. **最终回答也要 append 回 messages**：否则下一轮模型看不到上一轮它说了什么。
3. **裁剪要按“整轮对话”删**：工具调用让一轮包含多条消息，不能再按 `user/assistant` 两条一组删。

---

## 先运行

```powershell
cd D:\pywj\PythonProject\练习\agent-learning\day04
python multi_turn_agent.py
```

先试试：
```
你: 我叫小明
你: 我叫什么？
```
现在 TODO 1 没补，第二句它会不知道你叫小明。补完后应该能答出。

---

## 代码结构

```
multi_turn_agent.py
├─ new_messages()      新会话只放 system
├─ run_turn()          本次用户提问 → Agent Loop（可能多次调模型/工具）→ 最终回答
├─ trim_history()      只保留最近 N 轮
└─ main()              终端交互循环：不断读用户输入、调 run_turn、打印统计
```

`run_turn` 返回三个值：最终回答、本轮累计输入 token、本轮累计输出 token。

---

## TODO 1：从单轮到多轮的关键一步

位置：`run_turn` 里 `if not msg.tool_calls:` 分支。

你现在是这样的：

```python
if not msg.tool_calls:
    return msg.content or "（模型没有返回内容）", in_tokens, out_tokens
```

需要做的是：**return 之前，把模型的最终回答放回 messages**。

```python
messages.append(???)
```

想清楚三个问题：
- 应该 append 什么？是 `msg` 本身，还是新建一个字典？
- 如果 append `msg`，下一轮请求能不能直接发出去？
- 为什么不能只在最后 `print` 答案时就完事？

> 提示：`messages` 是下一轮请求要发给模型的完整对话历史，模型不会记得你打印过什么。

---

## TODO 2：按“轮”裁剪

位置：`trim_history`。

Day01 里你按 `user/assistant` 成对裁剪，因为那时一轮只有这两条。
现在一轮可能是：

```
user
assistant(tool_calls)
tool
tool
assistant(最终回答)
```

所以裁剪单位要变成“**一条 user 消息到下一个 user 消息之前**”，整块一起删。

思路：

1. 找出 `messages` 中所有 `role == "user"` 的下标
2. 如果数量 > `max_turns`，保留最后 `max_turns` 个
3. 删除 `messages[1 : 第一个要保留的 user 下标]`（索引 0 是 system，永远保留）
4. 打印裁剪信息

挑战：如果 `messages` 里有工具消息，它的 `tool_calls` 必须在同一轮里被一起删，不能留“孤儿 tool”。

---

## 验收

- [ ] 问“我叫小明”，再问“我叫什么” → 能答出
- [ ] 问“武汉天气”，再问“那北京呢” → 能结合上一轮理解并查北京
- [ ] 连问 5 轮以上 → 触发裁剪，早期内容被去掉，但最近 4 轮保留
- [ ] `/reset` 后模型失忆
- [ ] 能看到每轮输入/输出 token 统计

---

## 今天新增的关键词

- **多轮会话**：`messages` 持续累积
- **turn（轮）**：一轮 = 一条 user 消息 + 之后的 assistant/tool 消息，直到下一条 user 消息
- **按轮裁剪**：保留 system + 最近 N 轮，整轮删除

---

## 明天预告

Day 05：把工具调用做成“可插拔工具集”（Tool Registry）——加工具不用改主循环，为后面的 RAG 做准备。
