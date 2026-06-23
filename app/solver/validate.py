"""路书校验：闭馆日、预算、体力、时间窗。"""

from __future__ import annotations

from app.agent.prompts import LVDANER_QUIPS
from app.models.schemas import DayPlanResult, ScheduleStop, TravelPreference, ValidationIssue, ValidationResult

WEEKDAY_NAMES = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def _time_to_minutes(t: str) -> int:
    h, m = map(int, t.split(":"))
    return h * 60 + m


def _preferred_photo_window(stop: ScheduleStop) -> tuple[tuple[int, int], str] | None:
    tags = set(stop.poi.tags)
    text = f"{stop.poi.name} {stop.poi.category} {stop.poi.description}"

    if "夜景" in tags:
        return ((17 * 60, 21 * 60), "傍晚到晚上")
    if "日落" in text or "夕阳" in text:
        return ((16 * 60, 19 * 60), "傍晚日落前后")
    if "日出" in text:
        return ((6 * 60, 9 * 60), "清晨日出前后")
    if "凌波门" in stop.poi.name:
        return ((16 * 60, 19 * 60), "傍晚日落前后")
    if "东湖" in tags and "出片" in tags:
        return ((7 * 60, 10 * 60), "早上光线柔和的时候")
    return None


def validate_schedule(plan: DayPlanResult, pref: TravelPreference) -> ValidationResult:
    weekday = pref.travel_date_weekday
    checked_closed_day = weekday is not None
    weekday_name = WEEKDAY_NAMES[weekday] if weekday is not None else None

    issues: list[ValidationIssue] = []

    if not plan.stops:
        issues.append(
            ValidationIssue(
                level="error",
                code="empty_plan",
                message="路线为空，没有安排任何景点",
                lvdaner_quip=LVDANER_QUIPS["empty_plan"],
            )
        )
        return _build_result(issues, checked_closed_day)

    for stop in plan.stops:
        if weekday is not None and weekday_name is not None:
            _check_closed(stop, weekday, weekday_name, issues)
        _check_time_window(stop, issues)
        _check_photo_timing(stop, issues)

    if plan.total_cost > pref.budget:
        over = plan.total_cost - pref.budget
        issues.append(
            ValidationIssue(
                level="warning",
                code="budget_overflow",
                message=f"总花费 {plan.total_cost} 元超出预算 {pref.budget} 元（超 {over} 元）",
                lvdaner_quip=LVDANER_QUIPS["budget_overflow"].format(
                    total=plan.total_cost, budget=pref.budget, over=over
                ),
            )
        )

    if plan.total_stamina > pref.max_stamina:
        issues.append(
            ValidationIssue(
                level="warning",
                code="stamina_overflow",
                message=f"体力消耗 {plan.total_stamina} 超过上限 {pref.max_stamina}",
                lvdaner_quip=LVDANER_QUIPS["stamina_overflow"],
            )
        )

    if len(plan.stops) > 6:
        issues.append(
            ValidationIssue(
                level="warning",
                code="too_many_stops",
                message=f"安排了 {len(plan.stops)} 个景点，可能太赶",
                lvdaner_quip=LVDANER_QUIPS["too_many_stops"].format(count=len(plan.stops)),
            )
        )

    return _build_result(issues, checked_closed_day)


def _check_closed(
    stop: ScheduleStop, weekday: int, weekday_name: str, issues: list[ValidationIssue]
) -> None:
    if weekday in stop.poi.closed_days:
        issues.append(
            ValidationIssue(
                level="error",
                code="closed_day",
                message=f"{stop.poi.name} 在{weekday_name}闭馆",
                lvdaner_quip=LVDANER_QUIPS["closed_day"].format(
                    name=stop.poi.name, weekday=weekday_name
                ),
            )
        )


def _check_time_window(stop: ScheduleStop, issues: list[ValidationIssue]) -> None:
    arrive = _time_to_minutes(stop.arrive_time)
    leave = _time_to_minutes(stop.leave_time)
    open_m = _time_to_minutes(stop.poi.open_time)
    close_m = _time_to_minutes(stop.poi.close_time)

    if arrive < open_m:
        issues.append(
            ValidationIssue(
                level="warning",
                code="arrive_early",
                message=f"{stop.poi.name} 到达时间 {stop.arrive_time} 早于开放时间 {stop.poi.open_time}",
                lvdaner_quip=LVDANER_QUIPS["arrive_early"].format(
                    name=stop.poi.name, open_time=stop.poi.open_time
                ),
            )
        )
    if leave > close_m:
        issues.append(
            ValidationIssue(
                level="error",
                code="close_time",
                message=f"{stop.poi.name} 结束时间 {stop.leave_time} 晚于闭馆时间 {stop.poi.close_time}",
                lvdaner_quip=LVDANER_QUIPS["close_time"].format(
                    name=stop.poi.name, close_time=stop.poi.close_time
                ),
            )
        )


def _check_photo_timing(stop: ScheduleStop, issues: list[ValidationIssue]) -> None:
    preferred = _preferred_photo_window(stop)
    if preferred is None:
        return

    (start_minute, end_minute), preferred_time = preferred
    arrive = _time_to_minutes(stop.arrive_time)
    if start_minute <= arrive <= end_minute:
        return

    issues.append(
        ValidationIssue(
            level="warning",
            code="photo_timing",
            message=f"{stop.poi.name} 更适合 {preferred_time}，当前安排在 {stop.arrive_time}",
            lvdaner_quip=LVDANER_QUIPS["photo_timing"].format(
                name=stop.poi.name,
                preferred_time=preferred_time,
                current_time=stop.arrive_time,
            ),
        )
    )


def _build_result(issues: list[ValidationIssue], checked_closed_day: bool) -> ValidationResult:
    errors = [issue for issue in issues if issue.level == "error"]
    passed = len(errors) == 0
    if not issues:
        summary = "校验通过，这版路线可以出发。"
    elif passed:
        summary = f"有 {len(issues)} 个小问题，但不影响出行。"
    else:
        summary = f"有 {len(errors)} 个硬伤，建议调整后再出发。"
    if not checked_closed_day:
        summary += " 闭馆日暂未校验，因为还没有指定出行是周几。"
    return ValidationResult(passed=passed, issues=issues, summary=summary)
