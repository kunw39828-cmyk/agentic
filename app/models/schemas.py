from pathlib import Path

from pydantic import BaseModel, Field


class POI(BaseModel):
    id: str
    name: str
    city: str = "武汉"
    lat: float
    lng: float
    category: str
    tags: list[str] = Field(default_factory=list)
    ticket_price: int = 0
    student_ticket: int = 0
    duration_minutes: int = 60
    open_time: str = "09:00"
    close_time: str = "18:00"
    closed_days: list[int] = Field(default_factory=list, description="0=周一 … 6=周日")
    photo_score: int = Field(default=5, ge=1, le=10)
    stamina_cost: int = Field(default=3, ge=1, le=10)
    description: str = ""


class TravelPreference(BaseModel):
    """LLM 解析后的结构化穷游偏好。"""

    city: str = "武汉"
    days: int = 1
    budget: int = Field(default=100, description="单日预算上限（元，含门票+餐饮估算）")
    max_stamina: int = Field(default=20, ge=5, le=40)
    interests: list[str] = Field(default_factory=lambda: ["出片", "美食"])
    prefer_free: bool = True
    travel_date_weekday: int | None = Field(
        default=None, description="出行日是周几 0=周一 … 6=周日，用于闭馆校验"
    )
    start_time: str = "09:00"
    end_time: str = "21:00"
    group_size: int = 1
    raw_query: str = ""
    lvdaner_tone: str = ""


class ScheduleStop(BaseModel):
    poi: POI
    arrive_time: str
    leave_time: str
    travel_minutes_from_prev: int = 0
    transport_mode: str = "地铁/公交"
    transport_detail: str = ""
    transport_cost: int = 0
    distance_km: float = 0
    cost: int = 0


class DayPlanResult(BaseModel):
    city: str
    date_label: str = "Day 1"
    stops: list[ScheduleStop]
    total_ticket_cost: int
    total_travel_minutes: int
    total_photo_score: int
    total_stamina: int
    estimated_food_cost: int
    transport_cost_total: int = 0
    total_cost: int
    solver_status: str
    summary: str = ""
    route_guide: str = ""


class RoadbookResult(BaseModel):
    preference: TravelPreference
    plan: DayPlanResult
    lvdaner_comment: str
    image_path: str | None = None
    map_html_path: str | None = None
    map_image_path: str | None = None
    validation: "ValidationResult | None" = None


class ValidationIssue(BaseModel):
    level: str  # error | warning
    code: str
    message: str
    lvdaner_quip: str


class ValidationResult(BaseModel):
    passed: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    summary: str = ""


# ============================================================================
# 跨城交通 / 酒店 / 门票比价模型
# ============================================================================


class Flight(BaseModel):
    """机票信息。"""

    airline: str
    flight_no: str
    departure_city: str
    arrival_city: str
    departure_time: str  # "2026-06-25 08:30"
    arrival_time: str
    duration_minutes: int
    price: int  # 单位 元
    discount: float = 1.0
    booking_url: str = ""
    source: str = ""  # 数据来源


class Train(BaseModel):
    """火车票信息。"""

    train_no: str  # G1234 / D5678 / K901
    train_type: str  # 高铁 / 动车 / 普快 / 特快
    departure_city: str
    arrival_city: str
    departure_time: str
    arrival_time: str
    duration_minutes: int
    second_class_price: int  # 二等座 / 硬座
    first_class_price: int = 0
    standing_price: int = 0
    booking_url: str = ""
    source: str = ""


class Hotel(BaseModel):
    """酒店 / 住宿信息。"""

    hotel_id: str
    name: str
    city: str
    district: str = ""
    lat: float = 0
    lng: float = 0
    star_rating: int = 3
    price_per_night: int
    review_score: float = 4.0
    review_count: int = 0
    distance_to_center_km: float = 0
    amenities: list[str] = Field(default_factory=list)
    room_type: str = ""
    booking_url: str = ""
    source: str = ""


class ScenicTicket(BaseModel):
    """景点门票比价。"""

    ticket_id: str
    poi_name: str
    city: str
    original_price: int
    discount_price: int
    platform: str  # 携程 / 美团 / 官方小程序
    booking_url: str = ""
    source: str = ""
    tags: list[str] = Field(default_factory=list)


class BookingRecommendation(BaseModel):
    """单条性价比推荐。"""

    option_type: str  # flight / train / hotel / ticket
    option: Flight | Train | Hotel | ScenicTicket
    score: float  # 0-100
    score_breakdown: dict = Field(default_factory=dict)
    recommendation_reason: str = ""


class SearchResult(BaseModel):
    """比价搜索聚合结果。"""

    query: str
    options: list[BookingRecommendation] = Field(default_factory=list)
    total_count: int = 0
    best_pick: BookingRecommendation | None = None
    lvdaner_comment: str = ""
