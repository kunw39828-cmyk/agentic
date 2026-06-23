from __future__ import annotations

import json
import sqlite3
from hashlib import pbkdf2_hmac
import hmac
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "travel_data.db"
SCHEMA_PATH = DATA_DIR / "travel_schema.sql"
CITY_SEED_PATH = DATA_DIR / "popular_cities.json"
WUHAN_POI_PATH = DATA_DIR / "wuhan_pois.json"
QINGDAO_POI_PATH = DATA_DIR / "qingdao_pois.json"


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or os.urandom(16).hex()
    derived = pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return f"{salt}${derived.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    if "$" not in password_hash:
        return False
    salt, expected = password_hash.split("$", 1)
    actual = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(actual, expected)


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database(force_reseed: bool = False) -> None:
    with get_connection() as conn:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)
        if force_reseed:
            conn.execute("DELETE FROM poi_tags")
            conn.execute("DELETE FROM pois")
            conn.execute("DELETE FROM cities")
        _seed_cities(conn)
        _seed_wuhan_pois(conn)
        _seed_qingdao_pois(conn)
        _seed_demo_user(conn)
        conn.commit()


def get_user_by_username(username: str) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, username, password_hash, display_name, is_active
            FROM users
            WHERE username = ?
            """,
            (username,),
        ).fetchone()


def upsert_user(username: str, password: str, display_name: str, is_active: bool = True) -> None:
    password_hash = hash_password(password)
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO users (username, password_hash, display_name, is_active)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                password_hash=excluded.password_hash,
                display_name=excluded.display_name,
                is_active=excluded.is_active,
                updated_at=CURRENT_TIMESTAMP
            """,
            (username, password_hash, display_name, 1 if is_active else 0),
        )
        conn.commit()


def _seed_cities(conn: sqlite3.Connection) -> None:
    cities = json.loads(CITY_SEED_PATH.read_text(encoding="utf-8"))
    conn.executemany(
        """
        INSERT INTO cities (
            code, name, province, city_tier, is_popular, latitude, longitude, aliases
        ) VALUES (
            :code, :name, :province, :city_tier, :is_popular, :latitude, :longitude, :aliases
        )
        ON CONFLICT(code) DO UPDATE SET
            name=excluded.name,
            province=excluded.province,
            city_tier=excluded.city_tier,
            is_popular=excluded.is_popular,
            latitude=excluded.latitude,
            longitude=excluded.longitude,
            aliases=excluded.aliases
        """,
        [
            {
                **city,
                "aliases": json.dumps(city.get("aliases", []), ensure_ascii=False),
                "is_popular": 1 if city.get("is_popular", True) else 0,
            }
            for city in cities
        ],
    )


def _seed_wuhan_pois(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM pois WHERE city_code = ?", ("wuhan",)).fetchone()[0]
    if count:
        return

    raw_pois = json.loads(WUHAN_POI_PATH.read_text(encoding="utf-8"))
    poi_rows = []
    tag_rows: list[tuple[str, str]] = []
    for poi in raw_pois:
        poi_rows.append(
            {
                "id": poi["id"],
                "city_code": "wuhan",
                "name": poi["name"],
                "category": poi["category"],
                "lat": poi["lat"],
                "lng": poi["lng"],
                "ticket_price": poi.get("ticket_price", 0),
                "student_ticket": poi.get("student_ticket", 0),
                "duration_minutes": poi.get("duration_minutes", 60),
                "open_time": poi.get("open_time", "09:00"),
                "close_time": poi.get("close_time", "18:00"),
                "closed_days": json.dumps(poi.get("closed_days", []), ensure_ascii=False),
                "photo_score": poi.get("photo_score", 5),
                "stamina_cost": poi.get("stamina_cost", 3),
                "description": poi.get("description", ""),
                "source": "seed_wuhan_json",
            }
        )
        for tag in poi.get("tags", []):
            tag_rows.append((poi["id"], tag))

    conn.executemany(
        """
        INSERT INTO pois (
            id, city_code, name, category, lat, lng, ticket_price, student_ticket,
            duration_minutes, open_time, close_time, closed_days, photo_score,
            stamina_cost, description, source
        ) VALUES (
            :id, :city_code, :name, :category, :lat, :lng, :ticket_price, :student_ticket,
            :duration_minutes, :open_time, :close_time, :closed_days, :photo_score,
            :stamina_cost, :description, :source
        )
        """,
        poi_rows,
    )
    conn.executemany(
        "INSERT INTO poi_tags (poi_id, tag) VALUES (?, ?)",
        tag_rows,
    )


def _seed_qingdao_pois(conn: sqlite3.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM pois WHERE city_code = ?", ("qingdao",)).fetchone()[0]
    if count:
        return

    raw_pois = json.loads(QINGDAO_POI_PATH.read_text(encoding="utf-8"))
    poi_rows = []
    tag_rows: list[tuple[str, str]] = []
    for poi in raw_pois:
        poi_rows.append(
            {
                "id": poi["id"],
                "city_code": "qingdao",
                "name": poi["name"],
                "category": poi["category"],
                "lat": poi["lat"],
                "lng": poi["lng"],
                "ticket_price": poi.get("ticket_price", 0),
                "student_ticket": poi.get("student_ticket", 0),
                "duration_minutes": poi.get("duration_minutes", 60),
                "open_time": poi.get("open_time", "09:00"),
                "close_time": poi.get("close_time", "18:00"),
                "closed_days": json.dumps(poi.get("closed_days", []), ensure_ascii=False),
                "photo_score": poi.get("photo_score", 5),
                "stamina_cost": poi.get("stamina_cost", 3),
                "description": poi.get("description", ""),
                "source": "seed_qingdao_json",
            }
        )
        for tag in poi.get("tags", []):
            tag_rows.append((poi["id"], tag))

    conn.executemany(
        """
        INSERT INTO pois (
            id, city_code, name, category, lat, lng, ticket_price, student_ticket,
            duration_minutes, open_time, close_time, closed_days, photo_score,
            stamina_cost, description, source
        ) VALUES (
            :id, :city_code, :name, :category, :lat, :lng, :ticket_price, :student_ticket,
            :duration_minutes, :open_time, :close_time, :closed_days, :photo_score,
            :stamina_cost, :description, :source
        )
        """,
        poi_rows,
    )
    conn.executemany(
        "INSERT INTO poi_tags (poi_id, tag) VALUES (?, ?)",
        tag_rows,
    )


def _seed_demo_user(conn: sqlite3.Connection) -> None:
    existing = conn.execute(
        "SELECT id FROM users WHERE username = ?",
        ("admin",),
    ).fetchone()
    if existing:
        return

    conn.execute(
        """
        INSERT INTO users (username, password_hash, display_name, is_active)
        VALUES (?, ?, ?, 1)
        """,
        (
            "admin",
            hash_password("123456"),
            "WK",
        ),
    )
