"""第一个 API 调用：单轮对话 + 看 token 账单。

运行：
    python hello_llm.py
"""

import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # 读取同目录下的 .env

api_key = os.getenv("DEEPSEEK_API_KEY")
if not api_key:
    sys.exit("没找到 DEEPSEEK_API_KEY，请先把 .env.example 复制成 .env 并填入 key")

client = OpenAI(
    api_key=api_key,
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)

MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

messages = [
    {"role": "system", "content": "你是一位严谨的助教，回答不超过 100 字，不说废话。"},
    {"role": "user", "content": "用一句话解释什么是 AI Agent。"},
]

resp = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    temperature=1.0,
    max_tokens=200,
)

print("=" * 50)
print(resp.choices[0].message.content)
print("=" * 50)
print("结束原因:", resp.choices[0].finish_reason)
print("token 用量:", resp.usage)
print("  输入:", resp.usage.prompt_tokens, " 输出:", resp.usage.completion_tokens)

# ---------------------------------------------------------------
# 今日实验（改完重新运行，把结果记到 notes.md 里）
# 1) temperature 依次改成 0 / 0.7 / 1.5，同一句话各跑 3 次，看差异
# 2) max_tokens 改成 20，看 finish_reason 变成什么
# 3) 把 system 里的「不超过 100 字」删掉，看输出长度变化
# 4) 把 user 改成英文提问，对比 token 数（中文 vs 英文谁更贵）
# ---------------------------------------------------------------
