"""Single-day travel planner built on OR-Tools."""

from __future__ import annotations

import math

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.models.schemas import DayPlanResult, POI, ScheduleStop, TravelPreference


def _time_to_minutes(value: str) -> int:
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def _minutes_to_time(value: int) -> str:
    value = max(0, min(value, 24 * 60 - 1))
    return f"{value // 60:02d}:{value % 60:02d}"


def _haversine_km(a: POI, b: POI) -> float:
    radius = 6371.0
    lat1, lon1 = math.radians(a.lat), math.radians(a.lng)
    lat2, lon2 = math.radians(b.lat), math.radians(b.lng)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


def _travel_minutes(poi_a: POI, poi_b: POI) -> int:
    km = _haversine_km(poi_a, poi_b)
    if km < 1.0:
        speed = 4.5
        buffer = 8
    elif km < 3.0:
        speed = 12
        buffer = 8
    elif km < 8.0:
        speed = 18
        buffer = 12
    else:
        speed = 24
        buffer = 16
    return max(10, int(km / speed * 60) + buffer)


def _preferred_visit_window(poi: POI) -> tuple[int, int] | None:
    tags = set(poi.tags)
    text = f"{poi.name} {poi.category} {poi.description}"

    if "夜景" in tags:
        return (17 * 60, 21 * 60)
    if "日落" in text or "夕阳" in text:
        return (16 * 60, 19 * 60)
    if "日出" in text or " sunrise" in text.lower():
        return (6 * 60, 9 * 60)
    if "凌波门" in poi.name:
        return (16 * 60, 19 * 60)
    if "东湖" in tags and "出片" in tags:
        return (7 * 60, 10 * 60)
    if "出片" in tags and "自然" in tags:
        return (8 * 60, 10 * 60)
    return None


def _time_window_penalty(arrive_minute: int, window: tuple[int, int] | None) -> int:
    if window is None:
        return 0
    start, end = window
    if start <= arrive_minute <= end:
        return 0
    if arrive_minute < start:
        diff = start - arrive_minute
    else:
        diff = arrive_minute - end
    return max(0, diff // 10)


def _preferred_window_midpoint(poi: POI) -> int | None:
    window = _preferred_visit_window(poi)
    if window is None:
        return None
    start, end = window
    return (start + end) // 2


def _effective_visit_window(
    poi: POI,
    pref: TravelPreference,
    start_minute: int,
    end_minute: int,
) -> tuple[int, int]:
    open_minute = _time_to_minutes(poi.open_time)
    close_minute = _time_to_minutes(poi.close_time)
    window_start = max(start_minute, open_minute)
    window_end = min(end_minute, close_minute)

    preferred = _preferred_visit_window(poi)
    should_enforce_preferred = preferred is not None and (
        "出片" in pref.interests or "夜景" in poi.tags or "出片" in poi.tags
    )
    if not should_enforce_preferred:
        return window_start, window_end

    preferred_start, preferred_end = preferred
    constrained_start = max(window_start, preferred_start)
    constrained_end = min(window_end, preferred_end)
    if constrained_start < constrained_end:
        return constrained_start, constrained_end
    return window_start, window_end


def _interest_bonus(poi: POI, interests: list[str]) -> int:
    bonus = 0
    for tag in interests:
        if tag in poi.tags or tag in poi.category or tag in poi.name:
            bonus += 4
    return bonus


def _is_closed(poi: POI, weekday: int | None) -> bool:
    if weekday is None:
        return False
    return weekday in poi.closed_days


class DayPlanner:
    """Solve a one-day route with realistic stop and budget constraints."""

    def __init__(self, pois: list[POI]):
        self.pois = pois

    def solve(
        self,
        pref: TravelPreference,
        must_visit: list[str] | None = None,
        must_exclude: list[str] | None = None,
    ) -> DayPlanResult:
        weekday = pref.travel_date_weekday
        candidates = [poi for poi in self.pois if not _is_closed(poi, weekday)]
        if must_exclude:
            candidates = [
                poi
                for poi in candidates
                if not any(name in poi.name or poi.name in name for name in must_exclude)
            ]

        must_visit = must_visit or []
        for name in must_visit:
            for poi in self.pois:
                if (name in poi.name or poi.name in name) and poi not in candidates and not _is_closed(poi, weekday):
                    candidates.append(poi)
                    break

        if not candidates:
            return self._empty_result(pref, "当前没有可安排的点位，可以换个日期或放宽条件再试试。")

        depot = self._virtual_depot(pref.city, candidates)
        visit_candidates = [poi for poi in candidates if poi.id != depot.id]
        if not visit_candidates:
            visit_candidates = candidates

        nodes = [depot] + visit_candidates
        node_count = len(nodes)

        start_minute = _time_to_minutes(pref.start_time)
        end_minute = _time_to_minutes(pref.end_time)
        time_budget = max(180, end_minute - start_minute)
        max_stops = self._recommended_stop_limit(pref, visit_candidates, time_budget, must_visit)
        ticket_budget = self._ticket_budget_cap(pref)

        travel_matrix = [[0] * node_count for _ in range(node_count)]
        for i in range(node_count):
            for j in range(node_count):
                if i != j:
                    travel_matrix[i][j] = _travel_minutes(nodes[i], nodes[j])

        manager = pywrapcp.RoutingIndexManager(node_count, 1, 0)
        routing = pywrapcp.RoutingModel(manager)

        def transit_callback(from_index: int, to_index: int) -> int:
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            travel = travel_matrix[from_node][to_node]
            service = nodes[from_node].duration_minutes if from_node > 0 else 0
            return travel + service

        transit_idx = routing.RegisterTransitCallback(transit_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_idx)

        routing.AddDimension(transit_idx, time_budget, time_budget, True, "Time")
        time_dim = routing.GetDimensionOrDie("Time")

        for node_idx in range(1, node_count):
            poi = nodes[node_idx]
            index = manager.NodeToIndex(node_idx)
            open_minute, close_minute = _effective_visit_window(
                poi,
                pref,
                start_minute,
                end_minute,
            )
            time_dim.CumulVar(index).SetRange(
                max(0, open_minute - start_minute),
                min(time_budget, close_minute - start_minute),
            )

        time_dim.CumulVar(routing.Start(0)).SetRange(0, max(0, time_budget - 90))
        time_dim.CumulVar(routing.End(0)).SetRange(0, time_budget)

        def budget_callback(from_index: int) -> int:
            node = manager.IndexToNode(from_index)
            return 0 if node == 0 else nodes[node].student_ticket

        budget_idx = routing.RegisterUnaryTransitCallback(budget_callback)
        routing.AddDimension(budget_idx, 0, ticket_budget, True, "Budget")

        def stamina_callback(from_index: int) -> int:
            node = manager.IndexToNode(from_index)
            return 0 if node == 0 else nodes[node].stamina_cost

        stamina_idx = routing.RegisterUnaryTransitCallback(stamina_callback)
        routing.AddDimension(stamina_idx, 0, pref.max_stamina, True, "Stamina")

        def count_callback(from_index: int) -> int:
            node = manager.IndexToNode(from_index)
            return 0 if node == 0 else 1

        count_idx = routing.RegisterUnaryTransitCallback(count_callback)
        routing.AddDimension(count_idx, 0, max_stops, True, "StopCount")

        must_visit_nodes: set[int] = set()
        for name in must_visit:
            for node_idx in range(1, node_count):
                if name in nodes[node_idx].name or nodes[node_idx].name in name:
                    must_visit_nodes.add(node_idx)

        for node_idx in range(1, node_count):
            if node_idx in must_visit_nodes:
                continue
            poi = nodes[node_idx]
            score = poi.photo_score * 12 + _interest_bonus(poi, pref.interests)
            if pref.prefer_free and poi.student_ticket == 0:
                score += 12
            if "美食" in pref.interests and ("美食" in poi.category or "小吃" in poi.tags):
                score += 10
            skip_penalty = 1200 + score * 6
            routing.AddDisjunction([manager.NodeToIndex(node_idx)], skip_penalty)

        search_params = pywrapcp.DefaultRoutingSearchParameters()
        search_params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        search_params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        search_params.time_limit.FromSeconds(8)

        solution = routing.SolveWithParameters(search_params)
        if not solution:
            return self._fallback_greedy(pref, visit_candidates, depot, max_stops, ticket_budget)

        stops: list[ScheduleStop] = []
        index = routing.Start(0)
        previous_poi = depot
        current_time = start_minute

        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if node > 0:
                poi = nodes[node]
                travel = _travel_minutes(previous_poi, poi)
                arrive = current_time + travel
                open_minute = _time_to_minutes(poi.open_time)
                close_minute = _time_to_minutes(poi.close_time)
                if arrive < open_minute:
                    arrive = open_minute
                leave = min(arrive + poi.duration_minutes, close_minute)
                if leave <= arrive:
                    index = solution.Value(routing.NextVar(index))
                    continue
                stops.append(
                    ScheduleStop(
                        poi=poi,
                        arrive_time=_minutes_to_time(arrive),
                        leave_time=_minutes_to_time(leave),
                        travel_minutes_from_prev=travel,
                        cost=poi.student_ticket,
                    )
                )
                current_time = leave
                previous_poi = poi
            index = solution.Value(routing.NextVar(index))

        if not stops:
            return self._fallback_greedy(pref, visit_candidates, depot, max_stops, ticket_budget)

        stops = self._rebalance_photo_timing(stops, pref)

        return self._build_result(pref, stops, "OPTIMAL")

    def _recommended_stop_limit(
        self,
        pref: TravelPreference,
        candidates: list[POI],
        available_minutes: int,
        must_visit: list[str],
    ) -> int:
        average_stop_minutes = 80
        average_transfer_minutes = 22
        theoretical_limit = max(3, available_minutes // (average_stop_minutes + average_transfer_minutes))
        base_limit = min(6, theoretical_limit)
        if "美食" in pref.interests:
            base_limit = min(6, base_limit + 1)
        return max(len(must_visit), max(3, base_limit))

    def _ticket_budget_cap(self, pref: TravelPreference) -> int:
        food_reserve = self._estimate_food_cost(pref, expected_stop_count=4)
        transport_reserve = max(8, 4 * pref.group_size)
        return max(0, pref.budget - food_reserve - transport_reserve)

    def _estimate_food_cost(self, pref: TravelPreference, expected_stop_count: int) -> int:
        base = 18
        if "美食" in pref.interests:
            base += 8
        if expected_stop_count >= 5:
            base += 6
        return base * pref.group_size

    def _virtual_depot(self, city: str, candidates: list[POI]) -> POI:
        lat = sum(poi.lat for poi in candidates) / len(candidates)
        lng = sum(poi.lng for poi in candidates) / len(candidates)
        return POI(
            id="depot",
            name="出发点",
            city=city,
            lat=lat,
            lng=lng,
            category="枢纽",
            duration_minutes=0,
            open_time="00:00",
            close_time="23:59",
        )

    def _fallback_greedy(
        self,
        pref: TravelPreference,
        candidates: list[POI],
        depot: POI,
        max_stops: int,
        ticket_budget: int,
    ) -> DayPlanResult:
        ranked = sorted(
            candidates,
            key=lambda poi: (
                _preferred_window_midpoint(poi) is None,
                _preferred_window_midpoint(poi) or 0,
                poi.photo_score * 12
                + _interest_bonus(poi, pref.interests) * 3
                - poi.student_ticket
                - poi.stamina_cost * 2
            ),
        )

        stops: list[ScheduleStop] = []
        budget_used = 0
        stamina_used = 0
        current_poi = depot
        current_time = _time_to_minutes(pref.start_time)
        end_minute = _time_to_minutes(pref.end_time)

        for poi in ranked:
            if len(stops) >= max_stops:
                break
            if budget_used + poi.student_ticket > ticket_budget:
                continue
            if stamina_used + poi.stamina_cost > pref.max_stamina:
                continue

            travel = _travel_minutes(current_poi, poi)
            open_minute, close_minute = _effective_visit_window(
                poi,
                pref,
                _time_to_minutes(pref.start_time),
                end_minute,
            )
            arrive = max(current_time + travel, open_minute)
            leave = arrive + poi.duration_minutes
            if leave > end_minute or leave > close_minute:
                continue

            stops.append(
                ScheduleStop(
                    poi=poi,
                    arrive_time=_minutes_to_time(arrive),
                    leave_time=_minutes_to_time(leave),
                    travel_minutes_from_prev=travel,
                    cost=poi.student_ticket,
                )
            )
            budget_used += poi.student_ticket
            stamina_used += poi.stamina_cost
            current_time = leave
            current_poi = poi

        stops = self._rebalance_photo_timing(stops, pref)
        return self._build_result(pref, stops, "GREEDY_FALLBACK")

    def _rebalance_photo_timing(self, stops: list[ScheduleStop], pref: TravelPreference) -> list[ScheduleStop]:
        if len(stops) < 2:
            return stops

        optimized = list(stops)
        changed = True
        while changed:
            changed = False
            for index in range(len(optimized) - 1):
                current_score = self._timing_score(optimized)
                swapped = list(optimized)
                swapped[index], swapped[index + 1] = swapped[index + 1], swapped[index]
                swapped = self._rebuild_stop_times(swapped, pref)
                if swapped is None:
                    continue
                swapped_score = self._timing_score(swapped)
                if swapped_score > current_score:
                    optimized = swapped
                    changed = True
                    break

        return optimized

    def _timing_score(self, stops: list[ScheduleStop]) -> int:
        score = 0
        for stop in stops:
            arrive = _time_to_minutes(stop.arrive_time)
            preferred = _preferred_visit_window(stop.poi)
            score -= _time_window_penalty(arrive, preferred)
        return score

    def _rebuild_stop_times(self, stops: list[ScheduleStop], pref: TravelPreference) -> list[ScheduleStop] | None:
        rebuilt: list[ScheduleStop] = []
        current_time = _time_to_minutes(pref.start_time)
        end_minute = _time_to_minutes(pref.end_time)
        previous_poi = self._virtual_depot(pref.city, [stop.poi for stop in stops])

        for stop in stops:
            poi = stop.poi
            travel = _travel_minutes(previous_poi, poi)
            open_minute, close_minute = _effective_visit_window(
                poi,
                pref,
                _time_to_minutes(pref.start_time),
                end_minute,
            )
            arrive = max(current_time + travel, open_minute)
            leave = arrive + poi.duration_minutes
            if leave > end_minute or leave > close_minute:
                return None
            rebuilt.append(
                ScheduleStop(
                    poi=poi,
                    arrive_time=_minutes_to_time(arrive),
                    leave_time=_minutes_to_time(leave),
                    travel_minutes_from_prev=travel,
                    cost=poi.student_ticket,
                    transport_mode=stop.transport_mode,
                    transport_detail=stop.transport_detail,
                    transport_cost=stop.transport_cost,
                    distance_km=stop.distance_km,
                )
            )
            current_time = leave
            previous_poi = poi

        return rebuilt

    def _build_result(self, pref: TravelPreference, stops: list[ScheduleStop], status: str) -> DayPlanResult:
        ticket_total = sum(stop.cost for stop in stops)
        travel_total = sum(stop.travel_minutes_from_prev for stop in stops)
        photo_total = sum(stop.poi.photo_score for stop in stops)
        stamina_total = sum(stop.poi.stamina_cost for stop in stops)
        food_total = self._estimate_food_cost(pref, max(1, len(stops)))
        total_cost = ticket_total + food_total

        route_names = " -> ".join(stop.poi.name for stop in stops) or "（无安排）"
        summary = (
            f"{pref.city}一日游：{len(stops)}站，门票{ticket_total}元，"
            f"餐饮预估{food_total}元，当前总花费约{total_cost}元。路线：{route_names}"
        )

        return DayPlanResult(
            city=pref.city,
            stops=stops,
            total_ticket_cost=ticket_total,
            total_travel_minutes=travel_total,
            total_photo_score=photo_total,
            total_stamina=stamina_total,
            estimated_food_cost=food_total,
            total_cost=total_cost,
            transport_cost_total=0,
            solver_status=status,
            summary=summary,
        )

    def _empty_result(self, pref: TravelPreference, message: str) -> DayPlanResult:
        return DayPlanResult(
            city=pref.city,
            stops=[],
            total_ticket_cost=0,
            total_travel_minutes=0,
            total_photo_score=0,
            total_stamina=0,
            estimated_food_cost=0,
            total_cost=0,
            transport_cost_total=0,
            solver_status="INFEASIBLE",
            summary=message,
        )
