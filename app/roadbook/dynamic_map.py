"""动态交互地图 — 路线动画播放、站点联动、时间轴。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from app.models.schemas import RoadbookResult

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "output" / "roadbooks"

DYNAMIC_MAP_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0"/>
  <title>驴蛋儿 · 动态路书地图</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Microsoft YaHei", system-ui, sans-serif; background: #1a1a2e; color: #eee; height: 100vh; overflow: hidden; }
    #app { display: flex; height: 100vh; }
    #sidebar { width: 320px; background: #16213e; display: flex; flex-direction: column; border-right: 1px solid #0f3460; z-index: 1000; }
    #sidebar header { padding: 16px; background: #FF6B35; }
    #sidebar header h1 { font-size: 18px; }
    #sidebar header p { font-size: 12px; opacity: .9; margin-top: 4px; }
    #stop-list { flex: 1; overflow-y: auto; padding: 8px; }
    .stop-item { padding: 12px; margin-bottom: 6px; border-radius: 8px; background: #1a1a2e; cursor: pointer; border: 2px solid transparent; transition: all .2s; }
    .stop-item:hover { background: #0f3460; }
    .stop-item.active { border-color: #FF6B35; background: #0f3460; }
    .stop-item .num { display: inline-block; width: 24px; height: 24px; background: #FF6B35; color: white; border-radius: 50%; text-align: center; line-height: 24px; font-size: 12px; font-weight: bold; margin-right: 8px; }
    .stop-item .name { font-weight: bold; font-size: 14px; }
    .stop-item .meta { font-size: 11px; color: #aaa; margin-top: 4px; margin-left: 32px; }
    .transport-leg { padding: 6px 12px 6px 36px; font-size: 11px; color: #FFD166; border-left: 2px dashed #FF6B35; margin: 0 8px 4px 20px; }
    #map-wrap { flex: 1; position: relative; }
    #map { width: 100%; height: 100%; }
    #controls { position: absolute; bottom: 20px; left: 50%; transform: translateX(-50%); z-index: 1000; background: rgba(22,33,62,.95); padding: 12px 20px; border-radius: 16px; display: flex; align-items: center; gap: 12px; box-shadow: 0 4px 20px rgba(0,0,0,.4); min-width: 360px; }
    #play-btn { width: 44px; height: 44px; border-radius: 50%; border: none; background: #FF6B35; color: white; font-size: 18px; cursor: pointer; }
    #play-btn:hover { background: #e85d04; }
    #timeline { flex: 1; height: 6px; -webkit-appearance: none; background: #0f3460; border-radius: 3px; outline: none; }
    #timeline::-webkit-slider-thumb { -webkit-appearance: none; width: 16px; height: 16px; background: #FF6B35; border-radius: 50%; cursor: pointer; }
    #time-label { font-size: 12px; color: #FFD166; min-width: 90px; text-align: center; }
    #speed-select { background: #0f3460; color: #eee; border: none; padding: 6px 8px; border-radius: 6px; font-size: 12px; }
    .leaflet-popup-content { font-size: 13px; line-height: 1.5; }
    @media (max-width: 768px) {
      #app { flex-direction: column; }
      #sidebar { width: 100%; height: 35vh; }
      #map-wrap { height: 65vh; }
      #controls { min-width: 90%; bottom: 10px; }
    }
  </style>
</head>
<body>
<div id="app">
  <div id="sidebar">
    <header>
      <h1>驴蛋儿 · 动态路书</h1>
      <p>{{city}} · {{stop_count}}站 · 预算¥{{budget}} · 总计¥{{total_cost}} · 交通¥{{transport_cost}}</p>
    </header>
    <div id="stop-list"></div>
  </div>
  <div id="map-wrap">
    <div id="map"></div>
    <div id="controls">
      <button id="play-btn" title="播放路线">▶</button>
      <input type="range" id="timeline" min="0" max="{{max_idx}}" value="0" step="1"/>
      <span id="time-label">准备出发</span>
      <select id="speed-select">
        <option value="2000">慢速</option>
        <option value="1200" selected>正常</option>
        <option value="600">快速</option>
      </select>
    </div>
  </div>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const ROUTE = {{route_json}};
const COLOR = "#FF6B35";

const map = L.map("map", { zoomControl: true }).setView([ROUTE.center.lat, ROUTE.center.lng], 13);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "© OpenStreetMap",
  maxZoom: 18,
}).addTo(map);

const coords = ROUTE.stops.map(s => [s.lat, s.lng]);
const routeLine = L.polyline(coords, { color: COLOR, weight: 4, opacity: 0.5, dashArray: "8 8" }).addTo(map);
const activeLine = L.polyline([], { color: COLOR, weight: 5, opacity: 0.95 }).addTo(map);
map.fitBounds(routeLine.getBounds(), { padding: [40, 40] });

const markers = [];
ROUTE.stops.forEach((stop, i) => {
  const icon = L.divIcon({
    html: `<div style="background:${i===0?COLOR:'#555'};color:white;width:30px;height:30px;border-radius:50%;border:3px solid white;text-align:center;line-height:24px;font-weight:bold;font-size:13px;box-shadow:0 2px 8px rgba(0,0,0,.4);transition:all .3s;">${i+1}</div>`,
    iconSize: [30, 30], iconAnchor: [15, 15], className: "",
  });
  const m = L.marker([stop.lat, stop.lng], { icon }).addTo(map)
    .bindPopup(`<b>${i+1}. ${stop.name}</b><br>⏰ ${stop.arrive}-${stop.leave}<br>🎫 ¥${stop.cost} · 📸 ${stop.photo_score}/10<br>${stop.desc}${stop.transport_detail ? "<br><b>到达：</b>"+stop.transport_detail : ""}`);
  markers.push(m);
});

// 移动的小驴标记
const donkeyIcon = L.divIcon({
  html: '<div style="font-size:28px;filter:drop-shadow(0 2px 4px rgba(0,0,0,.5));">🫏</div>',
  iconSize: [32, 32], iconAnchor: [16, 16], className: "",
});
const mover = L.marker(coords[0], { icon: donkeyIcon, zIndexOffset: 1000 }).addTo(map);

// 侧边栏（含交通方式）
const listEl = document.getElementById("stop-list");
ROUTE.stops.forEach((stop, i) => {
  if (i > 0 && stop.transport_detail) {
    const t = document.createElement("div");
    t.className = "transport-leg";
    t.textContent = `${stop.transport_icon || "→"} ${stop.transport_detail}`;
    listEl.appendChild(t);
  }
  const el = document.createElement("div");
  el.className = "stop-item" + (i===0?" active":"");
  el.dataset.idx = i;
  el.innerHTML = `<span class="num">${i+1}</span><span class="name">${stop.name}</span><div class="meta">${stop.arrive}-${stop.leave} · 门票¥${stop.cost} · 出片${stop.photo_score}</div>`;
  el.onclick = () => goToStop(i, true);
  listEl.appendChild(el);
});

let currentIdx = 0;
let playing = false;
let playTimer = null;

function goToStop(idx, fly) {
  currentIdx = idx;
  document.querySelectorAll(".stop-item").forEach((el, i) => el.classList.toggle("active", i === idx));
  document.getElementById("timeline").value = idx;
  const stop = ROUTE.stops[idx];
  document.getElementById("time-label").textContent = `${stop.arrive} ${stop.name}`;

  activeLine.setLatLngs(coords.slice(0, idx + 1));
  mover.setLatLng(coords[idx]);
  markers.forEach((m, i) => {
    const el = m.getElement();
    if (el) {
      const div = el.querySelector("div");
      if (div) { div.style.background = i <= idx ? COLOR : "#555"; div.style.transform = i === idx ? "scale(1.2)" : "scale(1)"; }
    }
  });
  if (fly) map.flyTo(coords[idx], 15, { duration: 0.8 });
  if (idx < coords.length - 1) {
    mover.setLatLng(coords[idx]);
  }
}

function playRoute() {
  if (playing) {
    playing = false;
    clearInterval(playTimer);
    document.getElementById("play-btn").textContent = "▶";
    return;
  }
  playing = true;
  document.getElementById("play-btn").textContent = "⏸";
  if (currentIdx >= ROUTE.stops.length - 1) currentIdx = -1;
  const speed = parseInt(document.getElementById("speed-select").value);
  playTimer = setInterval(() => {
    currentIdx++;
    if (currentIdx >= ROUTE.stops.length) {
      playing = false;
      clearInterval(playTimer);
      document.getElementById("play-btn").textContent = "▶";
      return;
    }
    goToStop(currentIdx, true);
  }, speed);
}

document.getElementById("play-btn").onclick = playRoute;
document.getElementById("timeline").oninput = (e) => { playing = false; clearInterval(playTimer); document.getElementById("play-btn").textContent = "▶"; goToStop(parseInt(e.target.value), true); };
goToStop(0, false);
</script>
</body>
</html>
"""


def _route_payload(result: RoadbookResult) -> dict:
    from app.solver.transport import MODE_ICON

    stops = result.plan.stops
    lats = [s.poi.lat for s in stops]
    lngs = [s.poi.lng for s in stops]
    return {
        "city": result.preference.city,
        "budget": result.preference.budget,
        "total_cost": result.plan.total_cost,
        "transport_cost": result.plan.transport_cost_total,
        "route_guide": result.plan.route_guide,
        "center": {"lat": sum(lats) / len(lats), "lng": sum(lngs) / len(lngs)},
        "stops": [
            {
                "name": s.poi.name,
                "lat": s.poi.lat,
                "lng": s.poi.lng,
                "arrive": s.arrive_time,
                "leave": s.leave_time,
                "cost": s.cost,
                "photo_score": s.poi.photo_score,
                "desc": s.poi.description[:60],
                "travel_min": s.travel_minutes_from_prev,
                "transport_mode": s.transport_mode,
                "transport_detail": s.transport_detail,
                "transport_icon": MODE_ICON.get(s.transport_mode, "→"),
                "transport_cost": s.transport_cost,
                "distance_km": s.distance_km,
            }
            for s in stops
        ],
    }


def generate_dynamic_map_html(result: RoadbookResult) -> str | None:
    if not result.plan.stops:
        return None

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUTPUT_DIR / f"roadbook_map_{ts}.html"

    route = _route_payload(result)
    html = (
        DYNAMIC_MAP_HTML.replace("{{city}}", result.preference.city)
        .replace("{{stop_count}}", str(len(route["stops"])))
        .replace("{{budget}}", str(result.preference.budget))
        .replace("{{total_cost}}", str(result.plan.total_cost))
        .replace("{{transport_cost}}", str(result.plan.transport_cost_total))
        .replace("{{max_idx}}", str(max(0, len(route["stops"]) - 1)))
        .replace("{{route_json}}", json.dumps(route, ensure_ascii=False))
    )
    out_path.write_text(html, encoding="utf-8")
    return str(out_path)


def route_to_json(result: RoadbookResult) -> dict:
    return _route_payload(result)
