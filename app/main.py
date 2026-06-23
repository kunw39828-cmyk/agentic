"""FastAPI application entrypoint."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from app.agent import create_agent
from app.config import settings
from app.data.db import get_user_by_username, init_database, verify_password
from app.map_routes import router as map_router
from app.models.schemas import RoadbookResult
from app.pipeline import run_lvdaner_pipeline
from app.rag.store import search_rag
from app.web_ui import CHAT_APP_HTML

app = FastAPI(
    title="驴蛋儿 API",
    description="用更自然的对话生成旅行路线、地图和路书。",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(map_router)


@app.on_event("startup")
def on_startup() -> None:
    init_database(force_reseed=False)


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    reply_kind: str = "chat"
    roadbook_image: str | None = None
    map_html_path: str | None = None
    map_live_url: str | None = None
    tools_used: list[str] = Field(default_factory=list)
    memory: dict = Field(default_factory=dict)


class PlanRequest(BaseModel):
    message: str = Field(..., description="自然语言旅行需求")
    generate_image: bool = True


class RagSearchRequest(BaseModel):
    query: str
    city_code: str | None = None
    limit: int = Field(default=5, ge=1, le=10)


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    ok: bool = True
    username: str
    display_name: str


@app.get("/", response_class=HTMLResponse)
def homepage() -> HTMLResponse:
    return HTMLResponse(CHAT_APP_HTML)


@app.get("/health")
def health() -> dict:
    return {
        "product": "驴蛋儿",
        "tagline": "用更自然的对话生成旅行路线、地图和路书。",
        "mode": "standalone_agent",
        "city": "武汉",
        "poi_count": 15,
        "has_llm": bool(settings.openai_api_key),
        "auth_enabled": settings.auth_enabled,
        "travel_api": settings.travel_api_provider,
        "features": ["roadbook", "dynamic_map", "flights", "trains", "hotels", "tickets", "recommend"],
    }


@app.post("/api/v1/auth/login", response_model=LoginResponse)
def login(req: LoginRequest) -> LoginResponse:
    if not settings.auth_enabled:
        return LoginResponse(
            username=req.username or "guest",
            display_name=settings.demo_display_name,
        )

    user = get_user_by_username(req.username)
    if not user or not bool(user["is_active"]):
        raise HTTPException(status_code=401, detail="账号或密码错误")

    if not verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="账号或密码错误")

    return LoginResponse(
        username=user["username"],
        display_name=user["display_name"] or user["username"],
    )


@app.post("/api/v1/chat", response_model=ChatResponse)
def agent_chat(req: ChatRequest) -> ChatResponse:
    try:
        agent = create_agent(req.session_id)
        reply = agent.chat(req.message)
        if "estimate_commute" in reply.tool_used:
            reply_kind = "commute"
        elif "generate_packing_list" in reply.tool_used:
            reply_kind = "packing"
        elif any(name in reply.tool_used for name in ("plan_roadbook", "replan_roadbook")):
            reply_kind = "plan"
        elif reply.is_greeting:
            reply_kind = "greeting"
        else:
            reply_kind = "chat"
        return ChatResponse(
            session_id=reply.session_id,
            reply=reply.text,
            reply_kind=reply_kind,
            roadbook_image=reply.roadbook_image,
            map_html_path=reply.map_html_path,
            map_live_url=f"/map?session_id={reply.session_id}" if reply.map_html_path else None,
            tools_used=reply.tool_used,
            memory=reply.memory,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/api/v1/plan", response_model=RoadbookResult)
def create_plan(req: PlanRequest) -> RoadbookResult:
    try:
        return run_lvdaner_pipeline(req.message, generate_image=req.generate_image)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/api/v1/rag/search")
def rag_search(req: RagSearchRequest) -> dict:
    try:
        results = search_rag(req.query, city_code=req.city_code, limit=req.limit)
        return {
            "query": req.query,
            "city_code": req.city_code,
            "count": len(results),
            "results": [
                {
                    "chunk_id": item.chunk_id,
                    "document_id": item.document_id,
                    "city_code": item.city_code,
                    "title": item.title,
                    "content": item.content,
                    "score": item.score,
                    "metadata": item.metadata,
                }
                for item in results
            ],
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.get("/api/v1/roadbook/{filename}")
def get_roadbook_file(filename: str) -> FileResponse:
    path = settings.project_root / "output" / "roadbooks" / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    media_type = "text/html" if filename.endswith(".html") else "image/png"
    return FileResponse(path, media_type=media_type)


# =============================================================================
# 机票 / 火车票 / 酒店 / 门票 比价推荐 API
# =============================================================================


class FlightSearchRequest(BaseModel):
    from_city: str
    to_city: str
    date: str  # YYYY-MM-DD
    budget: int = 0


class TrainSearchRequest(BaseModel):
    from_city: str
    to_city: str
    date: str
    prefer_type: str = "不限"
    budget: int = 0


class HotelSearchRequest(BaseModel):
    city: str
    check_in: str
    budget_per_night: int = 0
    prefer_type: str = "不限"


class TicketSearchRequest(BaseModel):
    city: str
    poi_names: str = ""


class RecommendRequest(BaseModel):
    query: str = ""
    from_city: str = ""
    to_city: str = ""
    date: str = ""
    budget: int = 0
    days: int = 1


@app.post("/api/v1/travel/search-flights")
def api_search_flights(req: FlightSearchRequest) -> dict:
    """Search flights with price-performance scoring."""
    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    try:
        provider = get_provider()
        flights = provider.search_flights(
            from_city=req.from_city,
            to_city=req.to_city,
            date=req.date,
            budget=req.budget if req.budget > 0 else None,
        )
        recommendations = score_options(flights, budget=req.budget if req.budget > 0 else None)
        return {
            "query": f"{req.from_city} → {req.to_city} 机票",
            "total": len(recommendations),
            "results": [
                {
                    "rank": i + 1,
                    "airline": r.option.airline,
                    "flight_no": r.option.flight_no,
                    "departure": r.option.departure_time,
                    "arrival": r.option.arrival_time,
                    "price": r.option.price,
                    "score": r.score,
                    "reason": r.recommendation_reason,
                    "booking_url": r.option.booking_url,
                    "source": r.option.source,
                }
                for i, r in enumerate(recommendations[:10])
            ],
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/api/v1/travel/search-trains")
def api_search_trains(req: TrainSearchRequest) -> dict:
    """Search train tickets with price-performance scoring."""
    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    try:
        provider = get_provider()
        trains = provider.search_trains(
            from_city=req.from_city,
            to_city=req.to_city,
            date=req.date,
            budget=req.budget if req.budget > 0 else None,
            prefer_type=req.prefer_type,
        )
        recommendations = score_options(trains, budget=req.budget if req.budget > 0 else None)
        return {
            "query": f"{req.from_city} → {req.to_city} 火车票",
            "total": len(recommendations),
            "results": [
                {
                    "rank": i + 1,
                    "train_no": r.option.train_no,
                    "train_type": r.option.train_type,
                    "departure": r.option.departure_time,
                    "arrival": r.option.arrival_time,
                    "second_class_price": r.option.second_class_price,
                    "first_class_price": r.option.first_class_price,
                    "score": r.score,
                    "reason": r.recommendation_reason,
                    "booking_url": r.option.booking_url,
                    "source": r.option.source,
                }
                for i, r in enumerate(recommendations[:10])
            ],
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/api/v1/travel/search-hotels")
def api_search_hotels(req: HotelSearchRequest) -> dict:
    """Search hotels with price-performance scoring."""
    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    try:
        provider = get_provider()
        hotels = provider.search_hotels(
            city=req.city,
            check_in=req.check_in,
            budget=req.budget_per_night if req.budget_per_night > 0 else None,
            prefer_type=req.prefer_type,
        )
        recommendations = score_options(hotels, budget=req.budget_per_night if req.budget_per_night > 0 else None)
        return {
            "query": f"{req.city} 酒店",
            "total": len(recommendations),
            "results": [
                {
                    "rank": i + 1,
                    "name": r.option.name,
                    "district": r.option.district,
                    "star_rating": r.option.star_rating,
                    "price_per_night": r.option.price_per_night,
                    "review_score": r.option.review_score,
                    "review_count": r.option.review_count,
                    "amenities": r.option.amenities,
                    "room_type": r.option.room_type,
                    "score": r.score,
                    "reason": r.recommendation_reason,
                    "booking_url": r.option.booking_url,
                    "source": r.option.source,
                }
                for i, r in enumerate(recommendations[:10])
            ],
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/api/v1/travel/search-tickets")
def api_search_tickets(req: TicketSearchRequest) -> dict:
    """Search scenic spot tickets with price-performance scoring."""
    from app.services.price_scorer import score_options
    from app.services.registry import get_provider

    try:
        provider = get_provider()
        poi_names = [n.strip() for n in req.poi_names.split(",") if n.strip()] if req.poi_names.strip() else None
        tickets = provider.search_tickets(city=req.city, poi_names=poi_names)
        recommendations = score_options(tickets)
        return {
            "query": f"{req.city} 景点门票",
            "total": len(recommendations),
            "results": [
                {
                    "rank": i + 1,
                    "poi_name": r.option.poi_name,
                    "original_price": r.option.original_price,
                    "discount_price": r.option.discount_price,
                    "savings": r.option.original_price - r.option.discount_price,
                    "platform": r.option.platform,
                    "tags": r.option.tags,
                    "score": r.score,
                    "reason": r.recommendation_reason,
                    "booking_url": r.option.booking_url,
                }
                for i, r in enumerate(recommendations[:10])
            ],
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@app.post("/api/v1/travel/recommend")
def api_recommend(req: RecommendRequest) -> dict:
    """One-click best-value travel recommendation."""
    from app.services.recommender import recommend_best as do_recommend

    try:
        need_transport = bool(req.from_city and req.to_city and req.from_city != req.to_city)
        need_hotel = req.days >= 2 or need_transport
        need_tickets = bool(req.to_city)

        result = do_recommend(
            query=req.query or f"{req.from_city}去{req.to_city}，{req.days}天，预算{req.budget}",
            from_city=req.from_city if need_transport else None,
            to_city=req.to_city or None,
            date=req.date or None,
            budget=req.budget if req.budget > 0 else None,
            need_flight=need_transport,
            need_train=need_transport,
            need_hotel=need_hotel,
            need_tickets=need_tickets,
        )
        return {
            "query": result.query,
            "total": result.total_count,
            "best_pick": result.best_pick.model_dump() if result.best_pick else None,
            "options": [
                {
                    "type": r.option_type,
                    "score": r.score,
                    "reason": r.recommendation_reason,
                    "detail": _summarize_option(r),
                }
                for r in result.options
            ],
            "lvdaner_comment": result.lvdaner_comment,
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


def _summarize_option(rec) -> dict:
    """Summarize a BookingRecommendation for API output."""
    from app.models.schemas import Flight, Hotel, ScenicTicket, Train

    opt = rec.option
    if isinstance(opt, Flight):
        return {
            "airline": opt.airline,
            "flight_no": opt.flight_no,
            "price": opt.price,
            "departure": opt.departure_time,
            "arrival": opt.arrival_time,
            "booking_url": opt.booking_url,
        }
    if isinstance(opt, Train):
        return {
            "train_no": opt.train_no,
            "train_type": opt.train_type,
            "second_class_price": opt.second_class_price,
            "departure": opt.departure_time,
            "arrival": opt.arrival_time,
            "booking_url": opt.booking_url,
        }
    if isinstance(opt, Hotel):
        return {
            "name": opt.name,
            "price_per_night": opt.price_per_night,
            "review_score": opt.review_score,
            "district": opt.district,
            "booking_url": opt.booking_url,
        }
    if isinstance(opt, ScenicTicket):
        return {
            "poi_name": opt.poi_name,
            "discount_price": opt.discount_price,
            "original_price": opt.original_price,
            "platform": opt.platform,
            "booking_url": opt.booking_url,
        }
    return {}
