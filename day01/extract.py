"""结构化输出：从一段中文文本里抽取信息，输出严格 JSON。

运行：python extract.py

看不懂先不用管，直接跑。跑出结果之后再看下面的注释。
"""

import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("DEEPSEEK_API_KEY")
if not api_key:
    sys.exit("没找到 DEEPSEEK_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# 改成 False 再跑，就能看到"只靠嘴说"是什么效果（实验 A）
USE_JSON_MODE = False

SAMPLE_TEXT = """
李娜，华中科技大学计算机科学与技术专业，2027 年 6 月毕业。
本科期间参与过实验室的推荐系统项目，负责数据清洗和特征工程。
"""

SYSTEM_PROMPT = """
你是一个信息抽取引擎。只输出 JSON，不要输出任何解释，不要用 markdown 代码块
输出必须符合以下结构：
{
  "name": "...",
  "school": "...",
  "major": "...",
  "graduation_year": 2027,
  "skills": ["..."],
  "projects": [{"name": "...", "tech": ["..."], "result": "..."}],
  "expected_role": "...",
  "expected_city": ["..."]
}
规则：原文没有的信息填 null 或空数组，禁止编造。
"""


def call_model(text: str, use_json_mode: bool = USE_JSON_MODE) -> str:
    """发一次请求，返回模型输出的原始文本。"""
    kwargs = dict(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        temperature=0,
    )

    if use_json_mode:
        # 这一行是"第二道防线"：从语法层面保证输出是合法 JSON
        kwargs["response_format"] = {"type": "json_object"}

    resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


def parse_and_validate(raw: str) -> dict:
    """把模型输出的文本变成 dict，并检查字段对不对。"""
    text = raw.strip()

    # 第一步：把 JSON 从一堆文字里抠出来。
    # 模型可能输出"以下是结果：{...}"，也可能用 ```json 包住。
    # 不去猜它有多少种花样，只取第一个 { 到最后一个 } 之间的内容。
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"输出里找不到 JSON：{text[:60]}")
    text = text[start:end + 1]

    # 第二步：字符串 → 字典。失败会抛 ValueError
    data = json.loads(text)

    # 第三步：检查字段在不在、类型对不对
    required = {
        "name": str,
        "school": str,
        "major": str,
        "graduation_year": int,
        "skills": list,
        "projects": list,
        "expected_role": (str, type(None)),   # 字符串或 null 都行
        "expected_city": list,
    }
    for key, typ in required.items():
        if key not in data:
            raise ValueError(f"缺少字段：{key}")
        if not isinstance(data[key], typ):
            raise ValueError(
                f"字段 {key} 类型不对，期望 {typ}，实际是 {type(data[key]).__name__}"
            )

    return data


def extract(text: str, retries: int = 2) -> dict:
    """抽取，失败就重试。"""
    for attempt in range(1, retries + 1):
        raw = call_model(text)
        try:
            return parse_and_validate(raw)
        except ValueError as e:
            print(f"[第 {attempt} 次失败] {e}")
            if attempt == retries:
                print("\n原始输出是：")
                print(raw)
                raise


if __name__ == "__main__":
    result = extract(SAMPLE_TEXT)
    print(json.dumps(result, ensure_ascii=False, indent=2))
