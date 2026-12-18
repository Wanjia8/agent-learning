# Day 04 学习笔记 · 多轮 Agent + 上下文管理

> 日期：2026-12-18　｜　模型：deepseek-chat
> 主题：把 Day03 的一次性 Agent 改成能连续聊天、会保留上下文的 Agent

---

## 一、核心认知

**多轮对话的本质：`messages` 不在每轮新建，而是在整个会话期间一直保留。**

```
用户问第一句 → run_turn 追加 user → 调模型 → 追加 assistant 回答 → 返回
用户问第二句 → messages 里已有上一轮内容 → 调模型时一并发送 → 模型“记得”
```

程序里只需要保证一件事：**每轮结束时，把模型的最终回答也 append 回 `messages`**。否则模型下一轮就看不到它上一轮说过什么。

---

## 二、代码结构

```
multi_turn_agent.py
├─ new_messages()       新会话，只放 system
├─ message_to_dict()    把 API 返回的 Pydantic 对象转成 dict
├─ run_turn()           处理一次用户提问（内部跑 Agent Loop）
├─ trim_history()       保留最近 MAX_TURNS 轮用户提问
└─ main()               终端交互循环：读输入 / 处理命令 / 打印统计
```

复用了 Day03 的 `MODEL`、`SYSTEM_PROMPT`、`TOOLS`、`client`、`execute_tool_call`。

---

## 三、两个 TODO 完成情况

### TODO 1：最终回答要存回 messages

```python
if not msg.tool_calls:
    messages.append(message_to_dict(msg))
    return msg.content or "（模型没有返回内容）", in_tokens, out_tokens
```

- `if not msg.tool_calls`：模型没有要求调用工具，说明这是最终回答
- `messages.append(...)`：把这条 assistant 回答记进历史，保证下一轮还能看到
- `return`：立即结束 `run_turn`，返回（回答，本轮输入 token，本轮输出 token）
- `msg.content or "（模型没有返回内容）"`：防止回答为空时返 `None`

### TODO 2：按“轮”裁剪历史

```python
user_indices = [i for i, m in enumerate(messages) if m.get("role") == "user"]
if len(user_indices) > max_turns:
    start_index = user_indices[-max_turns]
    del messages[1:start_index]
```

- `user_indices`：找出所有用户消息的下标
- `user_indices[-max_turns]`：最近 4 轮里的第一条 user 的位置
- `del messages[1:start_index]`：删掉索引 0（system）之后、这条 user 之前的所有内容，即删掉最早的整轮对话
- 为什么按轮删：一轮里可能包含 `user → assistant(tool_calls) → tool → assistant(最终回答)`，按条数删会把工具消息和对应的 tool_calls 拆开，导致接口 400

> 说明：裁剪代码已实现，5 轮以上的裁剪实测待补充。

---

## 四、运行记录

### 1. 多轮记忆生效

```
你: 我叫小明
    [步 1] finish_reason = stop
    助手: 你好，小明！……
[本轮] 输入 471 / 输出 25 token，花费约 ¥0.001142

你: 我是谁
    [步 1] finish_reason = stop
    助手: 你刚才告诉我，你叫小明呀……
[本轮] 输入 502 / 输出 52 token，花费约 ¥0.001420
[累计] 输入 973 / 输出 77 token，花费约 ¥0.002562
```

观察：
- 第二轮能答出“小明”，说明第一轮的 user + assistant 都保留了
- 第二轮输入 502 ≈ 第一轮输入 471 + 第一轮输出 25 + 新问题约 6 token，证明历史被重新发了一遍
- `content = ...` 和 `助手: ...` 打印两次，分别是 `run_turn` 内调试打印和 `main` 的最终打印，**不是调了两次模型**

### 2. `/reset` 清空上下文

```
你: /reset
上下文已清空（累计统计继续）。

你: 我是谁
    助手: 你还没有告诉我你的身份信息……
[本轮] 输入 471 / 输出 69 token，花费约 ¥0.001494
[累计] 输入 1444 / 输出 146 token，约 ¥0.004056
```

观察：
- 重置后输入回到 471，说明历史没有带上，只发送了 system + 新 user 消息
- 模型答“不知道”，说明重置生效
- 累计 token 继续累加（1444/146），因为 `total_in/total_out` 不清零，这是有意设计

---

## 五、踩坑记录：`messages` 里混了 dict 和 Pydantic 对象

报错：

```
AttributeError: 'ChatCompletionMessage' object has no attribute 'get'
```

原因：
- `system`、`user`、`tool` 都是手写的 dict
- 但 `messages.append(msg)` 把 API 返回的 `ChatCompletionMessage`（Pydantic 对象）直接放进去了
- `trim_history` 里用 `m.get("role")`，Pydantic 对象没有 `.get()`

修复：新增 `message_to_dict(msg)`，把 API 返回的 assistant 消息转成普通 dict，并在两处 append 时使用它。

```python
def message_to_dict(msg) -> dict:
    data = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        data["tool_calls"] = [
            {
                "id": tc.id,
                "type": tc.type,
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in msg.tool_calls
        ]
    return data
```

---

## 六、今天学到的三件事

1. **多轮对话靠的是主动把历史带上**，不是模型自己记得。每轮都要把 user 和 assistant 回答追加进 `messages`。
2. **messages 里最好统一类型（全是 dict）**，否则某个函数用 `.get()` 就会炸。
3. **裁剪要按“轮”整块删除**，不能按消息条数硬删，否则会把 `tool_calls` 和 `tool` 消息拆开。

---

## 七、待办

- [ ] 连续问 5 轮以上，验证 `[提示] 已裁剪到最近 4 轮`
- [ ] 裁剪后问“我叫什么”，确认旧信息被删
- [ ] `git add .` / `git commit` / `git push`
