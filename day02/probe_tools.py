"""不看逻辑，只看结构：tool_calls 到底长什么样。

这是今天的第一件事。不要急着写 Agent，
先让自己"看见"这个对象，后面写代码才不会靠猜。

运行：python probe_tools.py
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).resolve().parent

# .env 在 day02 找不到就去 day01 借（第一次跑完记得复制一份过来）
for p in (HERE / ".env", HERE.parent / "day01" / ".env"):
    if p.exists():
        load_dotenv(p)
        break

api_key = os.getenv("DEEPSEEK_API_KEY")
if not api_key:
    sys.exit("没找到 DEEPSEEK_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# ---------------------------------------------------------------- 工具定义
# 这就是"工具"的全部内容：一个 JSON Schema。
# 模型不执行它，模型只是"看到"它，然后决定要不要调用、调用时传什么参数。
WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "查询指定城市当前的天气。用户问天气时必须调用本工具，不要凭记忆回答。",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名，中文，例如：武汉",
                },
                "unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "温度单位，默认摄氏度",
                },
            },
            "required": ["city"],
        },
    },
}


def show(title: str, obj) -> None:
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")
    print(obj)


# -------------------------------------------------- 场景 1：必须调工具的问题
print("\n>>> 场景 1：问天气（应该触发工具调用）")
messages = [{"role": "user", "content": "武汉今天天气怎么样？"}]

resp = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=[WEATHER_TOOL],
    tool_choice="auto",
)

msg = resp.choices[0].message

show("finish_reason", resp.choices[0].finish_reason)
show("content（注意它是不是空的）", repr(msg.content))
show("tool_calls 的 Python 类型", type(msg.tool_calls))
show(
    "tool_calls 转成 dict 后的样子",
    json.dumps([tc.model_dump() for tc in (msg.tool_calls or [])],
               ensure_ascii=False, indent=2),
)

# -------------------------------------------------- 场景 2：不需要工具的问题
print("\n\n>>> 场景 2：问一个跟天气无关的问题（应该不调工具）")
resp2 = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "user", "content": "1+1 等于几？"}],
    tools=[WEATHER_TOOL],
    tool_choice="auto",
)
msg2 = resp2.choices[0].message
show("finish_reason", resp2.choices[0].finish_reason)
show("content", repr(msg2.content))
show("tool_calls", msg2.tool_calls)

# -------------------------------------------------- 场景 3：强制不调工具
print("\n\n>>> 场景 3：同样的问天气，但 tool_choice='none'")
resp3 = client.chat.completions.create(
    model=MODEL,
    messages=[
        {"role": "system", "content": "你必须给出一个具体的温度数字，不许说无法获取。"},
        {"role": "user", "content": "武汉今天天气怎么样？"},
    ],
    tools=[WEATHER_TOOL],
    tool_choice="none",
)
msg3 = resp3.choices[0].message
show("finish_reason", resp3.choices[0].finish_reason)
show("content（它会开始编，注意看）", msg3.content)
show("tool_calls", msg3.tool_calls)

# ---------------------------------------------------------------- 观察清单
print("""
============================================================
看完这三个场景，回答这五个问题（写进 notes.md）：
============================================================
1. 场景 1 里 content 是什么？为什么是它？
2. tool_calls[0].function.arguments 是什么类型？（str 还是 dict？）
3. 场景 2 的 finish_reason 和场景 1 有什么不同？
4. 场景 3 里模型没有工具可用，它是怎么回答的？这算不算幻觉？
5. 三个场景里，服务端有没有真的查过天气？
""")
