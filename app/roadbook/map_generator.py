"""路线地图生成：动态 HTML + 静态路线图（嵌入路书长图）。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

from app.models.schemas import RoadbookResult
from app.roadbook.dynamic_map import generate_dynamic_map_html

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "output" / "roadbooks"
ROUTE_COLOR = "#FF6B35"


def generate_route_maps(result: RoadbookResult) -> tuple[str | None, str | None]:
    """生成动态 HTML 地图 + 静态 PNG。返回 (html_path, png_path)。"""
    if not result.plan.stops:
        return None, None

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    png_path = OUTPUT_DIR / f"roadbook_map_{ts}.png"

    html_path = generate_dynamic_map_html(result)
    _build_static_map(result, png_path)

    return html_path, str(png_path)


def _get_matplotlib_font() -> str | None:
    for path in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"):
        if Path(path).exists():
            return path
    return None


def _build_static_map(result: RoadbookResult, out_path: Path) -> None:
    stops = result.plan.stops
    lngs = [s.poi.lng for s in stops]
    lats = [s.poi.lat for s in stops]

    font_path = _get_matplotlib_font()
    if font_path:
        from matplotlib import font_manager

        font_manager.fontManager.addfont(font_path)
        plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=font_path).get_name()]
        plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(figsize=(7.1, 2.6), dpi=100)
    fig.patch.set_facecolor("#FFF8E7")
    ax.set_facecolor("#F5F0E8")

    ax.plot(lngs, lats, color=ROUTE_COLOR, linewidth=2.5, linestyle="--", alpha=0.7, zorder=1)
    ax.scatter(lngs, lats, c=ROUTE_COLOR, s=120, zorder=2, edgecolors="white", linewidths=2)

    for i, stop in enumerate(stops, 1):
        ax.annotate(
            str(i),
            (stop.poi.lng, stop.poi.lat),
            ha="center", va="center", color="white", fontsize=9, fontweight="bold", zorder=3,
        )
        if i in (1, len(stops)):
            ax.annotate(
                stop.poi.name,
                (stop.poi.lng, stop.poi.lat),
                textcoords="offset points",
                xytext=(0, 14 if i == 1 else -16),
                ha="center", fontsize=8, color="#444",
            )

    ax.set_title(f"路线地图 · {result.preference.city}", fontsize=11, color="#FF6B35", pad=8)
    ax.tick_params(labelsize=7, colors="#999")
    for spine in ax.spines.values():
        spine.set_color("#E8DCC8")

    margin_lng = (max(lngs) - min(lngs)) * 0.15 or 0.01
    margin_lat = (max(lats) - min(lats)) * 0.15 or 0.01
    ax.set_xlim(min(lngs) - margin_lng, max(lngs) + margin_lng)
    ax.set_ylim(min(lats) - margin_lat, max(lats) + margin_lat)
    ax.set_aspect("equal", adjustable="box")
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def load_map_thumbnail(path: str, width: int = 710, height: int = 260) -> Image.Image | None:
    p = Path(path)
    if not p.exists():
        return None
    img = Image.open(p).convert("RGB")
    img.thumbnail((width, height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), "#F5F0E8")
    canvas.paste(img, ((width - img.width) // 2, (height - img.height) // 2))
    return canvas
