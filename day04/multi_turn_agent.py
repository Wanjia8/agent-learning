"""Day 04 · 多轮对话版 Agent + 上下文管理

Day03 的 Agent 只回答了“一个问题”就退出。
今天要让它变成一个能连续聊天的助手：

    用户问第一句 → Agent 跑完（可能调工具）→ 回答
    用户问第二句 → 它要记得第一句 → 再回答
    用户问第三句 → ...

核心变化：messages 不再每次对话都新建，而是**在整个会话期间一直保留**。

运行：python multi_turn_agent.py

代码里留了 2 个 TODO，先自己补完再跑。
复用 day03 的工具定义和 execute_tool_call，避免重复代码。
"""

import json
import os
import sys
from pathlib import Path

# 让 Python 找到上一级目录里的 day03 包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from day03.agent_loop import (  # noqa: E402
    MODEL,
    SYSTEM_PROMPT,
    TOOLS,
    client,
    execute_tool_call,
)

MAX_STEPS = 5        # 单次问题内，最多调用几次模型
MAX_TURNS = 4        # 会话里保留最近几轮"用户提问"

# 价格（元 / 百万 token），按官网价格页为准
PRICE_IN = 2.0
PRICE_OUT = 8.0


def new_messages() -> list[dict]:
    """新会话：只有一条 system 消息。"""
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def message_to_dict(msg) -> dict:
    """把 API 返回的 ChatCompletionMessage 转成普通 dict。

    为什么必须转：
    - messages 里其他消息（system/user/tool）都是 dict；
    - 但 API 返回的 msg 是 pydantic 对象，没有 .get() 方法；
    - 二者混在一起，trim_history 里 m.get("role") 就会 AttributeError。
    统一成 dict 后，后面所有读取都一致。
    """
    data = {
        "role": "assistant",
        "content": msg.content or "",
    }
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


def run_turn(messages: list[dict], user_input: str) -> tuple[str, int, int]:
    """在一次用户提问内跑 Agent Loop。

    messages 是传入的会话历史，本函数会直接修改它。
    返回 (最终回答, 本轮输入token合计, 本轮输出token合计)。

    本轮 token 合计是把本轮内每一次模型调用（可能因为工具调用有多次）的
    usage 累加起来，而不是只看最后一次。
    """
    messages.append({"role": "user", "content": user_input})

    in_tokens = 0
    out_tokens = 0

    for step in range(1, MAX_STEPS + 1):
        print(f"\n  [步 {step}] 调用模型")

        resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        msg = resp.choices[0].message
        finish = resp.choices[0].finish_reason

        if resp.usage:
            in_tokens += resp.usage.prompt_tokens
            out_tokens += resp.usage.completion_tokens

        print(f"    finish_reason = {finish}")
        print(f"    content       = {msg.content!r}")

        if not msg.tool_calls:
            # TODO 1：多轮对话的关键！
            # 把模型这条最终回答消息 return 之前，必须先 append 回 messages。
            # 否则下一轮用户提问时，messages 里只有 user 消息，模型看不到你上一轮的答案，
            # 多轮上下文就断了。
            #
            # 提示：messages.append(???)
            messages.append(message_to_dict(msg))
            return msg.content or "（模型没有返回内容）", in_tokens, out_tokens

        # 模型要求调用工具：先把这条 assistant 消息放回历史，再执行工具
        messages.append(message_to_dict(msg))

        for tool_call in msg.tool_calls:
            result = execute_tool_call(tool_call)
            print(f"    → {tool_call.function.name}({tool_call.function.arguments}) → {result}")
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    print(f"  [警告] 达到最大步数 {MAX_STEPS}，本轮终止")
    return "（已达到最大步数，任务未完成）", in_tokens, out_tokens


def trim_history(messages: list[dict], max_turns: int = MAX_TURNS) -> None:
    """只保留最近 max_turns 轮用户提问；保留开头的 system。

    为什么按"轮"而不是按"条"来删？
    - 一轮对话可能包含：user → assistant(tool_calls) → tool → tool → assistant(最终回答)
    - 如果按条数硬删，很容易把 tool 消息和对应的 tool_calls 拆开，接口会 400
    - 所以以"每一条 user 消息"作为一轮的起点，整轮删除最安全
    """
    # TODO 2：实现裁剪。
    # 思路：
    #   1. 找出 messages 里所有 role == "user" 的位置
    #   2. 如果轮数 > max_turns，算出要保留的起点
    #   3. 删除 [1 : 起点]（保留索引 0 的 system）
    #   4. 打印一句"已裁剪到最近 N 轮"
    user_indices = [i for i, m in enumerate(messages) if m.get("role") == "user"]
    if len(user_indices) > max_turns:
        start_index = user_indices[-max_turns]
        del messages[1:start_index]  # 保留索引 0 的 system
        print(f"  [提示] 已裁剪到最近 {max_turns} 轮")
    pass


def main() -> None:
    messages = new_messages()
    total_in = 0
    total_out = 0
    total_cost = 0.0

    print("多轮 Agent 已启动。输入 /reset 清空上下文，/exit 退出。")

    while True:
        try:
            user_input = input("\n你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见。")
            break

        if not user_input:
            continue
        if user_input == "/exit":
            break
        if user_input == "/reset":
            messages = new_messages()
            print("上下文已清空（累计统计继续）。")
            continue

        answer, tin, tout = run_turn(messages, user_input)
        trim_history(messages)

        total_in += tin
        total_out += tout
        cost = tin * PRICE_IN / 1e6 + tout * PRICE_OUT / 1e6
        total_cost += cost

        print(f"\n助手: {answer}")
        print(f"[本轮] 输入 {tin} / 输出 {tout} token，花费约 ¥{cost:.6f}")
        print(f"[累计] 输入 {total_in} / 输出 {total_out} token，花费约 ¥{total_cost:.6f}")

    print(f"\n本次会话：共 {len([m for m in messages if m.get('role') == 'user'])} 条用户消息，"
          f"累计输入 {total_in} / 输出 {total_out} token，约 ¥{total_cost:.6f}")


if __name__ == "__main__":
    main()
