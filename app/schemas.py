from typing import Literal

from pydantic import BaseModel, Field


class UserPreference(BaseModel):
    destination: str = Field(..., description="目的地城市或区域")
    days: int = Field(default=3, ge=1, le=30, description="旅行天数")
    budget: Literal["经济", "中等", "高端"] = "中等"
    interests: list[str] = Field(
        default_factory=lambda: ["自然风光", "美食"],
        description="兴趣标签，如：历史、美食、自然风光、亲子、摄影",
    )
    travel_style: Literal["休闲", "深度", "打卡"] = "休闲"
    start_date: str | None = Field(default=None, description="出发日期 YYYY-MM-DD")
    group: Literal["独自", "情侣", "家庭", "朋友"] = "情侣"
    extra_notes: str = ""


class Attraction(BaseModel):
    name: str
    category: str
    rating: float
    duration_hours: float
    ticket_price: int
    description: str
    best_time: str = "全天"


class DayPlan(BaseModel):
    day: int
    theme: str
    attractions: list[str]
    meals: list[str]
    tips: str = ""


class TravelRecommendation(BaseModel):
    destination: str
    summary: str
    highlights: list[str]
    attractions: list[Attraction]
    itinerary: list[DayPlan]
    budget_estimate: str
    packing_tips: list[str]
    local_food: list[str]


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    recommendation: TravelRecommendation | None = None
    agent_trace: list[str] = Field(default_factory=list)
