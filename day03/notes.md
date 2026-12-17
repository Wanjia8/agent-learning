# Day 03 学习笔记 · Agent Loop

> 日期：2026-12-17　｜　模型：deepseek-chat
> 主题：把 Day02 的"一次工具调用"改成能循环的 Agent Loop

---

## 一、核心认知

Agent Loop 就是一个循环：

```
while 步数 < MAX_STEPS:
    调模型（带 tools）
    if 模型没有 tool_calls → 返回最终回答，结束
    执行 tool_calls 里的每个工具
    把工具结果塞回 messages
再回到循环开头
```

**`MAX_STEPS` 约束的是"调用模型的轮数"，不是工具调用的次数。** 一轮里可以有多个工具调用（并行）。

终止条件有两个：

1. 模型不再返回 `tool_calls`（`finish_reason=stop`）→ 正常结束
2. 达到 `MAX_STEPS` 仍没结束 → 触发安全阀，停止

---

## 二、实验记录

### 实验 A：正常问题，2 步完成

问题："武汉和北京的天气与空气质量怎么样？"

```
[步 1] finish_reason = tool_calls
  → get_weather  {"city": "武汉"} → {'city': '武汉', 'temp': 12, 'unit': 'celsius', 'condition': '多云'}
  → get_weather  {"city": "北京"} → {'city': '北京', 'temp': 5, 'unit': 'celsius', 'condition': '晴'}
  → get_air_quality {"city": "武汉"} → {'city': '武汉', 'aqi': 78, 'level': '良'}
  → get_air_quality {"city": "北京"} → {'city': '北京', 'aqi': 112, 'level': '轻度污染'}

[步 2] finish_reason = stop
最终回答：武汉多云 12°C，空气质量 AQI 78 良；北京晴 5°C，空气质量 AQI 112 轻度污染。
```

**观察：**

1. 模型一次返回 **4 个 tool_calls**，代码的 `for tool_call in msg.tool_calls` 执行了 4 次。
2. 步 1 的 `content` 是空字符串，`finish_reason` 是 `tool_calls`——它没有直接给答案，而是先申请工具。
3. 步 2 带上 4 条 `role="tool"` 的结果，模型 `finish_reason=stop`，生成总结。
4. 回答里的数字来自工具，模型只做了比较和措辞（"高 7℃"是模型算的，敏感人群提示是模型补充的）。

---

### 实验 D：`MAX_STEPS=1`

把 `MAX_STEPS` 改成 1 后：

```
[步 1] 正常调用了 4 个工具
[警告] 已达到最大步数 1，停止。
最终回答：（已达到最大步数，任务未完成）
```

**观察：**

- 工具全部执行完了，但没有第 2 次模型调用，所以模型没机会把工具结果总结成答案。
- 证明 `MAX_STEPS` 限制的是模型轮数，不是工具数量。
- 设成 2 时，本次问题正好够用（1 轮工具 + 1 轮回答）。

---

### 实验 C：工具报错

把 `get_weather` 的 `table` 清空，保留 `get_air_quality` 正常：

```
[步 1] finish_reason = tool_calls
  get_weather 武汉 → {'error': '没有 武汉 的天气数据，请换一个城市'}
  get_weather 北京 → {'error': '没有 北京 的天气数据，请换一个城市'}
  get_air_quality 武汉 → {'city': '武汉', 'aqi': 78, 'level': '良'}
  get_air_quality 北京 → {'city': '北京', 'aqi': 112, 'level': '轻度污染'}

[步 2] finish_reason = stop
最终回答：空气质量正常总结；天气明确说取不到，没有编造温度。
```

**观察：**

1. 工具返回 error 后，代码把 `{"error": ...}` 原样用 `role="tool"` 回填，模型能读到。
2. 模型选择在步 2 直接回答，**没有再次调用 get_weather**，也没有编天气数据。
3. 它说"可以换其他城市再试"只是给用户的建议，不是工具重试。
4. **循环提供了重试的能力，但重试与否由模型决定**，不是代码强制。
   - 若要验证重试，可以让工具"第一次失败、第二次成功"，或用 system 指令要求出错时重试一次。

---

### 实验 E：不需要工具的问题

问："1+1 等于几"

```
[步 1] finish_reason = stop
content = '1+1 等于 2。'
```

**观察：**

- 模型没有返回 `tool_calls`。
- 代码执行 `if not msg.tool_calls: return msg.content`，一步返回。
- 说明 `tool_choice="auto"` 下，模型可以判断不需要工具，直接回答。

---

## 三、代码修改记录

1. 删除了 `for` 循环外面重复的一行 print，修复"4 个工具打印 5 行"的问题。
2. 在工具调用处增加了打印：

```python
print(f"  → 调用工具 {tool_call.function.name}，参数 {tool_call.function.arguments}")
result = execute_tool_call(tool_call)
print(f"  ← 返回 {result}")
```

这样能直接看到模型申请了哪个工具、参数是什么、返回什么，而不是从最终答案倒推。

---

## 四、三句总结

1. **Agent 和一次工具调用的差别是一个 `while`/循环**：模型可以看完结果再决定下一步。
2. **终止看模型是否还要工具，而不是看 content 是否为空**；`MAX_STEPS` 是防止无限循环的安全阀。
3. **工具出错时，把错误作为数据交回模型**，模型通常能如实告诉用户，不会编造。
