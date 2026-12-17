"""Day 03 · Agent Loop：把"一次工具调用"改成"能自己决定下一步"的循环。

今天要理解的全部东西，就一个循环：

    while 还没答完 and 步数 < 上限:
        1. 调模型（带 tools）
        2. 模型说要调工具 → 执行 → 结果塞回 messages
        3. 模型没说要调工具 → 它的回答就是最终答案，退出

文件里留了 3 个 TODO，先把它们补完，再跑。
运行：python agent_loop.py
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).resolve().parent
for p in (HERE / ".env", HERE.parent / "day02" / ".env", HERE.parent / "day01" / ".env"):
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

# 一次任务最多让模型"想"几轮。这是防止死循环的第一个闸门。
MAX_STEPS = 5

SYSTEM_PROMPT = (
    "你是一个 assistant。需要实时天气、时间或空气质量时必须调用工具，不要凭记忆编。"
    "信息够了就直接给出最终回答，不要再调用工具。"
)


# ---------------------------------------------------------------- 三个工具（沿用 Day02）
def get_weather(city: str, unit: str = "celsius") -> dict:
    table = {"武汉": (12, "多云"), "北京": (5, "晴"), "上海": (15, "小雨")}
    if city not in table:
        return {"error": f"没有 {city} 的天气数据，请换一个城市"}
    temp, cond = table[city]
    if unit == "fahrenheit":
        temp = round(temp * 9 / 5 + 32)
    return {"city": city, "temp": temp, "unit": unit, "condition": cond}


def get_time(city: str) -> dict:
    now = datetime.now()
    weekdays = "一二三四五六日"
    return {
        "city": city,
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "weekday": f"星期{weekdays[now.weekday()]}",
    }


def get_air_quality(city: str) -> dict:
    table = {"武汉": (78, "良"), "北京": (112, "轻度污染"), "上海": (45, "优")}
    if city not in table:
        return {"error": f"没有 {city} 的空气质量数据"}
    aqi, level = table[city]
    return {"city": city, "aqi": aqi, "level": level}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市当前的天气和气温。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名，中文，例如：武汉"},
                    "unit": {
                        "type": "string",
                        "enum": ["celsius", "fahrenheit"],
                        "description": "温度单位，默认摄氏度",
                    },
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_time",
            "description": "查询当前时间和日期。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名，中文，例如：武汉"},
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_air_quality",
            "description": "查询指定城市当前的空气质量指数 AQI 和污染等级。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名，中文，例如：武汉"},
                },
                "required": ["city"],
            },
        },
    },
]

DISPATCH = {
    "get_weather": get_weather,
    "get_time": get_time,
    "get_air_quality": get_air_quality,
}


# ---------------------------------------------------------------- 执行一个工具调用
def execute_tool_call(tool_call) -> dict:
    """把模型的一个 tool_call 变成真实的执行结果。

    这里集中处理三种失败：参数不是合法 JSON、工具名不存在、参数对不上。
    失败不抛出去，而是变成 {"error": ...} 交回给模型自己决定怎么办 ——
    这是 Agent 能"重试"的前提。
    """
    name = tool_call.function.name

    try:
        args = json.loads(tool_call.function.arguments)
    except json.JSONDecodeError as e:
        return {"error": f"参数不是合法的 JSON：{e}"}

    fn = DISPATCH.get(name)
    if fn is None:
        return {"error": f"未知工具：{name}"}

    try:
        return fn(**args)
    except TypeError as e:
        return {"error": f"参数不对：{e}"}


def run_agent(question: str) -> str:
    """跑一次 Agent，返回最终回答。"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n{'=' * 50}\n[步 {step}] 调用模型\n{'=' * 50}")

        resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        msg = resp.choices[0].message
        finish = resp.choices[0].finish_reason

        print(f"  finish_reason = {finish}")
        print(f"  content       = {msg.content!r}")

        # TODO 1：如果模型没有要求调用工具（msg.tool_calls 为空/None），
        #         说明它给出了最终回答，直接 return。别忘了处理 content 为空的情况。
        # 提示：if not msg.tool_calls: return msg.content or "（模型没有返回内容）"
        if not msg.tool_calls:
            return msg.content or "（模型没有返回内容）"
        # TODO 2：把这条 assistant 消息放进 messages。
        #         如果漏掉这一步，接下来 role="tool" 的消息就是"孤儿"，接口会 400。
        # 提示：messages.append(msg)
        messages.append(msg)
        # TODO 3：执行 msg.tool_calls 里的每一个调用，并把结果回填。
        #         每个结果都要带 tool_call_id，且 content 必须是字符串。
        #         可以直接复用上面写好的 execute_tool_call(tool_call)。
        for tool_call in msg.tool_calls:
            print(f"  → 调用工具 {tool_call.function.name}，参数 {tool_call.function.arguments}")
            result = execute_tool_call(tool_call)
            print(f"  ← 返回 {result}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
            print(f"  [步 {step}] 工具执行完毕，回到循环")

    print(f"\n[警告] 已达到最大步数 {MAX_STEPS}，停止。")
    return "（已达到最大步数，任务未完成）"


if __name__ == "__main__":
    answer = run_agent("武汉和北京的天气与空气质量对比一下，顺便告诉我现在几点了。")
    print(f"\n{'=' * 50}\n最终回答：\n{answer}\n{'=' * 50}")
