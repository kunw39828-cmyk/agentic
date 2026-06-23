"""生成路书相关输出：地图 + 长图。"""

from app.models.schemas import RoadbookResult
from app.roadbook.generator import generate_roadbook_image
from app.roadbook.map_generator import generate_route_maps


def generate_roadbook_outputs(result: RoadbookResult) -> RoadbookResult:
    html_path, map_png = generate_route_maps(result)
    result.map_html_path = html_path
    result.map_image_path = map_png
    result.image_path = generate_roadbook_image(result)
    return result
