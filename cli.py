"""命令行交互示例。"""

import argparse
import json
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

load_dotenv()

console = Console()


def main():
    parser = argparse.ArgumentParser(description="旅游智能推荐 Agent CLI")
    parser.add_argument("query", nargs="?", help="旅行需求，如：成都3天美食之旅")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    query = args.query
    if not query:
        console.print("[bold cyan]旅游智能推荐 Agent[/]")
        console.print("示例：python cli.py 我和女朋友想去成都玩3天，喜欢美食和大熊猫，预算中等")
        query = console.input("\n[green]请输入需求>[/] ").strip()
        if not query:
            sys.exit(0)

    from app.agents.graph import run_travel_agent

    with console.status("[bold green]多 Agent 规划中..."):
        result = run_travel_agent(query)

    if args.json:
        console.print_json(json.dumps(result, ensure_ascii=False, indent=2))
        return

    console.print(Panel(Markdown(result["reply"]), title="推荐方案", border_style="green"))

    if result.get("agent_trace"):
        console.print("\n[dim]Agent 执行链路：[/]")
        for step in result["agent_trace"]:
            console.print(f"  • {step}")

    if result.get("recommendation"):
        rec = result["recommendation"]
        console.print(f"\n[bold]目的地：[/]{rec.get('destination')}")
        console.print(f"[bold]预算参考：[/]{rec.get('budget_estimate')}")
        if rec.get("local_food"):
            console.print(f"[bold]特色美食：[/]{', '.join(rec['local_food'])}")


if __name__ == "__main__":
    main()
