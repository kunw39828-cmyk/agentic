"""动态地图 Web 页面 — FastAPI 路由。"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from app.agent.session_store import get_roadbook
from app.roadbook.dynamic_map import DYNAMIC_MAP_HTML, route_to_json

router = APIRouter(tags=["map"])


def _render_map_html(result) -> str:
    route = route_to_json(result)
    return (
        DYNAMIC_MAP_HTML.replace("{{city}}", result.preference.city)
        .replace("{{stop_count}}", str(len(route["stops"])))
        .replace("{{budget}}", str(result.preference.budget))
        .replace("{{total_cost}}", str(result.plan.total_cost))
        .replace("{{max_idx}}", str(max(0, len(route["stops"]) - 1)))
        .replace("{{route_json}}", __import__("json").dumps(route, ensure_ascii=False))
    )


@router.get("/map", response_class=HTMLResponse)
def live_map(session_id: str = "default"):
    """浏览器打开动态地图：http://127.0.0.1:8000/map?session_id=xxx"""
    result = get_roadbook(session_id)
    if not result or not result.plan.stops:
        return HTMLResponse(
            "<h2>暂无路线</h2><p>先运行 <code>python agent.py \"100块武汉一日游\" --session "
            f"{session_id}</code> 生成路书</p>",
            status_code=404,
        )
    return HTMLResponse(_render_map_html(result))


@router.get("/api/v1/route/{session_id}")
def get_route_json(session_id: str):
    """路线 JSON，供前端/App 动态加载。"""
    result = get_roadbook(session_id)
    if not result:
        raise HTTPException(404, "未找到该会话的路书")
    return route_to_json(result)
