"""驴蛋儿核心管线：自然语言 → 意图 → 求解 → 校验 → 路书长图。"""

from app.agent.session_store import get_current_session, save_roadbook
from app.city_detection import detect_city_from_text
from app.data.poi_loader import get_pois_by_city
from app.llm.intent_parser import generate_lvdaner_comment, parse_travel_intent
from app.models.schemas import RoadbookResult
from app.roadbook import generate_roadbook_outputs
from app.solver.day_planner import DayPlanner
from app.solver.transport import apply_transport_to_plan
from app.solver.replan import parse_modification
from app.solver.validate import validate_schedule


def run_lvdaner_pipeline(
    user_query: str,
    generate_image: bool = True,
    must_visit: list[str] | None = None,
    must_exclude: list[str] | None = None,
    session_id: str | None = None,
) -> RoadbookResult:
    pref = parse_travel_intent(user_query)
    detected_city = detect_city_from_text(user_query)
    if detected_city and detected_city != pref.city:
        pref = pref.model_copy(update={"city": detected_city, "raw_query": user_query})
    pois = get_pois_by_city(pref.city)
    planner = DayPlanner(pois)
    plan = planner.solve(pref, must_visit=must_visit, must_exclude=must_exclude)
    plan = apply_transport_to_plan(plan, start_time=pref.start_time)

    validation = validate_schedule(plan, pref)
    comment = generate_lvdaner_comment(pref, plan.summary, plan.total_cost)
    if validation.issues:
        quips = [i.lvdaner_quip for i in validation.issues[:2]]
        comment = comment + "\n\n" + "\n".join(quips)

    result = RoadbookResult(
        preference=pref,
        plan=plan,
        lvdaner_comment=comment,
        validation=validation,
    )

    if generate_image:
        result = generate_roadbook_outputs(result)

    save_roadbook(session_id or get_current_session(), result, source="plan")
    return result


def run_replan_pipeline(
    modification_text: str,
    generate_image: bool = True,
    session_id: str | None = None,
) -> RoadbookResult:
    from app.agent.prompts import LVDANER_QUIPS
    from app.agent.session_store import get_roadbook

    sid = session_id or get_current_session()
    previous = get_roadbook(sid)
    if not previous:
        raise ValueError(LVDANER_QUIPS["no_previous_plan"])

    mod = parse_modification(modification_text)
    pref = previous.preference.model_copy(
        update={"raw_query": f"{previous.preference.raw_query} | 修改: {modification_text}"}
    )

    pois = get_pois_by_city(pref.city)
    planner = DayPlanner(pois)
    plan = planner.solve(
        pref,
        must_visit=mod.must_visit,
        must_exclude=mod.must_exclude,
    )
    plan = apply_transport_to_plan(plan, start_time=pref.start_time)

    validation = validate_schedule(plan, pref)
    comment = generate_lvdaner_comment(pref, plan.summary, plan.total_cost)
    changes = []
    if mod.must_exclude:
        changes.append(f"去掉：{'、'.join(mod.must_exclude)}")
    if mod.must_visit:
        changes.append(f"加上：{'、'.join(mod.must_visit)}")
    if changes:
        comment = f"改好了！{'；'.join(changes)}。\n\n" + comment
    if validation.issues:
        quips = [i.lvdaner_quip for i in validation.issues[:2]]
        comment = comment + "\n\n" + "\n".join(quips)

    result = RoadbookResult(
        preference=pref,
        plan=plan,
        lvdaner_comment=comment,
        validation=validation,
    )
    if generate_image:
        result = generate_roadbook_outputs(result)

    save_roadbook(sid, result, source="replan")
    return result
