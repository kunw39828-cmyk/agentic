#!/usr/bin/env python3
"""驴蛋儿 — 对话式穷游大模型搭子。

用法：
  python agent.py                 # 进入聊天（推荐）
  python agent.py --session demo  # 指定会话，支持多轮记忆
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv()


def _setup_console() -> None:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("gbk", errors="replace").decode("gbk"))


def _open_file(path: str | None) -> None:
    if path and Path(path).exists() and sys.platform == "win32":
        os.startfile(path)


def _show_assets(reply, verbose: bool = False) -> None:
    if verbose and reply.tool_used:
        _safe_print(f"  [后台: {', '.join(reply.tool_used)}]")
    if reply.roadbook_image:
        _safe_print(f"  [路书长图已生成，正在打开…]")
        _open_file(reply.roadbook_image)
    if reply.map_html_path:
        _safe_print(f"  [动态地图已生成，正在打开…]")
        _open_file(reply.map_html_path)


def run_chat(session_id: str | None, verbose: bool = False) -> None:
    from app.agent import create_agent
    from app.config import settings

    agent = create_agent(session_id)
    mode = "大模型对话" if agent._has_llm else "简易对话（建议配置 API Key）"

    print()
    print("  ╭─────────────────────────────────────╮")
    print("  │  驴蛋儿 · 用最少的钱，走最野的路    │")
    print(f"  │  模式: {mode:<28}│")
    print("  ╰─────────────────────────────────────╯")
    print("  输入 quit 退出 · 像聊天一样说就行")
    print()

    greeting = agent.greet()
    _safe_print(f"驴蛋儿> {greeting.text}")

    while True:
        try:
            user_input = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            _safe_print("\n驴蛋儿> 下次穷游记得找我，拜拜～")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q", "退出", "再见"):
            _safe_print("驴蛋儿> 路上小心，有啥随时来找我～")
            break

        reply = agent.chat(user_input)
        _safe_print(f"\n驴蛋儿> {reply.text}")
        _show_assets(reply, verbose=verbose)


def run_once(message: str, session_id: str | None, verbose: bool = False) -> None:
    from app.agent import create_agent

    agent = create_agent(session_id)
    reply = agent.chat(message)
    _safe_print(reply.text)
    _show_assets(reply, verbose=verbose)


def main() -> None:
    _setup_console()
    parser = argparse.ArgumentParser(description="驴蛋儿 · 对话式穷游搭子")
    parser.add_argument("message", nargs="?", help="单次对话（不填则进入聊天模式）")
    parser.add_argument("--session", help="会话 ID，保持多轮上下文")
    parser.add_argument("-v", "--verbose", action="store_true", help="显示后台工具调用")
    args = parser.parse_args()

    if args.message:
        run_once(args.message, args.session, args.verbose)
    else:
        run_chat(args.session, args.verbose)


if __name__ == "__main__":
    main()
