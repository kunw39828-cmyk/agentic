"""旅游相关 Agent 工具：景点搜索、天气、预算估算等。"""

import json
from typing import Annotated

import httpx
from langchain_core.tools import tool

from app.config import settings

# 内置 mock 景点库（无 API Key 时可用）
MOCK_ATTRACTIONS: dict[str, list[dict]] = {
    "成都": [
        {
            "name": "大熊猫繁育研究基地",
            "category": "自然/亲子",
            "rating": 4.8,
            "duration_hours": 3,
            "ticket_price": 55,
            "description": "近距离观赏国宝大熊猫，建议上午前往。",
            "best_time": "上午 7:30-10:00",
        },
        {
            "name": "宽窄巷子",
            "category": "历史/美食",
            "rating": 4.5,
            "duration_hours": 2,
            "ticket_price": 0,
            "description": "清代古街，融合川西民俗与创意小店。",
            "best_time": "傍晚",
        },
        {
            "name": "都江堰",
            "category": "历史/自然",
            "rating": 4.7,
            "duration_hours": 4,
            "ticket_price": 80,
            "description": "世界文化遗产，古代水利工程奇迹。",
            "best_time": "全天",
        },
        {
            "name": "锦里古街",
            "category": "美食/文化",
            "rating": 4.4,
            "duration_hours": 2,
            "ticket_price": 0,
            "description": "三国文化与成都小吃集中地。",
            "best_time": "夜晚",
        },
        {
            "name": "青城山",
            "category": "自然/道教",
            "rating": 4.6,
            "duration_hours": 5,
            "ticket_price": 90,
            "description": "道教名山，清幽徒步路线。",
            "best_time": "全天",
        },
    ],
    "杭州": [
        {
            "name": "西湖",
            "category": "自然/摄影",
            "rating": 4.9,
            "duration_hours": 4,
            "ticket_price": 0,
            "description": "断桥、苏堤、雷峰塔，经典环湖路线。",
            "best_time": "清晨或黄昏",
        },
        {
            "name": "灵隐寺",
            "category": "历史/文化",
            "rating": 4.6,
            "duration_hours": 2.5,
            "ticket_price": 75,
            "description": "千年古刹，飞来峰石刻。",
            "best_time": "上午",
        },
        {
            "name": "龙井村",
            "category": "美食/自然",
            "rating": 4.5,
            "duration_hours": 3,
            "ticket_price": 0,
            "description": "品茶、徒步，体验龙井茶文化。",
            "best_time": "上午",
        },
        {
            "name": "宋城",
            "category": "娱乐/文化",
            "rating": 4.4,
            "duration_hours": 4,
            "ticket_price": 320,
            "description": "大型文化主题公园，《宋城千古情》演出。",
            "best_time": "下午至晚上",
        },
    ],
    "西安": [
        {
            "name": "兵马俑",
            "category": "历史",
            "rating": 4.8,
            "duration_hours": 3,
            "ticket_price": 120,
            "description": "秦始皇帝陵兵马俑，世界第八大奇迹。",
            "best_time": "上午",
        },
        {
            "name": "西安城墙",
            "category": "历史/摄影",
            "rating": 4.6,
            "duration_hours": 2,
            "ticket_price": 54,
            "description": "中国现存最完整古城墙，可骑行环墙。",
            "best_time": "傍晚",
        },
        {
            "name": "回民街",
            "category": "美食",
            "rating": 4.3,
            "duration_hours": 2,
            "ticket_price": 0,
            "description": "肉夹馍、羊肉泡馍、甑糕等地道小吃。",
            "best_time": "晚餐",
        },
        {
            "name": "大雁塔",
            "category": "历史/文化",
            "rating": 4.5,
            "duration_hours": 2,
            "ticket_price": 50,
            "description": "唐代佛教建筑，北广场音乐喷泉。",
            "best_time": "夜晚",
        },
    ],
}

MOCK_WEATHER: dict[str, dict] = {
    "成都": {"season": "春秋适宜", "temp": "15-25°C", "tips": "备伞，盆地多阴雨"},
    "杭州": {"season": "3-5月、9-11月最佳", "temp": "18-28°C", "tips": "夏季炎热注意防晒"},
    "西安": {"season": "春秋最佳", "temp": "10-30°C", "tips": "冬季干冷，夏季注意防暑"},
}

LOCAL_FOOD: dict[str, list[str]] = {
    "成都": ["火锅", "串串香", "担担面", "龙抄手", "夫妻肺片"],
    "杭州": ["西湖醋鱼", "东坡肉", "片儿川", "龙井虾仁", "叫化鸡"],
    "西安": ["肉夹馍", "羊肉泡馍", "biangbiang面", "凉皮", "葫芦鸡"],
}


def _normalize_city(city: str) -> str:
    for key in MOCK_ATTRACTIONS:
        if key in city or city in key:
            return key
    return city.replace("市", "").replace("省", "")


@tool
def search_attractions(
    city: Annotated[str, "目的地城市名，如：成都、杭州"],
    interests: Annotated[str, "兴趣标签，逗号分隔，如：美食,历史,自然"] = "",
    limit: Annotated[int, "返回景点数量上限"] = 8,
) -> str:
    """搜索指定城市的热门景点，可按兴趣标签过滤。"""
    city_key = _normalize_city(city)
    attractions = MOCK_ATTRACTIONS.get(city_key, [])

    if not attractions and settings.amap_api_key:
        attractions = _fetch_amap_pois(city, limit)

    if not attractions:
        return json.dumps(
            {
                "city": city,
                "message": f"暂无 {city} 的内置数据，请配置 AMAP_API_KEY 或换用：成都、杭州、西安",
                "attractions": [],
            },
            ensure_ascii=False,
        )

    tags = [t.strip() for t in interests.split(",") if t.strip()]
    if tags:
        filtered = [
            a
            for a in attractions
            if any(tag in a["category"] or tag in a["description"] for tag in tags)
        ]
        if filtered:
            attractions = filtered

    return json.dumps(
        {"city": city_key, "attractions": attractions[:limit]},
        ensure_ascii=False,
    )


def _fetch_amap_pois(city: str, limit: int) -> list[dict]:
    """调用高德 POI 搜索（需 API Key）。"""
    url = "https://restapi.amap.com/v3/place/text"
    params = {
        "key": settings.amap_api_key,
        "keywords": "景点",
        "city": city,
        "offset": limit,
        "extensions": "all",
    }
    try:
        resp = httpx.get(url, params=params, timeout=10)
        data = resp.json()
        pois = data.get("pois", [])
        return [
            {
                "name": p.get("name", ""),
                "category": p.get("type", "景点"),
                "rating": 4.0,
                "duration_hours": 2,
                "ticket_price": 0,
                "description": p.get("address", ""),
                "best_time": "全天",
            }
            for p in pois[:limit]
        ]
    except Exception:
        return []


@tool
def get_weather_info(
    city: Annotated[str, "目的地城市"],
    month: Annotated[int, "出行月份 1-12"] = 0,
) -> str:
    """获取目的地气候与穿衣建议。"""
    city_key = _normalize_city(city)
    info = MOCK_WEATHER.get(city_key, {"season": "请查阅当地预报", "temp": "—", "tips": "关注实时天气"})
    info["city"] = city_key
    if month:
        info["month"] = month
    return json.dumps(info, ensure_ascii=False)


@tool
def estimate_budget(
    city: Annotated[str, "目的地城市"],
    days: Annotated[int, "旅行天数"],
    budget_level: Annotated[str, "预算档次：经济、中等、高端"] = "中等",
    group_size: Annotated[int, "出行人数"] = 2,
) -> str:
    """估算旅行总预算（交通除外，含住宿、餐饮、门票）。"""
    daily = {"经济": 300, "中等": 600, "高端": 1200}
    per_person = daily.get(budget_level, 600) * days
    total = per_person * group_size
    return json.dumps(
        {
            "city": city,
            "days": days,
            "budget_level": budget_level,
            "group_size": group_size,
            "per_person": per_person,
            "total_estimate": total,
            "currency": "CNY",
            "note": "不含往返大交通，实际因季节与选择浮动",
        },
        ensure_ascii=False,
    )


@tool
def get_local_food(
    city: Annotated[str, "目的地城市"],
) -> str:
    """获取目的地特色美食推荐。"""
    city_key = _normalize_city(city)
    foods = LOCAL_FOOD.get(city_key, ["当地特色菜", "街头小吃", "时令食材"])
    return json.dumps({"city": city_key, "local_food": foods}, ensure_ascii=False)


ALL_TOOLS = [search_attractions, get_weather_info, estimate_budget, get_local_food]
