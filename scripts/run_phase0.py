"""Phase 0 原型验证 — 命令行跑通「输入需求 → 输出路书图」。"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

load_dotenv()
console = Console()


def main():
    parser = argparse.ArgumentParser(description="驴蛋儿 Phase0 — 武汉穷游路书原型")
    parser.add_argument("query", nargs="?", help="穷游需求")
    parser.add_argument("--no-image", action="store_true", help="不生成长图")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args()

    query = args.query
    if not query:
        console.print("[bold #FF6B35]驴蛋儿 · 用最少的钱，走最野的路[/]")
        console.print("示例：python scripts/run_phase0.py 100块武汉一日游，想出片，爱吃")
        query = console.input("\n[green]@驴蛋儿 [/]").strip()
        if not query:
            sys.exit(0)

    from app.pipeline import run_lvdaner_pipeline

    with console.status("[bold green]驴蛋儿正在抠预算、算路线..."):
        result = run_lvdaner_pipeline(query, generate_image=not args.no_image)

    if args.json:
        data = result.model_dump()
        console.print_json(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        return

    console.print(Panel(result.lvdaner_comment, title="驴蛋儿说", border_style="bright_red"))

    for i, stop in enumerate(result.plan.stops, 1):
        console.print(
            f"  [bold]{i}. {stop.poi.name}[/]  "
            f"{stop.arrive_time}-{stop.leave_time}  "
            f"🎫¥{stop.cost}  📸{stop.poi.photo_score}"
        )

    console.print(
        f"\n[dim]门票 ¥{result.plan.total_ticket_cost} + 餐饮约 ¥{result.plan.estimated_food_cost} "
        f"= [bold]¥{result.plan.total_cost}[/]  |  求解器: {result.plan.solver_status}[/]"
    )

    if result.image_path:
        console.print(f"\n[green]路书长图已生成：[/]{result.image_path}")
        if sys.platform == "win32":
            import os

            os.startfile(result.image_path)


if __name__ == "__main__":
    main()
