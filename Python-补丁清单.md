# Python 需要「补」，不需要「重学」

> 给数据科学背景、能看懂 AI 在干什么但读不懂代码的人。
> 每天 40 分钟，7 天见效。

---

## 一、先诊断：你的"看不懂"是哪一种

这三种混在一起，会让人误以为"我 Python 不行"，其实解法完全不同：

| 类型 | 症状 | 你的情况 | 解法 | 时间 |
|---|---|---|---|---|
| **A. 语法/惯用法不熟** | 看到 `x if c else y`、`a[1:-1]`、`**kwargs` 要停下来想 | 少量 | 补 10 个点 | 2—3 天 |
| **B. 对象形状不熟**（主因） | 不知道 `chunk` 里有什么属性、`.choices` 是什么类型 | **大量** | 打印探针 + 读库源码 | 持续练 |
| **C. 领域协议不熟** | 不知道流式响应的最后一帧长什么样 | 那道 `usage` 题 | 读官方文档 | 随时查 |

你 90% 的卡顿是 **B**，不是 A。

**这是关键区别**：B 不是"Python 学得少"，是"没见过这个库的对象长什么样"。你写 pandas 时不会卡在 `df.groupby()`——因为你知道 DataFrame 长什么样。**同理，卡在 `chunk` 上只是因为你还没"见过"它。**

---

## 二、数据科学背景的真实短板在哪

你写过的是**脚本**：读数据 → 处理 → 出图 → 结束。
Agent 要写的是**工程代码**：模块划分、类型、异常、状态、外部依赖、可调试。

两者的差距不在语法，在四件事：

1. **对象模型**：库返回的到底是什么类型的对象，有哪些字段
2. **异常处理**：外部调用随时失败，脚本可以崩，服务不能崩
3. **状态管理**：`messages` 这种东西在脚本里没有对应物
4. **可观测性**：出问题时你怎么知道是哪里错了（print 探针、日志、trace）

所以**不要去刷"Python 从入门到精通"**，那会花掉你 60 小时，然后你依然看不懂 `chunk.choices[0].delta.content`。

---

## 三、十个必补的点（每个 10 分钟）

按你会在 Agent 代码里遇到的频率排序：

| # | 知识点 | 为什么重要 | 最小例子 |
|---|---|---|---|
| 1 | **类型注解** | 现代代码全靠它自我说明 | `def f(x: int) -> str:` |
| 2 | **切片与负索引** | 裁剪、取前 N 条天天用 | `messages[1:-1]`、`s[-4:]` |
| 3 | **`dict.get()` / `getattr()` 的默认值** | 字段可能不存在，直接取会 KeyError/AttributeError | `d.get("k", 0)`、`getattr(o, "u", None)` |
| 4 | **`or` 的短路兜底** | `answer = s.strip() or "占位"` | 空串/None 时取右边 |
| 5 | **`try/except` 与异常类型** | 外部调用必须兜 | `except TimeoutError:` |
| 6 | **列表推导式** | 一行代替三层循环 | `[m for m in msgs if m["role"]=="user"]` |
| 7 | **`*args` / `**kwargs` 与解包** | 框架代码遍地是 | `create(**kwargs)` |
| 8 | **`with` 上下文管理器** | 文件/连接必须关 | `with open(p) as f:` |
| 9 | **可变默认参数陷阱** | 最常见的隐蔽 bug | `def f(x=[])` ❌ |
| 10 | **迭代协议 / `yield`** | 流式本质就是迭代器 | `for chunk in stream:` |

**只学到"看得懂"，不要求"写得溜"。** 你的目标是读代码，不是背语法。

---

## 四、读代码的"三问法"

打开任何函数，先回答这三个问题，再往下读细节：

1. **它的输入是什么类型？**（是 str、list[dict]，还是某个库对象？）
2. **它的输出是什么类型？**（返回 None？返回 tuple？还是改了传进来的东西？）
3. **它改了谁的 state？**（有没有 `append`、`del`、`global`？）

以 `trim_messages(messages)` 为例：
- 输入：`list[dict]`，每个 dict 有 `role` / `content`
- 输出：`int`（删了几轮）
- 改了谁：**直接改了传进来的那个 list**，没有返回新 list

第三问最关键。**"这个函数有没有偷偷改我的数据"，是读代码时最容易漏、debug 时最致命的一点。**

---

## 五、探针模板（最重要的一项技能）

看不懂一个对象，不要猜，**打印出来看**。新建 `probe.py`，粘贴：

```python
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL"),
)

stream = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "说三个字"}],
    stream=True,
    stream_options={"include_usage": True},
)

for i, chunk in enumerate(stream):
    print(f"--- 第 {i} 帧 ---")
    print("type:", type(chunk).__name__)
    print("choices:", chunk.choices)              # 可能为空列表
    print("usage:", getattr(chunk, "usage", "无此属性"))
    if chunk.choices:
        print("delta:", chunk.choices[0].delta)
    if i > 4:
        break
```

跑一遍，你**亲眼看到**：
- 第 0 帧就有 `choices`，但 `delta.content` 是空
- 最后几帧 `delta` 是空对象
- 开 `include_usage` 后，最后**多出一帧 `choices=[]` 但 `usage` 有值**

看完这一遍，那道 `usage` 的题你一辈子不会忘，因为你是"看见"的，不是"被告知"的。

> 三个万能探针：
> ```python
> print(type(obj))               # 它是什么
> print(repr(obj)[:800])         # 它长什么样
> print(dir(obj))                # 它能干什么
> ```
> openai 的返回对象是 pydantic 模型，还可以 `obj.model_dump()` 直接转成 dict 看全貌。

---

## 六、7 天训练表（每天 40 分钟）

| 天 | 任务 | 验收 |
|---|---|---|
| D1 | 跑上面的 `probe.py`，把 6 帧的输出抄到纸上 | 能说出"最后一帧为什么 choices 为空" |
| D2 | 遮住 `chat_cli.py` 的全部注释和 docstring，通读一遍，用荧光笔标出所有"我不确定这行在干嘛"的地方 | 标记不超过 3 处 |
| D3 | 专攻标记出来的 3 处：每一处写一个最小验证脚本跑一遍 | 3 处全部搞清 |
| D4 | 补第三节的 1—5 号知识点（各 10 分钟） | 能默写 `getattr(x, "k", None)` 的含义 |
| D5 | 补 6—10 号知识点 | 能解释 `for chunk in stream` 背后是迭代器 |
| D6 | 读一个 200 行以内的开源小项目（比如 `openai-cookbook` 里最短的一个例子），用三问法拆解 3 个函数 | 写出 3 个函数的"三问"答案 |
| D7 | **合上所有资料，从零重写 `trim_messages`** | 能跑通且断言不炸 |

D7 是唯一真正的验收。**能读懂 ≠ 能写出来**，但"写不出来"一定说明没读懂。

---

## 七、什么时候才真的需要系统学 Python

出现下面任意两条，就停下来花两周系统补：

- [ ] 看到 `for` / `if` / `函数` / `类` 的基本结构还要想一下
- [ ] 不知道 `list` 和 `dict` 的区别、什么时候用哪个
- [ ] 没写过 `try/except`，或者不知道异常会往上冒
- [ ] 不会用 `pip` 装包、不会建虚拟环境
- [ ] 看到报错的 traceback 不知道怎么定位是哪一行

你已经能跑通 `chat_cli.py`、改参数做实验、看懂 12 轮对话的数据，**上面五条一条都不占**。

结论：**不需要系统学，需要"定向补 + 每天读 20 分钟别人的工程代码"。**

---

## 八、一句话原则

> 看不懂代码，90% 不是语法问题，是**"你没见过这个对象"**。
> 解法不是去学语法，是**把它打印出来看一眼**。
> 这个习惯养成了，你读任何新库的代码都快。
