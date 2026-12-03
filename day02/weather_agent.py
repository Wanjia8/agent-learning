"""手写 Function Calling 闭环：不依赖任何框架。

一轮完整的工具调用有 4 次"交接"：

    user 提问
      ↓
    [1] 发给模型，带上 tools 定义
      ↓  模型返回 tool_calls（它只说"我要调 get_weather，参数是 {city: 武汉}"）
    [2] 你解析参数，调用真实函数
      ↓  拿到 {"temp": 12, "condition": "多云"}
    [3] 把结果作为 role="tool" 的消息发回去
      ↓  模型看到真实数据，生成最终回答
    [4] 打印回答

运行：python weather_agent.py
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime 
from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).resolve().parent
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


# ============================================================ 1. 工具的真实实现
# 注意：模型永远不会执行这个函数。它只负责"说要调"，真正执行的是你。
def get_weather(city: str, unit: str = "celsius") -> dict:
    """假数据，不联网。做练习时用假数据最省事，也最安全。"""
    table = {"武汉": (12, "多云"), "北京": (5, "晴"), "上海": (15, "小雨")}
    if city not in table:
        return {"error": f"没有 {city} 的天气数据，请换一个城市"}
    temp, cond = table[city]
    if unit == "fahrenheit":
        temp = round(temp * 9 / 5 + 32)
    return {"city": city, "temp": temp, "unit": unit, "condition": cond}
def get_time(city: str) -> dict:
    """返回当前时间。不联网，读的是你电脑的时钟。"""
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
    aqi, level = table[city]        # level 是局部变量，不是参数，没问题
    return {"city": city, "aqi": aqi, "level": level}
# ============================================================ 2. 工具的定义（给模型看）
# TODO 1：照着 probe_tools.py 里的 WEATHER_TOOL，把这个补完整。
#         再照着写一个 get_time（参数：city），结构一模一样。
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查东西",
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
            "description": "查询指定城市当前的本地时间和日期。用户问几点、现在时间、今天星期几时调用。",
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
                    "city": {"type": "string", "description": "城市名，中文，例如：武汉"}
                },
                "required": ["city"],
            },
        },
    },
]
# 名字 → 函数 的派发表。比 if/elif 好扩展，也是所有框架内部的做法。
DISPATCH = {
    "get_weather": get_weather,
    # TODO 1: 加上 "get_time": get_time
    "get_air_quality": get_air_quality,
    "get_time": get_time,
}


# ============================================================ 3. 主流程
def main() -> None:
    print("模型:", MODEL)
    print("工具数量:", len(TOOLS))
    for t in TOOLS:
        f = t["function"]
        print(" -", f["name"], "参数:", list(f["parameters"]["properties"].keys()))
    messages = [
        {"role": "system", "content": "你是一个助手。查天气必须调用工具，不要凭记忆编。"},
        {"role": "user", "content": "武汉空气怎么样？顺便看看天气。"}
    ]

    # ---------- [1] 第一次调用：让模型决定要不要用工具 ----------
    # TODO 2：发起请求，带上 tools=TOOLS, tool_choice="auto"
    # 提示：和 probe_tools.py 场景 1 是同一个调用，照抄那段即可

    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        # 补上参数
        tools=TOOLS,
        tool_choice="auto",
    )

    msg = resp.choices[0].message
    print(f"[1] finish_reason={resp.choices[0].finish_reason}")
    print(f"[1] content={msg.content!r}")

    # 没有 tool_calls 说明模型直接答了（比如你说"你好"），直接收工
    if not msg.tool_calls:
        print("模型没有调用工具，回答是：", msg.content)
        return

    # ---------- 关键一步：必须先把这个 assistant 消息放回历史 ----------
    # 它的作用是告诉模型"你刚才说过要调这些工具"。
    # 漏了这一步，后面的 role="tool" 消息就成了孤儿，接口会直接 400。
    messages.append(msg)

    # ---------- [2] 解析参数 + 执行工具 ----------
    for tool_call in msg.tool_calls:
        name = tool_call.function.name
        # TODO 3：解析 arguments。
        #         注意坑：它是 JSON 字符串，不是 dict，要先 json.loads。
        #         而且模型可能生成非法 JSON，要 try/except。
        args = json.loads(tool_call.function.arguments)

        print(f"[2] 模型想调用 {name}，参数：{args}")

        fn = DISPATCH.get(name)
        if fn is None:
            result = {"error": f"未知工具 {name}"}
        else:
            try:
                result = fn(**args)      # 注意这里用 ** 把 dict 展开成关键字参数
            except TypeError as e:
                result = {"error": f"参数不对：{e}"}

        print(f"[2] 工具执行结果：{result}")

        # ---------- [3] 把结果回填，role 必须是 "tool" ----------
        # TODO 4：append 一条
        #   {"role": "tool", "tool_call_id": tool_call.id, "content": json.dumps(result, ensure_ascii=False)}
        # 注意 tool_call_id 必须对应上面那次调用，不能乱填。
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": json.dumps(result, ensure_ascii=False),
            # 补上这一条
        })

    # ---------- [4] 第二次调用：模型拿到真实数据后生成回答 ----------
    # TODO 5：再发一次请求（这次可以不带 tools，也可以带）
    final = client.chat.completions.create(
        model=MODEL,
        messages=messages,
    )
    print(f"\n[4] 最终回答：{final.choices[0].message.content}")


if __name__ == "__main__":
    main()

# ------------------------------------------------------------------
# 跑通之后，按顺序做这三个扩展（每个 15 分钟）：
#   1. 加第二个工具 get_time，然后问"武汉现在几点，天气怎么样"
#      —— 观察模型会不会一次返回两个 tool_calls
#   2. 把 get_weather 里的 table 去掉，让它永远返回 {"error": ...}
#      —— 观察模型拿到错误后是自己编，还是会告诉你查不到
#   3. 把 user 问题改成"武汉天气"（少一个字）
#      —— 观察 description 写得够不够清楚，模型会不会少传参数
# ------------------------------------------------------------------
