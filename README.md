# 🐴 驴蛋儿 Lvdaner

> **用最少的钱，走最野的路** — 面向大学生的 AI 穷游智能体（多 Agent 协作）

[![Python](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2.6-green)](https://langchain-ai.github.io/langgraph/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-teal)](https://fastapi.tiangolo.com/)
[![OR-Tools](https://img.shields.io/badge/OR--Tools-9.10+-red)](https://developers.google.com/optimization)

---

## ✨ 核心能力

| 能力 | 说明 |
|------|------|
| 🗺️ **智能路线规划** | LLM 意图理解 + OR-Tools 约束求解，预算·体力·闭馆·出片指数全约束 |
| ✈️🚄 **交通比价** | 机票/火车票搜索，按性价比评分排序，一键跳转预订 |
| 🏨 **酒店推荐** | 青旅/经济型/舒适型比价，评分·距市中心距离·设施综合排序 |
| 🎫 **门票比价** | 跨平台（美团/携程/官方）门票比价，学生优惠优先 |
| 🧠 **多 Agent 协作** | Supervisor + 4 Specialist 并行搜索，复杂需求自动拆分 |
| 📊 **性价比评分** | 价格(40%) + 便利(20%) + 评价(20%) + 折扣(20%) 综合打分 |
| 🗺️ **动态地图** | 路线动画播放、站点联动、时间轴拖拽 |
| 📸 **路书长图** | 含静态路线图 PNG，适合分享 |

---

## 🏗️ 架构

### 多智能体架构（v0.3）

```
用户输入
   ↓
🧠 Supervisor Agent（意图解析 + 任务分发）
   ↓ send() 并行分发
┌──────────┬──────────┬──────────┬──────────┐
▼          ▼          ▼          ▼          │
🗺️ Route   ✈️🚄      🏨 Hotel   🎫 Ticket  │
Specialist Transport  Specialist Specialist │
│          Specialist │          │          │
│ 5 tools  │ 3 tools  │ 1 tool   │ 2 tools  │
└────┬─────┴────┬─────┴────┬─────┴────┬─────┘
     └──────────┼──────────┼──────────┘
                ▼
          📝 Synthesizer（汇总 → 自然语言回复）
```

### 单 Agent 回退（简单查询）

```
用户输入 → 驴蛋儿 ReAct Agent（12 tools）→ 回复
```

### 路由策略

| 场景 | 示例 | 走哪个 |
|------|------|:--:|
| 单领域查询 | "100块武汉一日游" | 单 Agent |
| 单领域查询 | "北京到武汉机票" | 单 Agent |
| 跨城旅行 | "北京去武汉玩" | 多 Agent |
| 多领域需求 | "规划路线+搜机票+订酒店" | 多 Agent 并行 |
| 一键推荐 | "帮我订北京到武汉的" | 多 Agent |

---

## 🚀 快速开始

### 环境

```bash
pip install -r requirements.txt
```

### 配置

```bash
cp .env.example .env
# 编辑 .env，填写 OPENAI_API_KEY
```

| 配置项 | 说明 | 默认 |
|--------|------|------|
| `OPENAI_API_KEY` | 大模型 Key（DeepSeek/OpenAI/通义千问） | 必填 |
| `OPENAI_API_BASE` | API 地址 | `https://api.deepseek.com/v1` |
| `MODEL_NAME` | 模型名 | `deepseek-chat` |
| `TRAVEL_API_PROVIDER` | 比价数据源 `mock` / `juhe` | `mock` |
| `JUHE_API_KEY` | 聚合数据 Key（使用真实数据时填） | 可选 |

### 聊天模式

```powershell
cd "C:\Users\wk\Desktop\大模型项目"
.\.venv_shared\Scripts\Activate.ps1
python agent.py
```

进入对话后可直接说：

- `100块武汉一日游，想出片爱吃` → 路线规划
- `北京到武汉的机票，200以内` → 机票比价
- `武汉住一晚青旅，一晚不超过80` → 酒店推荐
- `帮我推荐武汉最划算的景点门票` → 门票比价
- `北京去武汉玩3天，500预算，一键推荐` → **多 Agent 并行推荐**
- `武汉有哪些免费景点？` → 景点查询
- `帮我查一下黄鹤楼` → 单点详情

输入 `quit` 退出。

### 单次提问

```powershell
python agent.py "150块武汉穷游，拍照+美食，尽量免费"
```

---

## 🔧 技术栈

| 维度 | 选型 |
|------|------|
| 多智能体编排 | LangGraph StateGraph + Supervisor |
| 单 Agent 回退 | LangGraph `create_react_agent` |
| 约束求解 | OR-Tools 路由优化（预算/体力/时间窗） |
| 性价比评分 | 四维加权算法（价格/便利/评价/折扣） |
| 数据提供 | 策略模式（Mock / 聚合数据） |
| 后端 | Python + FastAPI |
| 向量检索 | Qdrant + BGE-M3 |
| 地图 | 高德 API + Leaflet.js |
| 数据存储 | SQLite + MongoDB |

---

## 📁 项目结构

```
大模型项目/
├── agent.py                      # CLI 入口 ★
├── app/
│   ├── agent/                    # 单 Agent 对话引擎
│   │   ├── core.py               #   LvdanerAgent（路由分发：单/多 Agent）
│   │   ├── tools.py              #   12 个 LangChain 工具 ★
│   │   ├── prompts.py            #   系统提示词
│   │   ├── conversation.py       #   多轮对话状态管理
│   │   └── grounding.py          #   工具输出格式化
│   │
│   ├── agents/                   # 多 Agent 编排 ★
│   │   ├── supervisor.py         #   Supervisor + 并行分发 + StateGraph
│   │   ├── specialists.py        #   4 个领域专家（Route/Transport/Hotel/Ticket）
│   │   └── synthesizer.py        #   结果汇总
│   │
│   ├── services/                 # 比价服务层 ★
│   │   ├── base.py               #   AbstractTravelProvider 抽象基类
│   │   ├── mock_provider.py      #   Mock 数据（真实感模拟）
│   │   ├── juhe_provider.py      #   聚合数据 API 接入
│   │   ├── price_scorer.py       #   性价比评分算法
│   │   ├── recommender.py        #   综合推荐引擎
│   │   └── registry.py           #   Provider 工厂
│   │
│   ├── solver/                   # 约束求解
│   │   ├── day_planner.py        #   OR-Tools 单日路线优化
│   │   ├── transport.py          #   市内交通（地铁/公交/骑行/步行）
│   │   ├── validate.py           #   路线校验（闭馆/预算/体力）
│   │   └── replan.py             #   路线修改解析
│   │
│   ├── models/schemas.py         # 数据模型（POI/路线/机票/火车票/酒店/门票）
│   ├── pipeline.py               # 核心管线（意图→求解→校验→路书）
│   ├── main.py                   # FastAPI 服务
│   ├── config.py                 # 配置管理
│   ├── data/                     # 数据层
│   │   ├── poi_loader.py         #   多城市 POI 加载
│   │   ├── db.py                 #   SQLite 初始化
│   │   └── mongo_store.py        #   MongoDB 会话存储
│   ├── roadbook/                 # 路书 & 地图生成
│   │   ├── generator.py          #   路书长图（Pillow）
│   │   └── dynamic_map.py        #   动态地图 HTML
│   ├── rag/                      # RAG 知识检索
│   ├── tools/                    # 外部工具
│   │   ├── amap_routes.py        #   高德路线规划
│   │   └── origin_lookup.py      #   出发地识别
│   └── llm/intent_parser.py      # LLM 意图解析
│
├── data/
│   ├── wuhan_pois.json           # 15 个武汉 POI
│   ├── wuhan_metro.json          # 武汉地铁站数据
│   └── travel_schema.sql         # 数据库 Schema
│
├── tests/                        # 测试
├── scripts/                      # 工具脚本
├── requirements.txt
├── .env / .env.example
└── README.md
```

---

## 📡 API

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

### 对话

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/chat` | 对话（支持多轮 session） |
| `POST` | `/api/v1/plan` | 直接走规划管线 |

### 比价搜索 ★

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/travel/search-flights` | 机票比价 |
| `POST` | `/api/v1/travel/search-trains` | 火车票比价 |
| `POST` | `/api/v1/travel/search-hotels` | 酒店比价 |
| `POST` | `/api/v1/travel/search-tickets` | 景点门票比价 |
| `POST` | `/api/v1/travel/recommend` | 一键综合推荐 |

### 其他

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/health` | 健康检查 |
| `GET` | `/map?session_id=xxx` | 动态地图 |
| `GET` | `/api/v1/roadbook/{filename}` | 路书文件 |
| `POST` | `/api/v1/rag/search` | 知识库检索 |
| `POST` | `/api/v1/auth/login` | 登录 |

---

## 🛠️ 12 个 Agent 工具

| 工具 | 领域 | 说明 |
|------|------|------|
| `plan_roadbook` | 🗺️ Route | 一日游路线规划 |
| `replan_roadbook` | 🗺️ Route | 修改已有路线 |
| `validate_schedule` | 🗺️ Route | 路线校验 |
| `list_wuhan_pois` | 🗺️ Route | POI 列表搜索 |
| `get_poi_detail` | 🗺️ Route | POI 详情查询 |
| `search_flights` | ✈️ Transport | 机票搜索比价 |
| `search_trains` | 🚄 Transport | 火车票搜索比价 |
| `estimate_commute` | 🚌 Transport | 通勤时间估算 |
| `search_hotels` | 🏨 Hotel | 酒店搜索比价 |
| `search_scenic_tickets` | 🎫 Ticket | 景点门票比价 |
| `search_city_knowledge` | 📚 RAG | 本地知识检索 |
| `recommend_best_booking` | 🧠 All | 综合比价推荐 |

---

## 📊 性价比评分算法

```
综合分 = 价格分(40%) + 便利分(20%) + 评价分(20%) + 折扣分(20%)

价格分：在用户预算内→满分，超出→递减
便利分：航班时长短/酒店距市中心近/快速通道→高分
评价分：评分高/航司信誉好/平台可靠→高分
折扣分：学生票/早鸟/折扣力度大→高分
```

---

## 🗺️ 路线图

| 阶段 | 目标 | 状态 |
|------|------|:--:|
| **0 原型** | 单 Agent + OR-Tools + 武汉 15 POI | ✅ |
| **0.5 比价** | 机票/火车票/酒店/门票 Mock 比价 + 性价比评分 | ✅ |
| **0.6 多 Agent** | Supervisor + 4 Specialist 并行 | ✅ |
| **1 MVP** | uni-app Android/小程序 + PostGIS 50+ POI + 聚合数据真实 API | 🔲 |
| **2 增长** | 多人协作 + AA 账本 + 社交分享 | 🔲 |
| **3 生态** | 严选预订 + Pro 会员 + UGC 攻略 | 🔲 |

---

## 🧪 测试

```powershell
cd "C:\Users\wk\Desktop\大模型项目"
.\.venv_shared\Scripts\Activate.ps1
python -m pytest tests/ -v
```

测试覆盖：
- 对话状态提取（`test_conversation_state.py`）
- 城市检测（`test_city_detection.py`）
- RAG 路由（`test_rag_routing.py`）
- 幻觉防范（`test_hallucination_guards.py`）
- 拍照时机优化（`test_photo_timing.py`）
- 行李清单拆分（`test_packing_intent.py`）

---

## 📝 许可

MIT
