from app.models.schemas import POI, ScheduleStop, TravelPreference
from app.solver.day_planner import DayPlanner
from app.solver.validate import validate_schedule


def _poi(
    *,
    poi_id: str,
    name: str,
    lat: float,
    lng: float,
    category: str,
    tags: list[str],
    duration_minutes: int,
    open_time: str,
    close_time: str,
    photo_score: int,
    description: str = "",
) -> POI:
    return POI(
        id=poi_id,
        name=name,
        city="武汉",
        lat=lat,
        lng=lng,
        category=category,
        tags=tags,
        ticket_price=0,
        student_ticket=0,
        duration_minutes=duration_minutes,
        open_time=open_time,
        close_time=close_time,
        closed_days=[],
        photo_score=photo_score,
        stamina_cost=2,
        description=description,
    )


def test_photo_spot_is_scheduled_near_preferred_time():
    planner = DayPlanner(
        [
            _poi(
                poi_id="food",
                name="粮道街",
                lat=30.548,
                lng=114.311,
                category="美食",
                tags=["美食", "小吃"],
                duration_minutes=60,
                open_time="07:00",
                close_time="21:00",
                photo_score=5,
            ),
            _poi(
                poi_id="sunset",
                name="凌波门",
                lat=30.538,
                lng=114.368,
                category="自然",
                tags=["自然", "出片", "免费", "东湖"],
                duration_minutes=60,
                open_time="06:00",
                close_time="20:00",
                photo_score=10,
                description="东湖栈桥网红机位，日落和蓝调时刻绝美，零门票。",
            ),
        ]
    )
    pref = TravelPreference(
        city="武汉",
        days=1,
        budget=100,
        interests=["出片", "美食", "免费"],
        prefer_free=True,
        group_size=1,
        start_time="09:00",
        end_time="21:00",
    )

    result = planner.solve(pref)
    sunset_stop = next(stop for stop in result.plan.stops if stop.poi.name == "凌波门")

    arrive_hour = int(sunset_stop.arrive_time.split(":")[0])
    assert arrive_hour >= 16


def test_validator_flags_photo_spot_scheduled_at_noon():
    stop = ScheduleStop(
        poi=_poi(
            poi_id="sunset",
            name="凌波门",
            lat=30.538,
            lng=114.368,
            category="自然",
            tags=["自然", "出片", "免费", "东湖"],
            duration_minutes=60,
            open_time="06:00",
            close_time="20:00",
            photo_score=10,
            description="东湖栈桥网红机位，日落和蓝调时刻绝美，零门票。",
        ),
        arrive_time="12:00",
        leave_time="13:00",
        travel_minutes_from_prev=20,
    )
    pref = TravelPreference(city="武汉", days=1, budget=100, interests=["出片"], group_size=1)

    validation = validate_schedule(
        plan=type(
            "Plan",
            (),
            {
                "stops": [stop],
                "total_cost": 0,
                "total_stamina": 2,
            },
        )(),
        pref=pref,
    )

    assert any(issue.code == "photo_timing" for issue in validation.issues)
