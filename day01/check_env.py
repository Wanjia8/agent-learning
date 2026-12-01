"""环境自检脚本：一条命令确认块 0 是否真的做完了。

运行：
    python check_env.py

全部显示 ✓ 再进块 1。有任何 ✗，按提示修完重跑。
"""

import os
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ok_count = 0
fail_count = 0


def ok(msg: str) -> None:
    global ok_count
    ok_count += 1
    print(f"  \u2713 {msg}")


def bad(msg: str, fix: str = "") -> None:
    global fail_count
    fail_count += 1
    print(f"  \u2717 {msg}")
    if fix:
        print(f"    \u2192 {fix}")


print("=" * 64)
print("Day01 环境自检")
print("=" * 64)

# ---------------------------------------------------------------- 1. Python
print("\n[1/4] Python 解释器")
v = sys.version_info
print(f"  当前: Python {v.major}.{v.minor}.{v.micro}  ({platform.system()})")
print(f"  路径: {sys.executable}")
if v < (3, 10):
    bad("版本过低", "去 python.org 装 3.10+，安装时勾选 Add python.exe to PATH")
elif "WindowsApps" in sys.executable:
    bad(
        "这是微软商店的占位程序，不是真正的 Python",
        "去 python.org 重新安装，安装时勾选 Add python.exe to PATH",
    )
else:
    ok("版本合格")

# ------------------------------------------------------------ 2. 第三方库
print("\n[2/4] 依赖库")
for mod, pkg in [("openai", "openai"), ("dotenv", "python-dotenv")]:
    try:
        m = __import__(mod)
        ok(f"{pkg}  版本 {getattr(m, '__version__', 'unknown')}")
    except ImportError:
        bad(f"{pkg} 未安装", "pip install -r requirements.txt")

# --------------------------------------------------------------- 3. .env
print("\n[3/4] 密钥配置")
env_path = HERE / ".env"
if not env_path.exists():
    bad(f"找不到 {env_path}")
    print("    \u2192 把 .env.example 复制一份改名成 .env")
    print("    \u2192 常见坑：Windows 隐藏了扩展名，实际变成了 .env.txt")
    print("    \u2192 用 PowerShell 检查：Get-ChildItem -Force")
    api_key = None
else:
    ok(".env 文件存在")
    from dotenv import load_dotenv

    load_dotenv(env_path)
    api_key = os.getenv("DEEPSEEK_API_KEY")
    base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    if not api_key or "xxxx" in api_key:
        bad("DEEPSEEK_API_KEY 没填或还是示例值", "打开 .env 填真实 key，注意前后不要有空格和引号")
        api_key = None
    elif not api_key.startswith("sk-"):
        bad(f"key 格式可疑（应以 sk- 开头）: {api_key[:6]}...", "确认复制完整")
        api_key = None
    else:
        ok(f"key 已读取: {api_key[:6]}...{api_key[-4:]}  （共 {len(api_key)} 位）")
        ok(f"base_url = {base_url}")
        ok(f"model    = {model}")

# ----------------------------------------------------------- 4. 真实调用
print("\n[4/4] 真实 API 调用（会产生不到 1 分钱费用）")
if api_key:
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=api_key,
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        )
        t0 = time.time()
        resp = client.chat.completions.create(
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            messages=[{"role": "user", "content": "只回复两个字：通了"}],
            max_tokens=10,
            temperature=0,
        )
        cost = time.time() - t0
        text = (resp.choices[0].message.content or "").strip()
        ok(f"调用成功（{cost:.2f}s）：{text}")
        ok(f"token 用量：输入 {resp.usage.prompt_tokens} / 输出 {resp.usage.completion_tokens}")
    except Exception as e:  # noqa: BLE001
        name = type(e).__name__
        msg = str(e)
        bad(f"调用失败：{name}: {msg[:120]}")
        if "401" in msg or "Authentication" in name:
            print("    \u2192 key 无效或没读到，检查 .env 是否在 day01 目录、key 有没有空格")
        elif "402" in msg or "Insufficient" in msg:
            print("    \u2192 余额不足，去官网充值")
        elif "404" in msg or "model" in msg.lower():
            print("    \u2192 模型名不对，去官网文档抄当前可用的模型名")
        elif "Timeout" in name or "Connection" in name:
            print("    \u2192 网络问题，检查代理；或换阿里百炼的 base_url 试试")
else:
    bad("跳过调用测试（key 没配好）")

# ---------------------------------------------------------------- 汇总
print("\n" + "=" * 64)
if fail_count == 0:
    print(f"全部通过（{ok_count} 项）\u3000\u2192\u3000可以开始块 1 了")
else:
    print(f"{ok_count} 项通过，{fail_count} 项待修 \u3000\u2192\u3000修完重跑本脚本")
print("=" * 64)

sys.exit(0 if fail_count == 0 else 1)
