"""多轮对话 + 流式输出 + token 统计。

目标：一个能在终端里连续聊天的 CLI，支持 /reset 和 /exit。

运行：python chat_cli.py

代码里留了 3 个 TODO，自己补完。不要直接看现成答案，先想清楚再写。
"""

import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("DEEPSEEK_API_KEY")
if not api_key:
    sys.exit("没找到 DEEPSEEK_API_KEY，请先配置 .env")

client = OpenAI(
    api_key=api_key,
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

SYSTEM_PROMPT = "你是一个耐心、简洁的学习助手。回答尽量控制在 300 字以内。"

# 价格（元 / 百万 token），用来估算花费；以官网价格页为准，改这里就行
PRICE_IN = 2.0
PRICE_OUT = 8.0


def new_messages() -> list[dict]:
    """每次 /reset 都重新生成，避免复用被改过的列表。"""
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def chat_once(messages: list[dict], user_input: str) -> dict:
    """把用户输入追加进 messages，发一次请求，流式打印回复，返回本次 usage。"""
    messages.append({"role": "user", "content": user_input})

    stream = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        stream=True,
        temperature=1.0,
    )

    collected = []
    print("助手: ", end="", flush=True)

    for chunk in stream:
        # TODO 1: 从 chunk 里取出增量文本，打印出来（flush=True），并收集到 collected
        # 提示：chunk.choices 可能是空列表；增量文本在 chunk.choices[0].delta.content
        pass

    print()  # 换行
    answer = "".join(collected)
    messages.append({"role": "assistant", "content": answer})

    # 流式模式下 usage 不一定随每个 chunk 返回，这里用估算值兜底：
    # 中文大约 1 个字 ≈ 0.6~1 token，粗略估算即可
    usage = {
        "prompt_tokens": sum(len(m["content"]) for m in messages),
        "completion_tokens": len(answer),
    }
    return usage


def main() -> None:
    messages = new_messages()
    total_in = 0
    total_out = 0
    print("输入 /reset 清空上下文，/exit 退出。")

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
            print("上下文已清空。")
            continue

        usage = chat_once(messages, user_input)
        total_in += usage["prompt_tokens"]
        total_out += usage["completion_tokens"]

        # TODO 2: 打印「本轮 messages 条数」和「累计估算花费」，花费 = in*单价 + out*单价，注意除以 1e6
        # TODO 3: 当 messages 条数超过 20 条时，把最早的一条 user+assistant 对删掉（保留 system），
        #         并打印一句「[已裁剪最早的一轮对话]」。想想为什么必须成对删。

    print(f"\n本次会话累计：输入约 {total_in} tokens，输出约 {total_out} tokens")


if __name__ == "__main__":
    main()
