"""路书长图生成 — Pillow 合成分享图（含路线地图）。"""

from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.models.schemas import RoadbookResult
from app.roadbook.map_generator import load_map_thumbnail

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "output" / "roadbooks"

MAP_SECTION_H = 280


def _get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ]
    for path in candidates:
        p = Path(path)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def generate_roadbook_image(result: RoadbookResult) -> str:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pref = result.preference
    plan = result.plan

    width = 750
    header_h = 200
    map_h = MAP_SECTION_H if result.map_image_path else 0
    stop_h = 145
    footer_h = 180
    height = header_h + map_h + max(1, len(plan.stops)) * stop_h + footer_h

    img = Image.new("RGB", (width, height), "#FFF8E7")
    draw = ImageDraw.Draw(img)

    title_font = _get_font(36, bold=True)
    sub_font = _get_font(22)
    body_font = _get_font(20)
    small_font = _get_font(16)

    draw.rectangle([0, 0, width, header_h], fill="#FF6B35")
    draw.text((30, 30), "驴蛋儿 · 穷游路书", fill="white", font=title_font)
    draw.text((30, 85), f"{pref.city} · 一日穷游 · 预算 ¥{pref.budget}", fill="#FFE8D6", font=sub_font)
    draw.text((30, 125), datetime.now().strftime("%Y-%m-%d"), fill="#FFE8D6", font=small_font)
    draw.text((30, 155), result.lvdaner_comment[:60], fill="white", font=small_font)

    y = header_h

    if result.map_image_path:
        thumb = load_map_thumbnail(result.map_image_path, width - 40, MAP_SECTION_H - 20)
        if thumb:
            draw.rectangle([15, y + 5, width - 15, y + map_h - 5], fill="#F5F0E8", outline="#E8DCC8")
            img.paste(thumb, (20, y + 10))
            draw.text((30, y + map_h - 28), "路线地图（扫码或打开 HTML 可交互查看）", fill="#999", font=small_font)
        y += map_h

    for i, stop in enumerate(plan.stops, 1):
        draw.rectangle([20, y + 10, width - 20, y + stop_h - 10], fill="white", outline="#E8DCC8")
        draw.text((35, y + 20), f"{i}. {stop.poi.name}", fill="#2D2D2D", font=body_font)
        draw.text(
            (35, y + 52),
            f"{stop.arrive_time}-{stop.leave_time}  |  门票¥{stop.cost}  |  出片{stop.poi.photo_score}/10",
            fill="#666",
            font=small_font,
        )
        draw.text((35, y + 78), stop.poi.description[:38], fill="#888", font=small_font)
        if stop.transport_detail and i > 1:
            draw.text((35, y + 100), f"{stop.transport_mode} {stop.transport_detail[:36]}", fill="#FF6B35", font=small_font)
        elif stop.travel_minutes_from_prev:
            draw.text((35, y + 100), f"交通约 {stop.travel_minutes_from_prev} 分钟", fill="#FF6B35", font=small_font)
        y += stop_h

    if not plan.stops:
        draw.text((30, y + 30), "今日无可用路线，换个日子或放宽预算试试", fill="#999", font=body_font)
        y += 80

    draw.rectangle([0, height - footer_h, width, height], fill="#2D2D2D")
    stats = (
        f"门票 ¥{plan.total_ticket_cost}  +  交通 ¥{plan.transport_cost_total}  +  餐饮约 ¥{plan.estimated_food_cost}  =  总计 ¥{plan.total_cost}\n"
        f"出片指数 {plan.total_photo_score}  |  路上 {plan.total_travel_minutes} 分钟  |  求解: {plan.solver_status}"
    )
    draw.text((30, height - footer_h + 25), stats, fill="#FFD166", font=small_font)
    draw.text((30, height - 55), "—— 用最少的钱，走最野的路 ——", fill="#888", font=small_font)
    draw.text((30, height - 30), "驴蛋儿 Lvdaner · 大学生穷游搭子", fill="#666", font=small_font)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUTPUT_DIR / f"roadbook_{ts}.png"
    img.save(out_path, "PNG", quality=95)
    return str(out_path)
