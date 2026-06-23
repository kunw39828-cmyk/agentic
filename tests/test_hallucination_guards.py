import unittest

from app.agent.grounding import build_grounded_reply
from app.data.poi_loader import UnsupportedCityError, get_pois_by_city
from app.llm.intent_parser import parse_travel_intent
from app.models.schemas import DayPlanResult, POI, ScheduleStop, TravelPreference
from app.solver.validate import validate_schedule


class HallucinationGuardTests(unittest.TestCase):
    def test_non_wuhan_city_is_not_silently_mapped(self):
        pref = parse_travel_intent("北京一日游，预算 100，想拍照")
        self.assertEqual(pref.city, "北京")
        with self.assertRaises(UnsupportedCityError):
            get_pois_by_city(pref.city)

    def test_missing_weekday_stays_unknown(self):
        pref = parse_travel_intent("100块武汉一日游，想出片和美食")
        self.assertIsNone(pref.travel_date_weekday)

    def test_validation_does_not_invent_closed_day(self):
        poi = POI(
            id="poi-1",
            name="测试点",
            lat=30.0,
            lng=114.0,
            category="景点",
            closed_days=[0, 1, 2, 3, 4, 5, 6],
        )
        plan = DayPlanResult(
            city="武汉",
            stops=[
                ScheduleStop(
                    poi=poi,
                    arrive_time="10:00",
                    leave_time="11:00",
                )
            ],
            total_ticket_cost=0,
            total_travel_minutes=0,
            total_photo_score=5,
            total_stamina=3,
            estimated_food_cost=20,
            transport_cost_total=0,
            total_cost=20,
            solver_status="TEST",
            summary="test",
        )
        pref = TravelPreference(travel_date_weekday=None)
        result = validate_schedule(plan, pref)
        self.assertFalse(any(issue.code == "closed_day" for issue in result.issues))
        self.assertIn("闭馆日暂未校验", result.summary)

    def test_grounded_plan_reply_uses_structured_payload(self):
        reply = build_grounded_reply(
            {
                "total_cost": 88,
                "ticket_cost": 20,
                "transport_cost": 8,
                "food_estimate": 60,
                "stops": [
                    {"name": "黄鹤楼", "time": "09:00-10:30"},
                    {"name": "昙华林", "time": "11:00-12:00"},
                ],
                "validation": {"issues": []},
            }
        )
        self.assertIsNotNone(reply)
        self.assertIn("88", reply)
        self.assertIn("黄鹤楼", reply)
        self.assertIn("昙华林", reply)


if __name__ == "__main__":
    unittest.main()
