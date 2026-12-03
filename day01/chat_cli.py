"""多轮对话 + 流式输出 + token 统计 + 上下文裁剪。

运行：python chat_cli.py

结构（5 个函数，从上到下读）：
    new_messages()   造一个全新的、只有 system 的消息数组
    rough_tokens()   没有真实用量时的粗略估算
    _create_stream() 发起流式请求（自动探测是否支持 include_usage）
    chat_once()      走完一轮：追加 user → 流式收字 → 追加 assistant → 返回用量
    trim_messages()  消息太多时，从最早的一对 user/assistant 开始删
    main()           终端交互循环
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

# 消息总数超过这个值就开始裁掉最早的一轮
# 1 条 system + 每轮 2 条，所以 21 条意味着已经聊了 10 轮
MAX_MESSAGES = 20

# 价格（元 / 百万 token），以官网价格页为准，改这里就行
PRICE_IN = 2.0
PRICE_OUT = 8.0

# 有些厂商的接口不接受 stream_options 参数。先假设支持，
# 第一次请求如果报错就自动降级，后面都走估算。
_supports_stream_usage = True


def new_messages() -> list[dict]:
    """每次 /reset 都重新造一个数组，避免复用被改过的旧列表。"""
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def rough_tokens(text: str) -> int:
    """粗略估算 token 数（只在拿不到真实 usage 时用）。

    依据是今天实验 4 的实测：中文约 1.75 字/token → 每字约 0.57 token；
    英文约 4 字符/token → 每字符约 0.25 token。
    这只是量级估算，误差可能到 30%，所以展示时要标注「估算」。
    """
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    other = len(text) - cjk
    return int(cjk * 0.6 + other * 0.25) + 1


def _create_stream(messages: list[dict]):
    """发起一次流式请求，返回可迭代的 chunk 流。

    优先带上 stream_options={"include_usage": True}，
    这样最后一帧会带真实 usage（输入/输出 token 都是准的）。
    如果接口不认这个参数，就降级成不带它的版本。
    """
    global _supports_stream_usage

    kwargs = dict(
        model=MODEL,
        messages=messages,
        stream=True,
        temperature=1.0,
    )

    if _supports_stream_usage:
        try:
            return client.chat.completions.create(
                **kwargs,
                stream_options={"include_usage": True},
            )
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            # 只在「参数不被支持」时降级，其它错误（401/402/网络）照常抛出
            if "stream_options" in msg or "400" in msg or "invalid" in msg.lower():
                _supports_stream_usage = False
                print("[提示] 当前接口不支持 stream_options，改用本地估算 token")
            else:
                raise

    return client.chat.completions.create(**kwargs)


def chat_once(messages: list[dict], user_input: str) -> tuple[int, int, bool]:
    """走完一轮对话。

    返回 (输入 token, 输出 token, 是否为估算值)
    """
    # 1) 先把用户这句话追加进历史。注意是追加，不是覆盖。
    messages.append({"role": "user", "content": user_input})

    # 2) 发起流式请求
    stream = _create_stream(messages)

    collected: list[str] = []   # 收集所有增量文本
    usage = None                # 真实用量，最后才会出现

    print("助手: ", end="", flush=True)

    try:
        for chunk in stream:
            # 3) 带 include_usage 时，最后一帧的 choices 是空列表、usage 有值。
            #    所以先取 usage，再判断 choices，顺序不能反。
            if getattr(chunk, "usage", None):
                usage = chunk.usage

            # 4) 坑：不是每一帧都有 choices，空列表直接下标会 IndexError
            if not chunk.choices:
                continue

            # 5) 坑：delta.content 可能是 None（第一帧只带 role，最后一帧是空对象）
            delta = chunk.choices[0].delta
            text = delta.content if delta else None
            if text:
                # 6) 坑：没有 flush=True，字会憋在缓冲区里，等于没流式
                print(text, end="", flush=True)
                collected.append(text)
    except KeyboardInterrupt:
        # 用户按了 Ctrl+C：不丢弃已经生成的部分，继续往下走
        print("\n[已中断生成，保留已生成的内容]")

    print()

    # 7) 把模型这一轮的回答塞回历史。
    #    漏了这一步，下一轮模型就会「失忆」——这是最常见的 bug。
    #    如果被中断且一个字都没收到，塞一句占位，避免出现「两个连续 user」的非法结构。
    answer = "".join(collected).strip() or "（本轮未生成内容）"
    messages.append({"role": "assistant", "content": answer})

    # 8) 有真实用量就用真实的，没有才估算（并且告诉调用方这是估算值）
    if usage is not None:
        return usage.prompt_tokens, usage.completion_tokens, False

    pin = sum(rough_tokens(m["content"]) for m in messages[:-1])
    return pin, rough_tokens(answer), True


def trim_messages(messages: list[dict], max_messages: int = MAX_MESSAGES) -> int:
    """消息超过 max_messages 时，从最早的一轮开始删，返回删掉的轮数。

    三条规则：
      1. system 永远不动；
      2. user 和 assistant 必须成对删（只删 user 会留下「孤儿的回答」）；
      3. 删完第一个非 system 消息必须还是 user。
    """
    removed = 0

    while len(messages) > max_messages:
        # 跳过开头所有的 system 消息，定位第一条「非 system」
        i = 0
        while i < len(messages) and messages[i]["role"] == "system":
            i += 1

        # 只剩 system，没什么可删的
        if i >= len(messages):
            break

        # 防御：如果第一条非 system 竟然是 assistant，说明结构已坏，先把这个孤儿删掉
        if messages[i]["role"] != "user":
            del messages[i]
            continue

        # 只有一条 user 且后面没有 assistant：这是当前正在问的，不能删
        if i + 1 >= len(messages) or messages[i + 1]["role"] != "assistant":
            break

        # 成对删除 [user, assistant]
        del messages[i:i + 2]
        removed += 1

    if removed:
        print(f"[已裁剪最早 {removed} 轮对话，模型将不再记得这些内容]")

    return removed


def main() -> None:
    messages = new_messages()
    total_in = 0
    total_out = 0
    total_cost = 0.0
    turn = 0

    print("输入 /reset 清空上下文，/exit 退出。")
    print(f"（当前配置：{MODEL}，消息超过 {MAX_MESSAGES} 条时自动裁剪）")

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

        turn += 1

        # 一轮对话
        pin, pout, estimated = chat_once(messages, user_input)

        # 记一笔账：cost 的单位是元
        cost = pin * PRICE_IN / 1e6 + pout * PRICE_OUT / 1e6
        total_in += pin
        total_out += pout
        total_cost += cost

        # 聊完这一轮再判断要不要裁剪
        trim_messages(messages)

        # 断言：裁剪不能破坏「第一条非 system 是 user」这个结构
        if len(messages) > 1:
            assert messages[1]["role"] == "user", "裁剪后第一条非 system 消息必须是 user"

        tag = "（估算）" if estimated else ""
        print(
            f"[第 {turn} 轮] messages={len(messages)} 条  "
            f"本轮 {pin}→{pout} token{tag}  "
            f"本轮 ¥{cost:.6f}  累计 ¥{total_cost:.6f}"
        )

    print(
        f"\n本次会话：{turn} 轮，输入约 {total_in} tokens，"
        f"输出约 {total_out} tokens，累计花费约 ¥{total_cost:.6f}"
    )


if __name__ == "__main__":
    main()
