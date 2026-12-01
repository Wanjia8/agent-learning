"""结构化输出：从一段中文文本里抽取信息，输出严格 JSON。

运行：python extract.py

重点不是"能抽出内容"，而是：
1. 让模型稳定输出合法 JSON（提示词 + response_format 双保险）
2. 本地校验字段，不合格就重试一次
3. 对比"只靠提示词"和"response_format"的差异
"""

import json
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

SAMPLE_TEXT = """
张伟，武汉理工大学数据科学与大数据技术专业 2027 届本科毕业生。
在校期间做过一个基于 LangChain 的校园问答机器人，负责 RAG 检索部分，
使用 Chroma 做向量库，检索命中率从 60% 提升到 82%。
熟悉 Python、SQL，了解 FastAPI 和 Docker。英语六级 560 分。
求职意向：AI 应用开发工程师，期望城市武汉或杭州。
"""

# TODO 1: 设计 schema。至少包含这些字段，并想清楚每个字段的类型和"缺失时填什么"：
#   name(str) / school(str) / major(str) / graduation_year(int)
#   skills(list[str]) / projects(list[dict]) / expected_role(str) / expected_city(list[str])
# 把 schema 写进下面的提示词里（用 JSON 结构示例描述，比用自然语言描述更稳）

SYSTEM_PROMPT = """
你是一个信息抽取引擎。只输出 JSON，不要输出任何解释、不要用 markdown 代码块。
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


def call_model(text: str, use_json_mode: bool) -> str:
    kwargs = dict(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
        temperature=0,
    )
    if use_json_mode:
        # TODO 2: 打开 JSON 模式。提示：加一个 response_format={"type": "json_object"}
        pass
    resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


def parse_and_validate(raw: str) -> dict:
    """解析 JSON 并做最小校验；不合法就抛 ValueError。"""
    # TODO 3: json.loads，并检查必备字段是否存在、类型对不对。
    # 注意 json 模式偶尔也会返回 ```json 包裹的文本，先用 strip 处理一下。
    raise NotImplementedError("把这段补完")


def extract(text: str) -> dict:
    """带一次重试的抽取流程。"""
    for attempt in range(2):
        raw = call_model(text, use_json_mode=True)
        try:
            return parse_and_validate(raw)
        except (ValueError, json.JSONDecodeError) as e:
            print(f"[第 {attempt + 1} 次失败] {e}")
            if attempt == 1:
                raise
    return {}


if __name__ == "__main__":
    result = extract(SAMPLE_TEXT)
    print(json.dumps(result, ensure_ascii=False, indent=2))

# 今日对比实验（做完记到 notes.md）：
# 1) 把 use_json_mode 改成 False，跑 5 次，统计几次能直接 json.loads 成功
# 2) 把 SAMPLE_TEXT 换成一段没有"求职意向"的文字，看模型是填 null 还是编造
#    这一步能让你亲眼看到"幻觉"是怎么发生的，也是后面 RAG 要解决的核心问题
