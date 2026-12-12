# /// script
# requires-python = "==3.11.*"
# dependencies = [
#   "pyswisseph==2.10.3.2",
#   "tzfpy>=1.0.0",
#   "tzdata>=2024.1",
# ]
# ///
"""
Classical Western Horary Astrology Ephemeris & Dynamics Engine (Whole Sign Houses).
Deterministic calculation of Tropical Whole Sign charts, essential dignities,
receptions, planetary hours, perfection/void-of-course simulations, and SVG output.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import swisseph as swe
import tzfpy

# ---------------------------------------------------------------------------
# Constants & Classical Tables
# ---------------------------------------------------------------------------

SIGNS = [
    {"idx": 0, "en": "Aries", "zh": "白羊座", "short_zh": "白羊", "symbol": "♈", "element": "Fire", "modality": "Cardinal", "ruler": "Mars"},
    {"idx": 1, "en": "Taurus", "zh": "金牛座", "short_zh": "金牛", "symbol": "♉", "element": "Earth", "modality": "Fixed", "ruler": "Venus"},
    {"idx": 2, "en": "Gemini", "zh": "双子座", "short_zh": "双子", "symbol": "♊", "element": "Air", "modality": "Mutable", "ruler": "Mercury"},
    {"idx": 3, "en": "Cancer", "zh": "巨蟹座", "short_zh": "巨蟹", "symbol": "♋", "element": "Water", "modality": "Cardinal", "ruler": "Moon"},
    {"idx": 4, "en": "Leo", "zh": "狮子座", "short_zh": "狮子", "symbol": "♌", "element": "Fire", "modality": "Fixed", "ruler": "Sun"},
    {"idx": 5, "en": "Virgo", "zh": "处女座", "short_zh": "处女", "symbol": "♍", "element": "Earth", "modality": "Mutable", "ruler": "Mercury"},
    {"idx": 6, "en": "Libra", "zh": "天秤座", "short_zh": "天秤", "symbol": "♎", "element": "Air", "modality": "Cardinal", "ruler": "Venus"},
    {"idx": 7, "en": "Scorpio", "zh": "天蝎座", "short_zh": "天蝎", "symbol": "♏", "element": "Water", "modality": "Fixed", "ruler": "Mars"},
    {"idx": 8, "en": "Sagittarius", "zh": "射手座", "short_zh": "射手", "symbol": "♐", "element": "Fire", "modality": "Mutable", "ruler": "Jupiter"},
    {"idx": 9, "en": "Capricorn", "zh": "摩羯座", "short_zh": "摩羯", "symbol": "♑", "element": "Earth", "modality": "Cardinal", "ruler": "Saturn"},
    {"idx": 10, "en": "Aquarius", "zh": "水瓶座", "short_zh": "水瓶", "symbol": "♒", "element": "Air", "modality": "Fixed", "ruler": "Saturn"},
    {"idx": 11, "en": "Pisces", "zh": "双鱼座", "short_zh": "双鱼", "symbol": "♓", "element": "Water", "modality": "Mutable", "ruler": "Jupiter"},
]

CLASSICAL_PLANETS = [
    ("Sun", "太阳", "☉", swe.SUN),
    ("Moon", "月亮", "☽", swe.MOON),
    ("Mercury", "水星", "☿", swe.MERCURY),
    ("Venus", "金星", "♀", swe.VENUS),
    ("Mars", "火星", "♂", swe.MARS),
    ("Jupiter", "木星", "♃", swe.JUPITER),
    ("Saturn", "土星", "♄", swe.SATURN),
]

OUTER_PLANETS = [
    ("Uranus", "天王星", "♅", swe.URANUS),
    ("Neptune", "海王星", "♆", swe.NEPTUNE),
    ("Pluto", "冥王星", "♇", swe.PLUTO),
]

PLANET_ZH = {
    "Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星",
    "Mars": "火星", "Jupiter": "木星", "Saturn": "土星",
    "Uranus": "天王星", "Neptune": "海王星", "Pluto": "冥王星",
    "NorthNode": "北交点", "SouthNode": "南交点", "PartOfFortune": "福点",
}

PLANET_SYM = {
    "Sun": "☉", "Moon": "☽", "Mercury": "☿", "Venus": "♀",
    "Mars": "♂", "Jupiter": "♃", "Saturn": "♄",
    "Uranus": "♅", "Neptune": "♆", "Pluto": "♇",
    "NorthNode": "☊", "SouthNode": "☋", "PartOfFortune": "⊗",
}

MOIETY = {
    "Sun": 7.5, "Moon": 6.0, "Saturn": 4.5, "Jupiter": 4.5,
    "Mars": 3.5, "Venus": 3.5, "Mercury": 3.5,
}

# Average speeds for Translation / Collection relative speed comparison
CLASSICAL_SPEED_RANK = {
    "Moon": 7, "Mercury": 6, "Venus": 5, "Sun": 4,
    "Mars": 3, "Jupiter": 2, "Saturn": 1,
}

PTOLEMAIC_ASPECTS = [
    ("Conjunction", "合相", "☌", 0.0),
    ("Sextile", "六合", "⚹", 60.0),
    ("Square", "四分(刑)", "□", 90.0),
    ("Trine", "三分(拱)", "△", 120.0),
    ("Opposition", "对分(冲)", "☍", 180.0),
]

# Domicile, Exaltation, Detriment, Fall by sign_idx (0..11)
ESSENTIAL_BASE = {
    0: {"domicile": "Mars", "exaltation": "Sun", "detriment": "Venus", "fall": "Saturn"},
    1: {"domicile": "Venus", "exaltation": "Moon", "detriment": "Mars", "fall": None},
    2: {"domicile": "Mercury", "exaltation": None, "detriment": "Jupiter", "fall": None},
    3: {"domicile": "Moon", "exaltation": "Jupiter", "detriment": "Saturn", "fall": "Mars"},
    4: {"domicile": "Sun", "exaltation": None, "detriment": "Saturn", "fall": None},
    5: {"domicile": "Mercury", "exaltation": "Mercury", "detriment": "Jupiter", "fall": "Venus"},
    6: {"domicile": "Venus", "exaltation": "Saturn", "detriment": "Mars", "fall": "Sun"},
    7: {"domicile": "Mars", "exaltation": None, "detriment": "Venus", "fall": "Moon"},
    8: {"domicile": "Jupiter", "exaltation": None, "detriment": "Mercury", "fall": None},
    9: {"domicile": "Saturn", "exaltation": "Mars", "detriment": "Moon", "fall": "Jupiter"},
    10: {"domicile": "Saturn", "exaltation": None, "detriment": "Sun", "fall": None},
    11: {"domicile": "Jupiter", "exaltation": "Venus", "detriment": "Mercury", "fall": "Mercury"},
}

TRIPLICITY_DOROTHEAN = {
    "Fire": {"day": "Sun", "night": "Jupiter", "part": "Saturn"},
    "Earth": {"day": "Venus", "night": "Moon", "part": "Mars"},
    "Air": {"day": "Saturn", "night": "Mercury", "part": "Jupiter"},
    "Water": {"day": "Venus", "night": "Mars", "part": "Moon"},
}

TRIPLICITY_LILLY = {
    "Fire": {"day": "Sun", "night": "Jupiter", "part": "Saturn"},
    "Earth": {"day": "Venus", "night": "Moon", "part": "Mars"},
    "Air": {"day": "Saturn", "night": "Mercury", "part": "Jupiter"},
    "Water": {"day": "Mars", "night": "Mars", "part": "Moon"},
}

TERMS_PTOLEMAIC = {
    0: [("Jupiter", 6), ("Venus", 14), ("Mercury", 21), ("Mars", 26), ("Saturn", 30)],
    1: [("Venus", 8), ("Mercury", 15), ("Jupiter", 22), ("Saturn", 26), ("Mars", 30)],
    2: [("Mercury", 7), ("Jupiter", 14), ("Venus", 21), ("Saturn", 25), ("Mars", 30)],
    3: [("Mars", 6), ("Jupiter", 13), ("Mercury", 20), ("Venus", 27), ("Saturn", 30)],
    4: [("Saturn", 6), ("Mercury", 13), ("Venus", 19), ("Jupiter", 25), ("Mars", 30)],
    5: [("Mercury", 7), ("Venus", 13), ("Jupiter", 18), ("Saturn", 24), ("Mars", 30)],
    6: [("Saturn", 6), ("Venus", 11), ("Jupiter", 19), ("Mercury", 24), ("Mars", 30)],
    7: [("Mars", 6), ("Jupiter", 14), ("Venus", 21), ("Mercury", 27), ("Saturn", 30)],
    8: [("Jupiter", 8), ("Venus", 14), ("Mercury", 19), ("Saturn", 25), ("Mars", 30)],
    9: [("Venus", 6), ("Mercury", 12), ("Jupiter", 19), ("Mars", 25), ("Saturn", 30)],
    10: [("Saturn", 6), ("Mercury", 12), ("Venus", 20), ("Jupiter", 25), ("Mars", 30)],
    11: [("Venus", 8), ("Jupiter", 14), ("Mercury", 20), ("Mars", 26), ("Saturn", 30)],
}

TERMS_EGYPTIAN = {
    0: [("Jupiter", 6), ("Venus", 12), ("Mercury", 20), ("Mars", 25), ("Saturn", 30)],
    1: [("Venus", 8), ("Mercury", 14), ("Jupiter", 22), ("Saturn", 27), ("Mars", 30)],
    2: [("Mercury", 6), ("Jupiter", 12), ("Venus", 17), ("Mars", 24), ("Saturn", 30)],
    3: [("Mars", 7), ("Venus", 13), ("Mercury", 19), ("Jupiter", 26), ("Saturn", 30)],
    4: [("Jupiter", 6), ("Venus", 11), ("Saturn", 18), ("Mercury", 24), ("Mars", 30)],
    5: [("Mercury", 7), ("Venus", 17), ("Jupiter", 21), ("Mars", 28), ("Saturn", 30)],
    6: [("Saturn", 6), ("Mercury", 14), ("Jupiter", 21), ("Venus", 28), ("Mars", 30)],
    7: [("Mars", 7), ("Venus", 11), ("Mercury", 19), ("Jupiter", 24), ("Saturn", 30)],
    8: [("Jupiter", 12), ("Venus", 17), ("Mercury", 21), ("Saturn", 26), ("Mars", 30)],
    9: [("Mercury", 7), ("Jupiter", 14), ("Venus", 22), ("Saturn", 26), ("Mars", 30)],
    10: [("Mercury", 7), ("Venus", 13), ("Jupiter", 20), ("Mars", 25), ("Saturn", 30)],
    11: [("Venus", 12), ("Jupiter", 16), ("Mercury", 19), ("Mars", 28), ("Saturn", 30)],
}

FACES_ORDER = ["Mars", "Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter"]
CHALDEAN_ORDER = ["Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon"]
WEEKDAY_RULERS = {
    0: "Moon",     # Monday
    1: "Mars",     # Tuesday
    2: "Mercury",  # Wednesday
    3: "Jupiter",  # Thursday
    4: "Venus",    # Friday
    5: "Saturn",   # Saturday
    6: "Sun",      # Sunday
}

FIXED_STARS_J2000 = [
    {"name": "Algol", "zh": "大陵五", "lon_j2000": 56.17, "nature": "Malefic / 危机与极度焦虑"},
    {"name": "Regulus", "zh": "轩辕十四", "lon_j2000": 149.83, "nature": "Royal Benefic / 尊荣与成功(但忌报复)"},
    {"name": "Spica", "zh": "角宿一", "lon_j2000": 203.84, "nature": "Benefic / 大吉护佑与解厄"},
    {"name": "Antares", "zh": "心宿二", "lon_j2000": 249.76, "nature": "Intense / 执念、激烈转折或终结"},
]

EPHE_FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED


# ---------------------------------------------------------------------------
# Formatting & Geometry Utilities
# ---------------------------------------------------------------------------

def norm_deg(deg: float) -> float:
    return deg % 360.0


def min_sep(lon_a: float, lon_b: float) -> float:
    diff = abs((lon_a - lon_b) % 360.0)
    return 360.0 - diff if diff > 180.0 else diff


def signed_diff_180(a: float, b: float) -> float:
    """Signed angle (a - b) wrapped to [-180, 180)."""
    return ((a - b + 180.0) % 360.0) - 180.0


def deg_to_sign_info(lon: float) -> dict[str, Any]:
    lon = norm_deg(lon)
    sign_idx = int(lon // 30.0) % 12
    deg_in_sign = lon - sign_idx * 30.0
    d = int(deg_in_sign)
    m_float = (deg_in_sign - d) * 60.0
    m = int(m_float)
    s = int(round((m_float - m) * 60.0))
    if s == 60:
        s = 0
        m += 1
    if m == 60:
        m = 0
        d += 1
    sign = SIGNS[sign_idx]
    return {
        "lon": round(lon, 6),
        "sign_idx": sign_idx,
        "sign_en": sign["en"],
        "sign_zh": sign["zh"],
        "sign_symbol": sign["symbol"],
        "deg_in_sign": round(deg_in_sign, 6),
        "dms": f"{d:02d}°{m:02d}'{s:02d}\"",
        "dm": f"{d:02d}°{m:02d}'",
        "formatted": f"{sign['zh']}({sign['symbol']}) {d:02d}°{m:02d}'",
    }


def whole_sign_house(lon: float, asc_sign_idx: int) -> int:
    sign_idx = int(norm_deg(lon) // 30.0) % 12
    return ((sign_idx - asc_sign_idx) % 12) + 1


def house_modality(h: int) -> str:
    if h in (1, 4, 7, 10):
        return "Angular(角宫·强快)"
    if h in (2, 5, 8, 11):
        return "Succedent(续宫·中)"
    return "Cadent(果宫·弱慢)"


def jd_to_utc_str(jd_ut: float) -> str:
    y, m, d, h_float = swe.revjul(jd_ut)
    total_sec = int(round(h_float * 3600.0))
    hh, rem = divmod(total_sec, 3600)
    mm, ss = divmod(rem, 60)
    if hh >= 24:
        hh -= 24
        dt = datetime.datetime(y, m, d, hh, mm, ss, tzinfo=datetime.timezone.utc) + datetime.timedelta(days=1)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    return f"{y:04d}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}:{ss:02d} UTC"


# ---------------------------------------------------------------------------
# City Geocoding & Timezone Resolution
# ---------------------------------------------------------------------------

PROVINCE_ONLY_KEYS = {
    "新疆", "新疆维吾尔自治区", "xinjiang",
    "西藏", "西藏自治区", "tibet", "xizang",
    "内蒙古", "内蒙古自治区", "inner mongolia", "neimenggu",
    "青海", "青海省", "qinghai",
    "甘肃", "甘肃省", "gansu",
    "四川", "四川省", "sichuan",
    "云南", "云南省", "yunnan",
    "黑龙江", "黑龙江省", "heilongjiang",
}


def _normalize_city_key(text: str) -> str:
    t = text.strip().lower()
    for suffix in ("维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "特别行政区", "地区", "市", "省"):
        if t.endswith(suffix) and len(t) > len(suffix):
            t = t[: -len(suffix)]
    return t


def resolve_location(
    city: str | None,
    lat: float | None,
    lon: float | None,
    tz: str | None,
) -> dict[str, Any]:
    seed_path = Path(__file__).resolve().parent.parent / "resources" / "cities_seed.json"
    if lat is not None and lon is not None:
        resolved_tz = tz or tzfpy.get_tz(lon, lat)
        if not resolved_tz:
            raise ValueError(f"无法根据经纬度 ({lat}, {lon}) 反查到有效时区，请通过 --tz 手动指定。")
        return {
            "city": city or f"({lat:.4f}, {lon:.4f})",
            "lat": float(lat),
            "lon": float(lon),
            "tz": resolved_tz,
            "source": "explicit_coords",
            "notes": "已采用显式传入的实际经纬度计算当地星空",
        }

    if not city:
        raise ValueError("必须提供 --city，或同时提供 --lat 和 --lon。")

    q_raw = city.strip()
    if q_raw.lower() in PROVINCE_ONLY_KEYS:
        raise ValueError(
            f"'{city}' 是省级/自治区范围，东西经度跨度极大（自然太阳时差可达 1~2 小时以上），"
            "会显著改变昼夜盘与整宫制上升星座！请指定具体城市/地区（例如：乌鲁木齐、喀什、伊宁、拉萨、日喀则、阿里等）。"
        )
    q_norm = _normalize_city_key(q_raw)

    if seed_path.exists():
        seeds = json.loads(seed_path.read_text(encoding="utf-8"))
        for entry in seeds:
            candidates = [entry["name"]] + entry.get("aliases", [])
            for cand in candidates:
                if q_raw.lower() == cand.lower() or q_norm == _normalize_city_key(cand):
                    return {
                        "city": entry["name"],
                        "lat": float(entry["lat"]),
                        "lon": float(entry["lon"]),
                        "tz": tz or entry["tz"],
                        "source": "offline_seed",
                        "notes": entry.get("notes"),
                    }

    # Online fallback 1: Open-Meteo Geocoding API (no API key required)
    last_err: str = "未匹配到地理坐标"
    for lang in ("zh", "en"):
        try:
            url = (
                "https://geocoding-api.open-meteo.com/v1/search?"
                + urllib.parse.urlencode({"name": q_raw, "count": 1, "language": lang, "format": "json"})
            )
            req = urllib.request.Request(url, headers={"User-Agent": "horary-astrology-skill/1.0"})
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results") or []
            if results:
                top = results[0]
                r_lat = float(top["latitude"])
                r_lon = float(top["longitude"])
                country_code = (top.get("country_code") or "").upper()
                resolved_tz = tz
                notes = None
                if not resolved_tz:
                    if country_code == "CN":
                        resolved_tz = "Asia/Shanghai"
                        if top.get("timezone") and top["timezone"] != "Asia/Shanghai":
                            notes = "已采用当地实际经纬度计算地方恒星时与昼夜盘；钟表默认按北京时间(UTC+8)，若口述新疆时间(UTC+6)请指定 --tz Asia/Urumqi"
                    else:
                        resolved_tz = top.get("timezone") or tzfpy.get_tz(r_lon, r_lat)
                if not resolved_tz:
                    resolved_tz = tzfpy.get_tz(r_lon, r_lat)
                if not resolved_tz:
                    raise ValueError(f"已查到城市 '{q_raw}' 坐标，但无法确定时区，请附加 --tz。")
                return {
                    "city": top.get("name") or q_raw,
                    "lat": r_lat,
                    "lon": r_lon,
                    "tz": resolved_tz,
                    "source": "open_meteo_geocoding+tzfpy",
                    "notes": notes,
                }
        except Exception as exc:
            last_err = str(exc)

    # Online fallback 2: OpenStreetMap Nominatim (strong Chinese city coverage) + tzfpy
    try:
        nom_url = (
            "https://nominatim.openstreetmap.org/search?"
            + urllib.parse.urlencode({"q": q_raw, "format": "json", "limit": 1, "addressdetails": 1})
        )
        req = urllib.request.Request(nom_url, headers={"User-Agent": "horary-astrology-skill/1.0"})
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            nom_results = json.loads(resp.read().decode("utf-8"))
        if nom_results:
            top = nom_results[0]
            r_lat = float(top["lat"])
            r_lon = float(top["lon"])
            addr = top.get("address") or {}
            country_code = (addr.get("country_code") or "").upper()
            resolved_tz = tz
            notes = None
            raw_tz = tzfpy.get_tz(r_lon, r_lat)
            if not resolved_tz:
                if country_code == "CN":
                    resolved_tz = "Asia/Shanghai"
                    if raw_tz and raw_tz != "Asia/Shanghai":
                        notes = "已采用当地实际经纬度计算地方恒星时与昼夜盘；钟表默认按北京时间(UTC+8)，若口述新疆时间(UTC+6)请指定 --tz Asia/Urumqi"
                else:
                    resolved_tz = raw_tz
            if not resolved_tz:
                raise ValueError(f"已查到城市 '{q_raw}' 坐标，但无法确定时区，请附加 --tz。")
            return {
                "city": top.get("name") or q_raw,
                "lat": r_lat,
                "lon": r_lon,
                "tz": resolved_tz,
                "source": "nominatim_geocoding+tzfpy",
                "notes": notes,
            }
    except Exception as exc:
        last_err = str(exc)

    raise RuntimeError(
        f"未在离线城市库找到 '{city}'，且在线地理编码回退失败({last_err})。"
        "请改用标准城市名或显式传入 --lat --lon --tz。"
    )


def parse_local_datetime(dt_str: str, tz_name: str) -> tuple[datetime.datetime, datetime.datetime, float]:
    s = dt_str.strip().replace("T", " ")
    parsed: datetime.datetime | None = None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            parsed = datetime.datetime.strptime(s, fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        parsed = datetime.datetime.fromisoformat(dt_str.strip())
    if parsed.tzinfo is None:
        local_dt = parsed.replace(tzinfo=ZoneInfo(tz_name))
    else:
        local_dt = parsed.astimezone(ZoneInfo(tz_name))
    utc_dt = local_dt.astimezone(datetime.timezone.utc)
    hour_ut = utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0
    jd_ut = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, hour_ut)
    return local_dt, utc_dt, jd_ut


# ---------------------------------------------------------------------------
# Sun Altitude & Planetary Hour
# ---------------------------------------------------------------------------

def sun_altitude_deg(jd_ut: float, lat: float, lon: float) -> float:
    sun_res, _ = swe.calc_ut(jd_ut, swe.SUN, EPHE_FLAGS)
    nut_res, _ = swe.calc_ut(jd_ut, swe.ECL_NUT, 0)
    lam = math.radians(sun_res[0])
    beta = math.radians(sun_res[1])
    eps = math.radians(nut_res[0])

    sin_dec = math.sin(beta) * math.cos(eps) + math.cos(beta) * math.sin(eps) * math.sin(lam)
    dec = math.asin(max(-1.0, min(1.0, sin_dec)))
    y_ra = math.sin(lam) * math.cos(eps) - math.tan(beta) * math.sin(eps)
    x_ra = math.cos(lam)
    ra_deg = norm_deg(math.degrees(math.atan2(y_ra, x_ra)))

    gmst_deg = swe.sidtime(jd_ut) * 15.0
    lst_deg = norm_deg(gmst_deg + lon)
    ha = math.radians(lst_deg - ra_deg)
    lat_r = math.radians(lat)
    sin_alt = math.sin(lat_r) * math.sin(dec) + math.cos(lat_r) * math.cos(dec) * math.cos(ha)
    return math.degrees(math.asin(max(-1.0, min(1.0, sin_alt))))


def _bisect_sunrise_sunset(t1: float, t2: float, lat: float, lon: float, target_alt: float = -0.8333) -> float:
    f1 = sun_altitude_deg(t1, lat, lon) - target_alt
    lo, hi = t1, t2
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        fm = sun_altitude_deg(mid, lat, lon) - target_alt
        if (f1 <= 0 and fm <= 0) or (f1 > 0 and fm > 0):
            lo = mid
            f1 = fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def compute_planetary_hour(jd_ut: float, lat: float, lon: float, tz_name: str, local_dt: datetime.datetime) -> dict[str, Any]:
    target_alt = -0.8333
    step = 10.0 / 1440.0  # 10 minutes
    t_start = jd_ut - 1.5
    t_end = jd_ut + 1.5
    events: list[tuple[str, float]] = []

    t_prev = t_start
    f_prev = sun_altitude_deg(t_prev, lat, lon) - target_alt
    t = t_start + step
    while t <= t_end + 1e-9:
        f_curr = sun_altitude_deg(t, lat, lon) - target_alt
        if f_prev <= 0 < f_curr:
            events.append(("sunrise", _bisect_sunrise_sunset(t_prev, t, lat, lon, target_alt)))
        elif f_prev > 0 >= f_curr:
            events.append(("sunset", _bisect_sunrise_sunset(t_prev, t, lat, lon, target_alt)))
        t_prev = t
        f_prev = f_curr
        t += step

    sunrises = [t_ev for kind, t_ev in events if kind == "sunrise"]
    sunsets = [t_ev for kind, t_ev in events if kind == "sunset"]

    prev_rises = [r for r in sunrises if r <= jd_ut]
    next_rises = [r for r in sunrises if r > jd_ut]

    if prev_rises and next_rises:
        t_rise_prev = prev_rises[-1]
        t_rise_next = next_rises[0]
        between_sets = [s for s in sunsets if t_rise_prev < s < t_rise_next]
        if between_sets:
            t_set = between_sets[0]
            y, m, d, hf = swe.revjul(t_rise_prev)
            sec_tot = int(round(hf * 3600.0))
            hh, rem = divmod(sec_tot, 3600)
            mm, ss = divmod(rem, 60)
            if hh >= 24:
                hh -= 24
                rise_utc = datetime.datetime(y, m, d, hh, mm, ss, tzinfo=datetime.timezone.utc) + datetime.timedelta(days=1)
            else:
                rise_utc = datetime.datetime(y, m, d, hh, mm, ss, tzinfo=datetime.timezone.utc)
            rise_local = rise_utc.astimezone(ZoneInfo(tz_name))
            day_ruler = WEEKDAY_RULERS[rise_local.weekday()]
            if jd_ut < t_set:
                idx = min(11, max(0, int(((jd_ut - t_rise_prev) / (t_set - t_rise_prev)) * 12)))
                period = "Day"
            else:
                idx = 12 + min(11, max(0, int(((jd_ut - t_set) / (t_rise_next - t_set)) * 12)))
                period = "Night"
            hour_ruler = CHALDEAN_ORDER[(CHALDEAN_ORDER.index(day_ruler) + idx) % 7]
            return {
                "day_ruler": day_ruler,
                "day_ruler_zh": PLANET_ZH[day_ruler],
                "hour_ruler": hour_ruler,
                "hour_ruler_zh": PLANET_ZH[hour_ruler],
                "hour_number_in_astro_day": idx + 1,
                "period": period,
                "polar_fallback": False,
            }

    # Polar day/night fallback: equal 1-hour blocks from local 06:00
    anchor = local_dt.replace(hour=6, minute=0, second=0, microsecond=0)
    if local_dt < anchor:
        anchor -= datetime.timedelta(days=1)
    day_ruler = WEEKDAY_RULERS[anchor.weekday()]
    idx = min(23, max(0, int((local_dt - anchor).total_seconds() // 3600)))
    hour_ruler = CHALDEAN_ORDER[(CHALDEAN_ORDER.index(day_ruler) + idx) % 7]
    return {
        "day_ruler": day_ruler,
        "day_ruler_zh": PLANET_ZH[day_ruler],
        "hour_ruler": hour_ruler,
        "hour_ruler_zh": PLANET_ZH[hour_ruler],
        "hour_number_in_astro_day": idx + 1,
        "period": "Day" if idx < 12 else "Night",
        "polar_fallback": True,
    }


# ---------------------------------------------------------------------------
# Dignities, Receptions & Conditions
# ---------------------------------------------------------------------------

def get_sign_rulers(
    sign_idx: int,
    deg_in_sign: float,
    sect: str,
    terms_system: str,
    triplicity_system: str,
) -> dict[str, Any]:
    base = ESSENTIAL_BASE[sign_idx]
    elem = SIGNS[sign_idx]["element"]
    trip_table = TRIPLICITY_DOROTHEAN if triplicity_system == "dorothean" else TRIPLICITY_LILLY
    trip_info = trip_table[elem]
    active_trip = trip_info["day"] if sect == "Day" else trip_info["night"]

    terms_table = TERMS_PTOLEMAIC if terms_system == "ptolemaic" else TERMS_EGYPTIAN
    term_ruler = terms_table[sign_idx][-1][0]
    for planet_name, upper_deg in terms_table[sign_idx]:
        if deg_in_sign < upper_deg:
            term_ruler = planet_name
            break

    decan_idx = min(2, max(0, int(deg_in_sign // 10.0)))
    face_ruler = FACES_ORDER[(sign_idx * 3 + decan_idx) % 7]

    return {
        "domicile": base["domicile"],
        "exaltation": base["exaltation"],
        "triplicity": active_trip,
        "triplicity_participating": trip_info["part"],
        "term": term_ruler,
        "face": face_ruler,
        "detriment": base["detriment"],
        "fall": base["fall"],
    }


def evaluate_planet_dignity(
    planet_name: str,
    sign_idx: int,
    deg_in_sign: float,
    sect: str,
    terms_system: str,
    triplicity_system: str,
) -> dict[str, Any]:
    rulers = get_sign_rulers(sign_idx, deg_in_sign, sect, terms_system, triplicity_system)
    score = 0
    dignities: list[str] = []
    debilities: list[str] = []

    if rulers["domicile"] == planet_name:
        score += 5
        dignities.append("Domicile(庙/+5)")
    if rulers["exaltation"] == planet_name:
        score += 4
        dignities.append("Exaltation(旺/+4)")
    if rulers["triplicity"] == planet_name:
        score += 3
        dignities.append("Triplicity(三分/+3)")
    if rulers["term"] == planet_name:
        score += 2
        dignities.append("Term(界/+2)")
    if rulers["face"] == planet_name:
        score += 1
        dignities.append("Face(面/+1)")

    peregrine = len(dignities) == 0
    if peregrine:
        score -= 5
        debilities.append("Peregrine(游走/-5)")

    if rulers["detriment"] == planet_name:
        score -= 5
        debilities.append("Detriment(陷/-5)")
    if rulers["fall"] == planet_name:
        score -= 4
        debilities.append("Fall(落/-4)")

    return {
        "score": score,
        "dignities": dignities,
        "debilities": debilities,
        "peregrine": peregrine,
        "place_rulers": rulers,
    }


def compute_solar_condition(planet_name: str, p_lon: float, p_sign: int, sun_lon: float, sun_sign: int) -> dict[str, Any]:
    if planet_name == "Sun":
        return {"status": "Sun", "zh": "太阳本身", "distance_deg": 0.0}
    dist = min_sep(p_lon, sun_lon)
    if dist <= 17.0 / 60.0:
        return {"status": "Cazimi", "zh": "日核(Cazimi·大吉)", "distance_deg": round(dist, 3)}
    if dist <= 8.5:
        same = "同星座重度" if p_sign == sun_sign else "跨星座"
        return {"status": "Combust", "zh": f"焦伤({same}Combust)", "distance_deg": round(dist, 3)}
    if dist <= 17.0:
        return {"status": "Under Sunbeams", "zh": "日下(Under Sunbeams)", "distance_deg": round(dist, 3)}
    return {"status": "Free", "zh": "远离日光(Free)", "distance_deg": round(dist, 3)}


def compute_motion_status(planet_name: str, jd_ut: float, planet_id: int, speed_now: float) -> dict[str, Any]:
    if planet_name in ("Sun", "Moon"):
        return {"status": "Direct", "zh": "顺行", "retrograde": False, "stationary": False}
    prev_res, _ = swe.calc_ut(jd_ut - 1.0, planet_id, EPHE_FLAGS)
    next_res, _ = swe.calc_ut(jd_ut + 1.0, planet_id, EPHE_FLAGS)
    s_prev = prev_res[3]
    s_next = next_res[3]
    tiny_thresh = 0.05 if planet_name in ("Mercury", "Venus", "Mars") else 0.01
    if abs(speed_now) < tiny_thresh or (s_prev * s_next <= 0 and (s_prev != 0 or s_next != 0)):
        if s_next >= s_prev:
            return {"status": "Stationary Direct", "zh": "留转顺(Stationary Direct)", "retrograde": speed_now < 0, "stationary": True}
        return {"status": "Stationary Retrograde", "zh": "留转逆(Stationary Retrograde)", "retrograde": speed_now < 0, "stationary": True}
    if speed_now < 0:
        return {"status": "Retrograde", "zh": "逆行(R)", "retrograde": True, "stationary": False}
    return {"status": "Direct", "zh": "顺行", "retrograde": False, "stationary": False}


def compute_receptions(planets_data: dict[str, dict[str, Any]]) -> dict[str, Any]:
    names = [p[0] for p in CLASSICAL_PLANETS]
    relations: list[dict[str, Any]] = []
    mutual_receptions: list[dict[str, Any]] = []
    by_pair: dict[tuple[str, str], list[str]] = {}

    for guest in names:
        rulers = planets_data[guest]["dignity"]["place_rulers"]
        for receiver in names:
            if receiver == guest:
                continue
            pos_types: list[str] = []
            neg_types: list[str] = []
            if rulers["domicile"] == receiver:
                pos_types.append("Domicile(庙)")
            if rulers["exaltation"] == receiver:
                pos_types.append("Exaltation(旺)")
            if rulers["triplicity"] == receiver:
                pos_types.append("Triplicity(三分)")
            if rulers["term"] == receiver:
                pos_types.append("Term(界)")
            if rulers["face"] == receiver:
                pos_types.append("Face(面)")
            if rulers["detriment"] == receiver:
                neg_types.append("Detriment(陷)")
            if rulers["fall"] == receiver:
                neg_types.append("Fall(落)")

            if pos_types or neg_types:
                is_major = any(x.startswith(("Domicile", "Exaltation")) for x in pos_types)
                relations.append({
                    "guest": guest,
                    "guest_zh": PLANET_ZH[guest],
                    "receiver": receiver,
                    "receiver_zh": PLANET_ZH[receiver],
                    "positive_by": pos_types,
                    "negative_by": neg_types,
                    "is_major_positive": is_major,
                    "summary": f"{PLANET_ZH[guest]}落入{PLANET_ZH[receiver]}的" + "、".join(pos_types + [f"负:{n}" for n in neg_types]),
                })
                if pos_types:
                    by_pair[(guest, receiver)] = pos_types

    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            ab = by_pair.get((a, b))
            ba = by_pair.get((b, a))
            if ab and ba:
                ab_major = any(x.startswith(("Domicile", "Exaltation")) for x in ab)
                ba_major = any(x.startswith(("Domicile", "Exaltation")) for x in ba)
                if ab_major or ba_major:
                    mutual_receptions.append({
                        "planet_a": a,
                        "planet_b": b,
                        "a_in_b": ab,
                        "b_in_a": ba,
                        "type": "Major Mutual Reception(大互容)" if (ab_major and ba_major) else "Mixed Mutual Reception(混合互容)",
                    })

    return {"relations": relations, "mutual_receptions": mutual_receptions}


# ---------------------------------------------------------------------------
# Aspect & In-Sign Perfection / Void / Translation / Collection Simulator
# ---------------------------------------------------------------------------

def _calc_lons(jd: float) -> dict[str, float]:
    res = {}
    for name, _, _, pid in CLASSICAL_PLANETS:
        r, _ = swe.calc_ut(jd, pid, EPHE_FLAGS)
        res[name] = norm_deg(r[0])
    return res


def _bisect_sign_exit(t1: float, t2: float, pid: int, init_sign: int) -> float:
    lo, hi = t1, t2
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        r, _ = swe.calc_ut(mid, pid, EPHE_FLAGS)
        s = int(norm_deg(r[0]) // 30.0) % 12
        if s == init_sign:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _signed_aspect_err(lon_a: float, lon_b: float, signed_ang: float) -> float:
    return signed_diff_180(lon_a - lon_b, signed_ang)


def _bisect_exact_aspect(t1: float, t2: float, pid_a: int, pid_b: int, signed_ang: float) -> float:
    ra1, _ = swe.calc_ut(t1, pid_a, EPHE_FLAGS)
    rb1, _ = swe.calc_ut(t1, pid_b, EPHE_FLAGS)
    f1 = _signed_aspect_err(ra1[0], rb1[0], signed_ang)
    lo, hi = t1, t2
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        ram, _ = swe.calc_ut(mid, pid_a, EPHE_FLAGS)
        rbm, _ = swe.calc_ut(mid, pid_b, EPHE_FLAGS)
        fm = _signed_aspect_err(ram[0], rbm[0], signed_ang)
        if (f1 <= 0 and fm <= 0) or (f1 > 0 and fm > 0):
            lo = mid
            f1 = fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def analyze_aspects_and_dynamics(
    jd_ut: float,
    planets_data: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    names = [p[0] for p in CLASSICAL_PLANETS]
    pid_map = {p[0]: p[3] for p in CLASSICAL_PLANETS}

    # 1. Instantaneous aspects within moiety
    dt_small = 0.01
    lons_future = _calc_lons(jd_ut + dt_small)
    instant_aspects: list[dict[str, Any]] = []

    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            lon_a = planets_data[a]["lon"]
            lon_b = planets_data[b]["lon"]
            sep = min_sep(lon_a, lon_b)
            sep_f = min_sep(lons_future[a], lons_future[b])
            max_orb = MOIETY[a] + MOIETY[b]
            sign_diff = min((planets_data[a]["sign_idx"] - planets_data[b]["sign_idx"]) % 12,
                            (planets_data[b]["sign_idx"] - planets_data[a]["sign_idx"]) % 12)

            for asp_en, asp_zh, asp_sym, asp_deg in PTOLEMAIC_ASPECTS:
                orb = abs(sep - asp_deg)
                if orb <= max_orb:
                    orb_f = abs(sep_f - asp_deg)
                    if orb < 0.05:
                        motion = "Partile(精确)"
                    elif orb_f < orb:
                        motion = "Applying(入相位)"
                    else:
                        motion = "Separating(出相位)"
                    in_sign = (sign_diff * 30 == int(asp_deg))
                    instant_aspects.append({
                        "planet_a": a,
                        "planet_b": b,
                        "aspect_en": asp_en,
                        "aspect_zh": asp_zh,
                        "aspect_symbol": asp_sym,
                        "aspect_deg": asp_deg,
                        "orb_deg": round(orb, 3),
                        "motion": motion,
                        "in_sign_aspect": in_sign,
                    })

    # 2. Forward ephemeris simulation up to 60 days for sign exits & in-sign perfections
    horizon_days = 60.0
    step = 1.0 / 24.0  # 1 hour
    init_signs = {name: planets_data[name]["sign_idx"] for name in names}
    t_exit: dict[str, float] = {name: jd_ut + horizon_days for name in names}
    exited = {name: False for name in names}

    # Check exact sign exits first
    prev_t = jd_ut
    prev_lons = {name: planets_data[name]["lon"] for name in names}
    n_steps = int(horizon_days / step)

    future_perfections: list[dict[str, Any]] = []
    seen_perf_keys: set[tuple[str, str, int, int]] = set()

    for s_idx in range(1, n_steps + 1):
        curr_t = jd_ut + s_idx * step
        curr_lons = _calc_lons(curr_t)

        for name in names:
            if not exited[name]:
                curr_sign = int(curr_lons[name] // 30.0) % 12
                if curr_sign != init_signs[name]:
                    t_exit[name] = _bisect_sign_exit(prev_t, curr_t, pid_map[name], init_signs[name])
                    exited[name] = True

        # Check pair crossings when both are still in their initial signs at prev_t
        for i, a in enumerate(names):
            if prev_t >= t_exit[a]:
                continue
            for b in names[i + 1 :]:
                if prev_t >= t_exit[b]:
                    continue
                for asp_en, asp_zh, asp_sym, asp_deg in PTOLEMAIC_ASPECTS:
                    signed_candidates = [asp_deg] if asp_deg in (0.0, 180.0) else [asp_deg, -asp_deg]
                    for s_ang in signed_candidates:
                        e1 = _signed_aspect_err(prev_lons[a], prev_lons[b], s_ang)
                        e2 = _signed_aspect_err(curr_lons[a], curr_lons[b], s_ang)
                        if abs(e2 - e1) > 45.0:
                            continue  # skip branch cut at +/-180
                        if (e1 < 0 <= e2) or (e1 > 0 >= e2) or (e1 == 0 and s_idx == 1):
                            t_ex = _bisect_exact_aspect(prev_t, curr_t, pid_map[a], pid_map[b], s_ang)
                            if t_ex < t_exit[a] and t_ex < t_exit[b]:
                                # Confirm true sign match
                                la_ex, _ = swe.calc_ut(t_ex, pid_map[a], EPHE_FLAGS)
                                lb_ex, _ = swe.calc_ut(t_ex, pid_map[b], EPHE_FLAGS)
                                sa_ex = int(norm_deg(la_ex[0]) // 30.0) % 12
                                sb_ex = int(norm_deg(lb_ex[0]) // 30.0) % 12
                                if sa_ex == init_signs[a] and sb_ex == init_signs[b]:
                                    bucket = int(round((t_ex - jd_ut) * 24))
                                    key = (a, b, int(asp_deg), bucket)
                                    if key not in seen_perf_keys:
                                        seen_perf_keys.add(key)
                                        init_sep = min_sep(planets_data[a]["lon"], planets_data[b]["lon"])
                                        future_perfections.append({
                                            "planet_a": a,
                                            "planet_b": b,
                                            "aspect_en": asp_en,
                                            "aspect_zh": asp_zh,
                                            "aspect_symbol": asp_sym,
                                            "aspect_deg": asp_deg,
                                            "exact_jd": t_ex,
                                            "exact_utc": jd_to_utc_str(t_ex),
                                            "days_until_exact": round(t_ex - jd_ut, 3),
                                            "initial_orb_deg": round(abs(init_sep - asp_deg), 3),
                                            "exact_lon_a": deg_to_sign_info(la_ex[0])["formatted"],
                                            "exact_lon_b": deg_to_sign_info(lb_ex[0])["formatted"],
                                        })
        prev_t = curr_t
        prev_lons = curr_lons

    future_perfections.sort(key=lambda x: x["exact_jd"])

    # 3. Moon past aspects within current sign (lookback up to 5 days)
    moon_init_sign = init_signs["Moon"]
    t_enter_moon = jd_ut - 5.0
    t_walk = jd_ut
    while t_walk > jd_ut - 5.0:
        t_next_back = t_walk - step
        r_m, _ = swe.calc_ut(t_next_back, swe.MOON, EPHE_FLAGS)
        if int(norm_deg(r_m[0]) // 30.0) % 12 != moon_init_sign:
            t_enter_moon = _bisect_sign_exit(t_walk, t_next_back, swe.MOON, moon_init_sign)
            break
        t_walk = t_next_back

    moon_past_aspects: list[dict[str, Any]] = []
    t_scan = jd_ut
    prev_b_lons = {name: planets_data[name]["lon"] for name in names}
    while t_scan > t_enter_moon + 1e-5:
        t_back = max(t_enter_moon, t_scan - step)
        back_lons = _calc_lons(t_back)
        for other in names:
            if other == "Moon":
                continue
            for asp_en, asp_zh, asp_sym, asp_deg in PTOLEMAIC_ASPECTS:
                signed_candidates = [asp_deg] if asp_deg in (0.0, 180.0) else [asp_deg, -asp_deg]
                for s_ang in signed_candidates:
                    e1 = _signed_aspect_err(prev_b_lons["Moon"], prev_b_lons[other], s_ang)
                    e2 = _signed_aspect_err(back_lons["Moon"], back_lons[other], s_ang)
                    if abs(e2 - e1) > 45.0:
                        continue
                    if (e1 < 0 <= e2) or (e1 > 0 >= e2):
                        t_ex = _bisect_exact_aspect(t_back, t_scan, swe.MOON, pid_map[other], s_ang)
                        if t_ex >= t_enter_moon:
                            moon_past_aspects.append({
                                "other_planet": other,
                                "other_zh": PLANET_ZH[other],
                                "aspect_en": asp_en,
                                "aspect_zh": asp_zh,
                                "aspect_symbol": asp_sym,
                                "aspect_deg": asp_deg,
                                "exact_jd": t_ex,
                                "exact_utc": jd_to_utc_str(t_ex),
                                "hours_ago": round((jd_ut - t_ex) * 24.0, 2),
                            })
        t_scan = t_back
        prev_b_lons = back_lons

    moon_past_aspects.sort(key=lambda x: x["exact_jd"], reverse=True)

    # Moon Void of Course & Via Combusta
    moon_future = [ev for ev in future_perfections if "Moon" in (ev["planet_a"], ev["planet_b"])]
    moon_voc = len(moon_future) == 0
    moon_sign_en = planets_data["Moon"]["sign_en"]
    lilly_voc_mitigated = moon_voc and (moon_sign_en in ("Taurus", "Cancer", "Sagittarius", "Pisces"))

    # 4. Translation of Light, Collection of Light, Prohibitions, Refranations
    def _other(ev: dict[str, Any], p: str) -> str:
        return ev["planet_b"] if ev["planet_a"] == p else ev["planet_a"]

    def _has_direct(a: str, b: str, before_jd: float | None = None) -> bool:
        for ev in future_perfections:
            if {ev["planet_a"], ev["planet_b"]} == {a, b}:
                if before_jd is None or ev["exact_jd"] <= before_jd:
                    return True
        return False

    translations: list[dict[str, Any]] = []
    # Case 1: Moon separated from A in-sign and next applies to B
    if moon_past_aspects and moon_future:
        last_past = moon_past_aspects[0]
        first_fut = moon_future[0]
        a = last_past["other_planet"]
        b = _other(first_fut, "Moon")
        if a != b and CLASSICAL_SPEED_RANK["Moon"] > max(CLASSICAL_SPEED_RANK[a], CLASSICAL_SPEED_RANK[b]):
            if not _has_direct(a, b, first_fut["exact_jd"]):
                translations.append({
                    "translator": "Moon",
                    "from_planet": a,
                    "to_planet": b,
                    "via_past": f"Moon {last_past['aspect_symbol']} {a} ({last_past['hours_ago']}h ago)",
                    "via_future": f"Moon {first_fut['aspect_symbol']} {b} (in {first_fut['days_until_exact']}d)",
                    "exact_jd": first_fut["exact_jd"],
                })

    # Case 2: Any fast planet F perfects A then B in future_perfections before A and B perfect directly
    for idx_e, ev1 in enumerate(future_perfections):
        for f_cand in (ev1["planet_a"], ev1["planet_b"]):
            a = _other(ev1, f_cand)
            if CLASSICAL_SPEED_RANK[f_cand] <= CLASSICAL_SPEED_RANK[a]:
                continue
            for ev2 in future_perfections[idx_e + 1 :]:
                if f_cand in (ev2["planet_a"], ev2["planet_b"]):
                    b = _other(ev2, f_cand)
                    if b != a and CLASSICAL_SPEED_RANK[f_cand] > CLASSICAL_SPEED_RANK[b]:
                        if not _has_direct(a, b, ev2["exact_jd"]):
                            translations.append({
                                "translator": f_cand,
                                "from_planet": a,
                                "to_planet": b,
                                "via_past": f"{f_cand} {ev1['aspect_symbol']} {a} (in {ev1['days_until_exact']}d)",
                                "via_future": f"{f_cand} {ev2['aspect_symbol']} {b} (in {ev2['days_until_exact']}d)",
                                "exact_jd": ev2["exact_jd"],
                            })
                    break  # only check the next perfection of f_cand

    # Collection of Light: A -> H and B -> H where H is slower than both A and B
    collections: list[dict[str, Any]] = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            for h in names:
                if h in (a, b):
                    continue
                if CLASSICAL_SPEED_RANK[h] >= min(CLASSICAL_SPEED_RANK[a], CLASSICAL_SPEED_RANK[b]):
                    continue
                ev_ah = next((e for e in future_perfections if {e["planet_a"], e["planet_b"]} == {a, h}), None)
                ev_bh = next((e for e in future_perfections if {e["planet_a"], e["planet_b"]} == {b, h}), None)
                if ev_ah and ev_bh:
                    t_last = max(ev_ah["exact_jd"], ev_bh["exact_jd"])
                    if not _has_direct(a, b, t_last):
                        collections.append({
                            "collector": h,
                            "planet_a": a,
                            "planet_b": b,
                            "aspect_a_h": f"{a} {ev_ah['aspect_symbol']} {h} ({ev_ah['days_until_exact']}d)",
                            "aspect_b_h": f"{b} {ev_bh['aspect_symbol']} {h} ({ev_bh['days_until_exact']}d)",
                        })

    # Prohibitions: before (A, B) perfects, an earlier perfection involves A or B with C
    prohibitions: list[dict[str, Any]] = []
    for ev in future_perfections:
        a, b = ev["planet_a"], ev["planet_b"]
        earlier = [
            e for e in future_perfections
            if e["exact_jd"] < ev["exact_jd"]
            and ({e["planet_a"], e["planet_b"]} & {a, b})
            and {e["planet_a"], e["planet_b"]} != {a, b}
        ]
        if earlier:
            e0 = earlier[0]
            blocker = _other(e0, a) if a in (e0["planet_a"], e0["planet_b"]) else _other(e0, b)
            target_blocked = a if a in (e0["planet_a"], e0["planet_b"]) else b
            prohibitions.append({
                "intended_pair": f"{a} {ev['aspect_symbol']} {b} (in {ev['days_until_exact']}d)",
                "intervening_event": f"{target_blocked} {e0['aspect_symbol']} {blocker} (earlier, in {e0['days_until_exact']}d)",
                "intervening_planet": blocker,
            })

    # Refranations & Evasions: currently Applying within orb, but not in future_perfections
    refranations_and_evasions: list[dict[str, Any]] = []
    for inst in instant_aspects:
        if inst["motion"] == "Applying(入相位)":
            a, b, deg = inst["planet_a"], inst["planet_b"], inst["aspect_deg"]
            matched = any(
                {e["planet_a"], e["planet_b"]} == {a, b} and e["aspect_deg"] == deg
                for e in future_perfections
            )
            if not matched:
                # Check if either star changed direction before either exited sign
                t_lim = min(t_exit[a], t_exit[b])
                reversed_dir = False
                sa0 = planets_data[a]["speed"]
                sb0 = planets_data[b]["speed"]
                t_chk = jd_ut + 0.5
                while t_chk < t_lim:
                    ra, _ = swe.calc_ut(t_chk, pid_map[a], EPHE_FLAGS)
                    rb, _ = swe.calc_ut(t_chk, pid_map[b], EPHE_FLAGS)
                    if (sa0 != 0 and ra[3] * sa0 < 0) or (sb0 != 0 and rb[3] * sb0 < 0):
                        reversed_dir = True
                        break
                    t_chk += 0.5
                kind = "Refranation(逆行退避)" if reversed_dir else "Evasion(换座逃逸)"
                refranations_and_evasions.append({
                    "planet_a": a,
                    "planet_b": b,
                    "aspect": f"{inst['aspect_zh']}({inst['aspect_symbol']})",
                    "initial_orb_deg": inst["orb_deg"],
                    "outcome": kind,
                })

    # Clean internal jd fields from serialized JSON if desired, keep days_until_exact
    for ev in future_perfections:
        ev.pop("exact_jd", None)
    for ev in moon_past_aspects:
        ev.pop("exact_jd", None)
    for tr in translations:
        tr.pop("exact_jd", None)

    return {
        "instant_aspects": instant_aspects,
        "future_perfections_in_sign": future_perfections,
        "moon_past_aspects_in_sign": moon_past_aspects,
        "moon_last_aspect": moon_past_aspects[0] if moon_past_aspects else None,
        "moon_next_aspect": moon_future[0] if moon_future else None,
        "moon_void_of_course": moon_voc,
        "lilly_voc_mitigated": lilly_voc_mitigated,
        "translations_of_light": translations,
        "collections_of_light": collections,
        "prohibitions": prohibitions,
        "refranations_and_evasions": refranations_and_evasions,
        "sign_exit_days": {k: round(v - jd_ut, 3) for k, v in t_exit.items()},
    }


# ---------------------------------------------------------------------------
# Main Chart Computation
# ---------------------------------------------------------------------------

def build_horary_chart(
    dt_str: str,
    city: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    tz: str | None = None,
    question: str = "",
    terms_system: str = "ptolemaic",
    triplicity_system: str = "dorothean",
) -> dict[str, Any]:
    loc = resolve_location(city, lat, lon, tz)
    local_dt, utc_dt, jd_ut = parse_local_datetime(dt_str, loc["tz"])

    # Houses (Whole Sign) & Angles
    _, ascmc = swe.houses_ex(jd_ut, loc["lat"], loc["lon"], b"W")
    asc_lon = norm_deg(ascmc[0])
    mc_lon = norm_deg(ascmc[1])
    dsc_lon = norm_deg(asc_lon + 180.0)
    ic_lon = norm_deg(mc_lon + 180.0)

    asc_info = deg_to_sign_info(asc_lon)
    mc_info = deg_to_sign_info(mc_lon)
    dsc_info = deg_to_sign_info(dsc_lon)
    ic_info = deg_to_sign_info(ic_lon)
    asc_sign_idx = asc_info["sign_idx"]

    mc_house = whole_sign_house(mc_lon, asc_sign_idx)
    ic_house = whole_sign_house(ic_lon, asc_sign_idx)

    # Calculate Sun first to determine Sect
    sun_res, _ = swe.calc_ut(jd_ut, swe.SUN, EPHE_FLAGS)
    sun_lon = norm_deg(sun_res[0])
    sun_alt = sun_altitude_deg(jd_ut, loc["lat"], loc["lon"])
    sect = "Day" if ((sun_lon - asc_lon) % 360.0) > 180.0 else "Night"
    sect_zh = "昼盘(Day)" if sect == "Day" else "夜盘(Night)"

    planetary_hour = compute_planetary_hour(jd_ut, loc["lat"], loc["lon"], loc["tz"], local_dt)

    # Fixed stars precessed from J2000 (50.29"/year)
    years_since_2000 = (jd_ut - 2451545.0) / 365.25
    precession_deg = years_since_2000 * (50.29 / 3600.0)
    stars_current = [
        {**st, "lon": norm_deg(st["lon_j2000"] + precession_deg)}
        for st in FIXED_STARS_J2000
    ]

    # Classical planets
    planets_data: dict[str, dict[str, Any]] = {}
    sun_sign_idx = int(sun_lon // 30.0) % 12
    for name, zh_name, sym, pid in CLASSICAL_PLANETS:
        res, _ = swe.calc_ut(jd_ut, pid, EPHE_FLAGS)
        p_lon = norm_deg(res[0])
        p_speed = res[3]
        s_info = deg_to_sign_info(p_lon)
        h_num = whole_sign_house(p_lon, asc_sign_idx)
        dignity = evaluate_planet_dignity(
            name, s_info["sign_idx"], s_info["deg_in_sign"], sect, terms_system, triplicity_system
        )
        solar_cond = compute_solar_condition(name, p_lon, s_info["sign_idx"], sun_lon, sun_sign_idx)
        motion = compute_motion_status(name, jd_ut, pid, p_speed)
        star_hits = [
            {"star": st["name"], "star_zh": st["zh"], "orb_deg": round(min_sep(p_lon, st["lon"]), 3), "nature": st["nature"]}
            for st in stars_current
            if min_sep(p_lon, st["lon"]) <= 1.2
        ]
        planets_data[name] = {
            "name": name,
            "zh": zh_name,
            "symbol": sym,
            **s_info,
            "house": h_num,
            "house_modality": house_modality(h_num),
            "speed": round(p_speed, 5),
            "motion": motion,
            "solar_condition": solar_cond,
            "dignity": dignity,
            "critical_degree": s_info["deg_in_sign"] < 1.0 or s_info["deg_in_sign"] >= 29.0,
            "fixed_stars": star_hits,
        }

    # Nodes & Part of Fortune
    nn_res, _ = swe.calc_ut(jd_ut, swe.MEAN_NODE, EPHE_FLAGS)
    nn_lon = norm_deg(nn_res[0])
    sn_lon = norm_deg(nn_lon + 180.0)
    moon_lon = planets_data["Moon"]["lon"]
    pof_lon = norm_deg(asc_lon + moon_lon - sun_lon) if sect == "Day" else norm_deg(asc_lon + sun_lon - moon_lon)
    pof_info = deg_to_sign_info(pof_lon)

    points_data = {
        "NorthNode": {
            "name": "NorthNode", "zh": "北交点", "symbol": "☊",
            **deg_to_sign_info(nn_lon),
            "house": whole_sign_house(nn_lon, asc_sign_idx),
            "speed": round(nn_res[3], 5),
        },
        "SouthNode": {
            "name": "SouthNode", "zh": "南交点", "symbol": "☋",
            **deg_to_sign_info(sn_lon),
            "house": whole_sign_house(sn_lon, asc_sign_idx),
        },
        "PartOfFortune": {
            "name": "PartOfFortune", "zh": "福点", "symbol": "⊗",
            **pof_info,
            "house": whole_sign_house(pof_lon, asc_sign_idx),
            "dispositor": SIGNS[pof_info["sign_idx"]]["ruler"],
            "dispositor_zh": PLANET_ZH[SIGNS[pof_info["sign_idx"]]["ruler"]],
        },
    }

    # Outer planets (conjunction check <= 1.5 deg only, never house rulers)
    outer_data: dict[str, dict[str, Any]] = {}
    outer_tight_hits: list[dict[str, Any]] = []
    angle_targets = [("ASC", asc_lon), ("MC", mc_lon), ("DSC", dsc_lon), ("IC", ic_lon)]
    for name, zh_name, sym, pid in OUTER_PLANETS:
        res, _ = swe.calc_ut(jd_ut, pid, EPHE_FLAGS)
        o_lon = norm_deg(res[0])
        s_info = deg_to_sign_info(o_lon)
        h_num = whole_sign_house(o_lon, asc_sign_idx)
        outer_data[name] = {
            "name": name, "zh": zh_name, "symbol": sym,
            **s_info, "house": h_num, "retrograde": res[3] < 0,
        }
        for ang_name, ang_lon in angle_targets:
            orb = min_sep(o_lon, ang_lon)
            if orb <= 1.5:
                outer_tight_hits.append({"outer": zh_name, "target": ang_name, "orb_deg": round(orb, 3)})
        for p_name, p_obj in planets_data.items():
            orb = min_sep(o_lon, p_obj["lon"])
            if orb <= 1.5:
                outer_tight_hits.append({"outer": zh_name, "target": p_obj["zh"], "orb_deg": round(orb, 3)})

    # Build Whole Sign 12 Houses table
    houses_list: list[dict[str, Any]] = []
    for h in range(1, 13):
        s_idx = (asc_sign_idx + h - 1) % 12
        sign = SIGNS[s_idx]
        occupants = [
            f"{planets_data[p]['zh']}({planets_data[p]['dm']}{'R' if planets_data[p]['motion']['retrograde'] else ''})"
            for p in [cp[0] for cp in CLASSICAL_PLANETS]
            if planets_data[p]["house"] == h
        ]
        for pt_key in ("NorthNode", "SouthNode", "PartOfFortune"):
            if points_data[pt_key]["house"] == h:
                occupants.append(f"{points_data[pt_key]['zh']}({points_data[pt_key]['dm']})")
        houses_list.append({
            "house": h,
            "modality": house_modality(h),
            "sign_idx": s_idx,
            "sign_en": sign["en"],
            "sign_zh": sign["zh"],
            "sign_symbol": sign["symbol"],
            "cusp_lon": s_idx * 30.0,
            "ruler": sign["ruler"],
            "ruler_zh": PLANET_ZH[sign["ruler"]],
            "ruler_symbol": PLANET_SYM[sign["ruler"]],
            "occupants": occupants,
        })

    receptions = compute_receptions(planets_data)
    dynamics = analyze_aspects_and_dynamics(jd_ut, planets_data)

    # Via Combusta check (Libra 15° to Scorpio 15°, i.e., 195°..225°) unless conjunct Spica <= 1.2°
    spica_hit_moon = any(h["star"] == "Spica" for h in planets_data["Moon"]["fixed_stars"])
    moon_via_combusta = (195.0 <= moon_lon < 225.0) and not spica_hit_moon

    lord_1 = houses_list[0]["ruler"]
    lord_7 = houses_list[6]["ruler"]

    saturn_in_1st = planets_data["Saturn"]["house"] == 1 or (
        planets_data["Saturn"]["motion"]["retrograde"] and min_sep(planets_data["Saturn"]["lon"], asc_lon) <= 3.0
    )
    saturn_in_7th = planets_data["Saturn"]["house"] == 7 or (
        planets_data["Saturn"]["motion"]["retrograde"] and min_sep(planets_data["Saturn"]["lon"], dsc_lon) <= 3.0
    )

    considerations = {
        "asc_too_early": asc_info["deg_in_sign"] < 3.0,
        "asc_too_late": asc_info["deg_in_sign"] >= 27.0,
        "moon_void_of_course": dynamics["moon_void_of_course"],
        "lilly_voc_mitigated": dynamics["lilly_voc_mitigated"],
        "moon_via_combusta": moon_via_combusta,
        "saturn_in_1st": saturn_in_1st,
        "saturn_in_7th": saturn_in_7th,
        "south_node_in_1st": points_data["SouthNode"]["house"] == 1,
        "lord_1_combust": planets_data[lord_1]["solar_condition"]["status"] == "Combust",
        "hour_ruler_matches_lord_1": _check_hour_radicality(planetary_hour["hour_ruler"], lord_1),
    }

    offset_delta = local_dt.utcoffset()
    offset_hours = (offset_delta.total_seconds() / 3600.0) if offset_delta else 0.0
    sign_ch = "+" if offset_hours >= 0 else "-"
    abs_h = abs(offset_hours)
    tz_offset_str = f"UTC{sign_ch}{int(abs_h):02d}:{int(round((abs_h % 1)*60)):02d}"

    # Local Mean Solar Time (based on actual city longitude) vs standard clock meridian
    std_meridian = offset_hours * 15.0
    solar_diff_minutes = round((loc["lon"] - std_meridian) * 4.0, 1)
    lmst_dt = utc_dt + datetime.timedelta(hours=loc["lon"] / 15.0)
    lmst_str = lmst_dt.strftime("%Y-%m-%d %H:%M:%S")
    diff_sign = "+" if solar_diff_minutes >= 0 else "-"
    abs_min = int(round(abs(solar_diff_minutes)))
    diff_h, diff_m = divmod(abs_min, 60)
    solar_diff_label = f"{diff_sign}{diff_h}小时{diff_m:02d}分" if diff_h > 0 else f"{diff_sign}{diff_m}分钟"

    return {
        "meta": {
            "question": question,
            "local_datetime": local_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "tz_name": loc["tz"],
            "tz_offset": tz_offset_str,
            "utc_datetime": utc_dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "local_mean_solar_time": lmst_str,
            "solar_diff_minutes_from_clock_tz": solar_diff_minutes,
            "solar_diff_label": solar_diff_label,
            "jd_ut": round(jd_ut, 6),
            "location": loc,
            "house_system": "Whole Sign (整宫制)",
            "zodiac": "Tropical (回归黄道)",
            "dignity_system": {
                "standard": "William Lilly Classical",
                "terms": terms_system,
                "triplicity": triplicity_system,
            },
            "sect": sect,
            "sect_zh": sect_zh,
            "sun_altitude_deg": round(sun_alt, 2),
            "planetary_hour": planetary_hour,
            "lord_1": lord_1,
            "lord_7": lord_7,
        },
        "angles": {
            "ASC": {**asc_info, "house": 1},
            "MC": {**mc_info, "house": mc_house},
            "DSC": {**dsc_info, "house": 7},
            "IC": {**ic_info, "house": ic_house},
        },
        "houses": houses_list,
        "planets": planets_data,
        "points": points_data,
        "outer_planets": outer_data,
        "outer_tight_hits": outer_tight_hits,
        "receptions": receptions,
        "dynamics": dynamics,
        "considerations_before_judgment": considerations,
    }


def _check_hour_radicality(hour_ruler: str, lord_1: str) -> dict[str, Any]:
    if hour_ruler == lord_1:
        return {"radical": True, "reason": "行星时主星与第1宫主星同星"}
    # Same triplicity element (by day/domicile rulership or humoral nature)
    hot_dry = {"Sun", "Mars"}
    cold_dry = {"Saturn"}
    hot_moist = {"Jupiter"}
    cold_moist = {"Moon", "Venus"}
    neutral = {"Mercury"}
    groups = [hot_dry, cold_dry, hot_moist, cold_moist, neutral]
    same_nature = any(hour_ruler in g and lord_1 in g for g in groups)
    if same_nature:
        return {"radical": True, "reason": "行星时主星与第1宫主星同寒热性质"}
    return {"radical": False, "reason": "行星时主星与第1宫主星未呈现传统同质/同星匹配(现代古典仍可结合宫位对照参考)"}


# ---------------------------------------------------------------------------
# SVG Whole-Sign Wheel Renderer
# ---------------------------------------------------------------------------

def _polar_xy(cx: float, cy: float, r: float, lon: float, lon_0: float) -> tuple[float, float]:
    delta = (lon - lon_0) % 360.0
    svg_deg = (180.0 - delta) % 360.0
    rad = math.radians(svg_deg)
    return cx + r * math.cos(rad), cy + r * math.sin(rad)


def _annular_sector_path(cx: float, cy: float, r_in: float, r_out: float, lon_start: float, lon_end: float, lon_0: float) -> str:
    x1_out, y1_out = _polar_xy(cx, cy, r_out, lon_start, lon_0)
    x2_out, y2_out = _polar_xy(cx, cy, r_out, lon_end, lon_0)
    x2_in, y2_in = _polar_xy(cx, cy, r_in, lon_end, lon_0)
    x1_in, y1_in = _polar_xy(cx, cy, r_in, lon_start, lon_0)
    # Counter-clockwise in astrological lon = sweep_flag 0 in SVG screen coords (y down)
    return (
        f"M {x1_out:.2f} {y1_out:.2f} "
        f"A {r_out} {r_out} 0 0 0 {x2_out:.2f} {y2_out:.2f} "
        f"L {x2_in:.2f} {y2_in:.2f} "
        f"A {r_in} {r_in} 0 0 1 {x1_in:.2f} {y1_in:.2f} Z"
    )


def render_whole_sign_svg(chart: dict[str, Any], output_path: str) -> str:
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    cx, cy = 450.0, 420.0
    R_OUTER = 365.0
    R_SIGN = 310.0
    R_HOUSE = 270.0
    R_ASPECT = 140.0

    asc_sign_idx = chart["angles"]["ASC"]["sign_idx"]
    lon_0 = asc_sign_idx * 30.0

    elem_fill = {
        "Fire": "#FDE8E4",
        "Earth": "#EFEAD8",
        "Air": "#E6F2F5",
        "Water": "#E5ECF6",
    }

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 960" width="900" height="960">',
        '<defs><style>',
        '.title { font: 700 18px "Microsoft YaHei", "PingFang SC", sans-serif; fill: #2C2A29; }',
        '.meta { font: 400 13px "Microsoft YaHei", "PingFang SC", sans-serif; fill: #4A4642; }',
        '.sign-sym { font: 700 20px "Segoe UI Symbol", "Apple Symbols", sans-serif; fill: #2C2A29; }',
        '.sign-zh { font: 600 11px "Microsoft YaHei", "PingFang SC", sans-serif; fill: #55504A; }',
        '.house-lbl { font: 700 11px "Microsoft YaHei", "PingFang SC", sans-serif; fill: #3E3A36; }',
        '.planet-lbl { font: 700 13px "Segoe UI Symbol", "Microsoft YaHei", sans-serif; fill: #1F1D1B; }',
        '.deg-lbl { font: 400 10px "Consolas", "Microsoft YaHei", monospace; fill: #4E4A45; }',
        '.angle-lbl { font: 700 12px "Microsoft YaHei", "Consolas", sans-serif; fill: #9E2A2B; }',
        '</style></defs>',
        '<rect x="0" y="0" width="900" height="960" fill="#FAF7F0"/>',
        f'<text x="450" y="30" text-anchor="middle" class="title">西方古典卜卦整宫制星盘 · Whole Sign Horary Chart</text>',
    ]

    # 1. Outer Sign Ring (12 sectors) & Degree ticks
    for h_obj in chart["houses"]:
        s_idx = h_obj["sign_idx"]
        sign = SIGNS[s_idx]
        l_start = s_idx * 30.0
        l_end = l_start + 30.0
        l_mid = l_start + 15.0
        d_path = _annular_sector_path(cx, cy, R_SIGN, R_OUTER, l_start, l_end, lon_0)
        parts.append(f'<path d="{d_path}" fill="{elem_fill[sign["element"]]}" stroke="#8C8275" stroke-width="1"/>')

        # Sign symbol & short name
        sx, sy = _polar_xy(cx, cy, (R_OUTER + R_SIGN) / 2.0 + 7.0, l_mid, lon_0)
        zx, zy = _polar_xy(cx, cy, (R_OUTER + R_SIGN) / 2.0 - 11.0, l_mid, lon_0)
        parts.append(f'<text x="{sx:.1f}" y="{sy:.1f}" text-anchor="middle" dominant-baseline="central" class="sign-sym">{sign["symbol"]}</text>')
        parts.append(f'<text x="{zx:.1f}" y="{zy:.1f}" text-anchor="middle" dominant-baseline="central" class="sign-zh">{sign["short_zh"]}</text>')

        # 5-degree ticks on inner border of sign ring
        for step_deg in range(5, 30, 5):
            tlon = l_start + step_deg
            r_t_in = R_SIGN if step_deg % 10 != 0 else R_SIGN - 5.0
            tx1, ty1 = _polar_xy(cx, cy, R_SIGN + 5.0, tlon, lon_0)
            tx2, ty2 = _polar_xy(cx, cy, r_t_in, tlon, lon_0)
            parts.append(f'<line x1="{tx1:.1f}" y1="{ty1:.1f}" x2="{tx2:.1f}" y2="{ty2:.1f}" stroke="#8C8275" stroke-width="0.8"/>')

    # 2. House Ring (R_SIGN to R_HOUSE) & Inner Circle
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_SIGN}" fill="none" stroke="#2C2A29" stroke-width="1.5"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_HOUSE}" fill="#FFFDF8" stroke="#2C2A29" stroke-width="1.5"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_ASPECT}" fill="#FAF7F0" stroke="#BDB4A6" stroke-width="1.2"/>')

    for h_obj in chart["houses"]:
        h_num = h_obj["house"]
        l_start = h_obj["cusp_lon"]
        l_mid = l_start + 15.0
        is_angular = h_num in (1, 4, 7, 10)
        sw = "2.2" if is_angular else "0.9"
        col = "#2C2A29" if is_angular else "#B8AFA2"
        r_start = R_ASPECT if is_angular else R_HOUSE
        x1, y1 = _polar_xy(cx, cy, R_OUTER, l_start, lon_0)
        x2, y2 = _polar_xy(cx, cy, r_start, l_start, lon_0)
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{sw}"/>')

        hx, hy = _polar_xy(cx, cy, (R_SIGN + R_HOUSE) / 2.0, l_mid, lon_0)
        parts.append(
            f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="middle" dominant-baseline="central" class="house-lbl">'
            f'{h_num}宫·{h_obj["ruler_symbol"]}</text>'
        )

    # 3. Aspect chords inside R_ASPECT
    for asp in chart["dynamics"]["instant_aspects"]:
        pa = chart["planets"][asp["planet_a"]]["lon"]
        pb = chart["planets"][asp["planet_b"]]["lon"]
        ax1, ay1 = _polar_xy(cx, cy, R_ASPECT, pa, lon_0)
        ax2, ay2 = _polar_xy(cx, cy, R_ASPECT, pb, lon_0)
        deg_val = asp["aspect_deg"]
        if deg_val in (60.0, 120.0):
            acol = "#2E6F5E"
        elif deg_val in (90.0, 180.0):
            acol = "#B84A39"
        else:
            acol = "#7D622E"
        dash = "" if "Applying" in asp["motion"] or "Partile" in asp["motion"] else ' stroke-dasharray="4,3"'
        parts.append(f'<line x1="{ax1:.1f}" y1="{ay1:.1f}" x2="{ax2:.1f}" y2="{ay2:.1f}" stroke="{acol}" stroke-width="1.1" opacity="0.75"{dash}/>')

    # 4. Exact Angles (ASC, DSC, MC, IC)
    for ang_key in ("ASC", "DSC", "MC", "IC"):
        ang = chart["angles"][ang_key]
        a_lon = ang["lon"]
        x_in, y_in = _polar_xy(cx, cy, R_ASPECT - 12.0, a_lon, lon_0)
        x_out, y_out = _polar_xy(cx, cy, R_OUTER + 18.0, a_lon, lon_0)
        parts.append(f'<line x1="{x_in:.1f}" y1="{y_in:.1f}" x2="{x_out:.1f}" y2="{y_out:.1f}" stroke="#9E2A2B" stroke-width="1.6" stroke-dasharray="6,3"/>')
        lx, ly = _polar_xy(cx, cy, R_OUTER + 34.0, a_lon, lon_0)
        lbl = f'{ang_key} {ang["dm"]}' if ang_key in ("ASC", "MC") else ang_key
        parts.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" dominant-baseline="central" class="angle-lbl">{lbl}</text>')

    # 5. Planets & Points placement with anti-overlap spreading
    body_items: list[dict[str, Any]] = []
    for p_name, _, _, _ in CLASSICAL_PLANETS:
        p = chart["planets"][p_name]
        r_mark = "R" if p["motion"]["retrograde"] else ""
        body_items.append({"key": p_name, "sym": p["symbol"], "lon": p["lon"], "dm": p["dm"], "tag": r_mark, "color": "#1F1D1B"})
    for pt_key in ("NorthNode", "SouthNode", "PartOfFortune"):
        pt = chart["points"][pt_key]
        body_items.append({"key": pt_key, "sym": pt["symbol"], "lon": pt["lon"], "dm": pt["dm"], "tag": "", "color": "#5B4B3A"})

    body_items.sort(key=lambda item: (item["lon"] - lon_0) % 360.0)
    disp_deltas = [(item["lon"] - lon_0) % 360.0 for item in body_items]
    # Iterative repulsion to avoid overlapping text within 8 degrees
    min_gap = 8.5
    for _ in range(12):
        for idx in range(len(disp_deltas)):
            nxt = (idx + 1) % len(disp_deltas)
            gap = (disp_deltas[nxt] - disp_deltas[idx]) % 360.0
            if 0.0 <= gap < min_gap:
                shift = 0.5 * (min_gap - gap)
                disp_deltas[idx] = (disp_deltas[idx] - shift) % 360.0
                disp_deltas[nxt] = (disp_deltas[nxt] + shift) % 360.0

    for idx, item in enumerate(body_items):
        true_lon = item["lon"]
        disp_lon = (lon_0 + disp_deltas[idx]) % 360.0
        # Dot at true longitude on R_HOUSE
        dx, dy = _polar_xy(cx, cy, R_HOUSE, true_lon, lon_0)
        parts.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="3.2" fill="#9E2A2B"/>')
        # Leader line from true dot to label
        r_lbl = 228.0 if idx % 2 == 0 else 188.0
        lx, ly = _polar_xy(cx, cy, r_lbl, disp_lon, lon_0)
        gx, gy = _polar_xy(cx, cy, r_lbl + 18.0, disp_lon, lon_0)
        parts.append(f'<line x1="{dx:.1f}" y1="{dy:.1f}" x2="{gx:.1f}" y2="{gy:.1f}" stroke="#B8AFA2" stroke-width="0.9"/>')
        sym_txt = f'{item["sym"]}{item["tag"]}'
        parts.append(
            f'<text x="{lx:.1f}" y="{ly - 5:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'class="planet-lbl" style="fill:{item["color"]}">{sym_txt}</text>'
        )
        parts.append(
            f'<text x="{lx:.1f}" y="{ly + 9:.1f}" text-anchor="middle" dominant-baseline="central" class="deg-lbl">{item["dm"]}</text>'
        )

    # 6. Bottom Metadata Panel
    m = chart["meta"]
    q_esc = html.escape(m["question"] or "（未附具体题干）")
    if len(q_esc) > 54:
        q_esc = q_esc[:53] + "…"
    city_esc = html.escape(m["location"]["city"])
    parts.append('<rect x="30" y="820" width="840" height="122" rx="8" fill="#F3EDE0" stroke="#CFC6B4" stroke-width="1"/>')
    parts.append(f'<text x="50" y="846" class="title" style="font-size:15px">问卜事项：{q_esc}</text>')
    parts.append(
        f'<text x="50" y="874" class="meta">起盘时间：{html.escape(m["local_datetime"])} ({html.escape(m["tz_name"])} {html.escape(m["tz_offset"])})  |  UTC：{html.escape(m["utc_datetime"])}</text>'
    )
    solar_svg_tip = (
        f'  |  当地平太阳时：{m["local_mean_solar_time"][11:16]}({m["solar_diff_label"]})'
        if abs(m.get("solar_diff_minutes_from_clock_tz", 0.0)) >= 30.0
        else ""
    )
    parts.append(
        f'<text x="50" y="898" class="meta">起盘地点：{city_esc} (纬度 {m["location"]["lat"]:.4f}°, 经度 {m["location"]["lon"]:.4f}°){html.escape(solar_svg_tip)}  |  '
        f'盘型：{html.escape(m["sect_zh"])}  |  行星时：{html.escape(m["planetary_hour"]["hour_ruler_zh"])}时</text>'
    )
    parts.append(
        f'<text x="50" y="922" class="meta">轴点：ASC {html.escape(chart["angles"]["ASC"]["formatted"])}  |  '
        f'MC {html.escape(chart["angles"]["MC"]["formatted"])}(落第{chart["angles"]["MC"]["house"]}宫)  |  '
        f'标准：{html.escape(m["dignity_system"]["terms"])}界 / {html.escape(m["dignity_system"]["triplicity"])}三分</text>'
    )
    parts.append("</svg>")

    svg_content = "\n".join(parts)
    out_file.write_text(svg_content, encoding="utf-8")
    return str(out_file)


# ---------------------------------------------------------------------------
# Markdown Renderer
# ---------------------------------------------------------------------------

def render_markdown_summary(chart: dict[str, Any]) -> str:
    m = chart["meta"]
    ang = chart["angles"]
    dyn = chart["dynamics"]
    cons = chart["considerations_before_judgment"]
    lines: list[str] = []

    lines.append("### 星盘计算基准（Whole Sign 整宫制）")
    if m["question"]:
        lines.append(f"- **所问事项**：{m['question']}")
    lines.append(f"- **心念时间**：`{m['local_datetime']}` ({m['tz_name']} `{m['tz_offset']}`) / `{m['utc_datetime']}`")
    lines.append(f"- **当地太阳时**：`{m['local_mean_solar_time']}`（按该地真实经度计算，较当前钟表标准经线自然时差 `{m['solar_diff_label']}`）")
    loc = m["location"]
    note_str = f"（{loc['notes']}）" if loc.get("notes") else ""
    lines.append(f"- **地点经纬**：{loc['city']} (`{loc['lat']:.4f}°N, {loc['lon']:.4f}°E`) {note_str} [来源: {loc['source']}]")
    lines.append(f"- **盘型与时辰**：{m['sect_zh']} | 太阳高度角 `{m['sun_altitude_deg']}°` | 行星时主星：**{m['planetary_hour']['hour_ruler_zh']}**（日主星：{m['planetary_hour']['day_ruler_zh']}）")
    lines.append(f"- **精确轴点**：`ASC` {ang['ASC']['formatted']} | `MC` {ang['MC']['formatted']}（落整宫第 {ang['MC']['house']} 宫） | `DSC` {ang['DSC']['formatted']} | `IC` {ang['IC']['formatted']}")
    lines.append(f"- **尊贵流派**：{m['dignity_system']['standard']} (`terms={m['dignity_system']['terms']}`, `triplicity={m['dignity_system']['triplicity']}`)")
    lines.append("")

    lines.append("### 整宫制十二宫配置")
    lines.append("| 宫位 | 宫位性质 | 所在星座 | 古典宫主星 | 宫内星体/虚点 |")
    lines.append("| :--- | :--- | :--- | :--- | :--- |")
    for h in chart["houses"]:
        occ = "、".join(h["occupants"]) if h["occupants"] else "—"
        lines.append(f"| 第 {h['house']} 宫 | {h['modality']} | {h['sign_symbol']} {h['sign_zh']} | {h['ruler_symbol']} {h['ruler_zh']} | {occ} |")
    lines.append("")

    lines.append("### 古典七曜与虚点状态")
    lines.append("| 星体 | 落座度数 | 整宫 | 顺逆状态 | 日光状态 | 先天尊贵/落陷 (得分) |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    for p_name, _, _, _ in CLASSICAL_PLANETS:
        p = chart["planets"][p_name]
        dig = p["dignity"]
        tags = dig["dignities"] + dig["debilities"]
        dig_str = "、".join(tags) if tags else "—"
        crit = " [危度]" if p["critical_degree"] else ""
        stars = "".join(f" [合{st['star_zh']}{st['orb_deg']}°]" for st in p["fixed_stars"])
        lines.append(
            f"| {p['symbol']} {p['zh']} | {p['formatted']}{crit}{stars} | 第{p['house']}宫 | "
            f"{p['motion']['zh']} (`{p['speed']}°/d`) | {p['solar_condition']['zh']} | {dig_str} (`{dig['score']:+d}`) |"
        )
    for pt_key in ("NorthNode", "SouthNode", "PartOfFortune"):
        pt = chart["points"][pt_key]
        extra = f"定位星: {pt['dispositor_zh']}" if pt_key == "PartOfFortune" else "虚点"
        lines.append(f"| {pt['symbol']} {pt['zh']} | {pt['formatted']} | 第{pt['house']}宫 | — | — | {extra} |")
    lines.append("")

    if chart["outer_tight_hits"]:
        lines.append("### 三王星紧合警示（<=1.5°）")
        for hit in chart["outer_tight_hits"]:
            lines.append(f"- {hit['outer']}紧合 **{hit['target']}**（容许度 `{hit['orb_deg']}°`）")
        lines.append("")

    lines.append("### 接纳与互容（Reception）")
    if chart["receptions"]["mutual_receptions"]:
        for mr in chart["receptions"]["mutual_receptions"]:
            lines.append(f"- **互容**：{PLANET_ZH[mr['planet_a']]} ↔ {PLANET_ZH[mr['planet_b']]}（{mr['type']}）")
    major_rels = [r for r in chart["receptions"]["relations"] if r["is_major_positive"] or r["negative_by"]]
    for r in major_rels:
        lines.append(f"- {r['summary']}")
    if not chart["receptions"]["mutual_receptions"] and not major_rels:
        lines.append("- 当前无主要庙旺接纳或负接纳。")
    lines.append("")

    lines.append("### 相位与本座成事动力学")
    if dyn["instant_aspects"]:
        lines.append("- **容许度内即时相位**：")
        for a in dyn["instant_aspects"]:
            lines.append(
                f"  - {PLANET_ZH[a['planet_a']]} {a['aspect_symbol']} {PLANET_ZH[a['planet_b']]} "
                f"({a['aspect_zh']}, orb `{a['orb_deg']}°`, {a['motion']})"
            )
    if dyn["future_perfections_in_sign"]:
        lines.append("- **出座前精确入相位成相序（按时间先后）**：")
        for f in dyn["future_perfections_in_sign"]:
            lines.append(
                f"  - `{f['days_until_exact']}天` 后：{PLANET_ZH[f['planet_a']]} {f['aspect_symbol']} {PLANET_ZH[f['planet_b']]} "
                f"({f['aspect_zh']}, 初距 `{f['initial_orb_deg']}°`, 精确于 `{f['exact_utc']}`)"
            )
    else:
        lines.append("- **出座前精确成相**：无。")

    lines.append(f"- **月亮本座轨迹**：过去最近相位 = `{dyn['moon_last_aspect'] or '本座内未曾接触他星'}`；未来下一相位 = `{dyn['moon_next_aspect'] or '空亡(Void of Course)'}`")
    if dyn["translations_of_light"]:
        for t in dyn["translations_of_light"]:
            lines.append(f"- **光线传递**：{PLANET_ZH[t['translator']]} 传光 {PLANET_ZH[t['from_planet']]} → {PLANET_ZH[t['to_planet']]}（{t['via_past']} ; {t['via_future']}）")
    if dyn["collections_of_light"]:
        for c in dyn["collections_of_light"]:
            lines.append(f"- **光线收集**：{PLANET_ZH[c['collector']]} 收集 {PLANET_ZH[c['planet_a']]} 与 {PLANET_ZH[c['planet_b']]}（{c['aspect_a_h']} ; {c['aspect_b_h']}）")
    if dyn["prohibitions"]:
        for pr in dyn["prohibitions"]:
            lines.append(f"- **阻断候选**：{pr['intended_pair']} 之前存在较早事件 `{pr['intervening_event']}`")
    if dyn["refranations_and_evasions"]:
        for re_ev in dyn["refranations_and_evasions"]:
            lines.append(f"- **未能成相（退避/逃逸）**：{PLANET_ZH[re_ev['planet_a']]} {re_ev['aspect']} {PLANET_ZH[re_ev['planet_b']]} → {re_ev['outcome']}")
    lines.append("")

    lines.append("### 卦前警示扫描（Considerations Before Judgment）")
    flags = []
    if cons["asc_too_early"]:
        flags.append("上升点 < 3°（时机未熟/局势尚早）")
    if cons["asc_too_late"]:
        flags.append("上升点 >= 27°（大局已定/求问偏晚）")
    if cons["moon_void_of_course"]:
        mit = "（落金牛/巨蟹/射手/双鱼，Lilly体系有缓解）" if cons["lilly_voc_mitigated"] else ""
        flags.append(f"月亮空亡(Void of Course){mit}")
    if cons["moon_via_combusta"]:
        flags.append("月亮落燃烧之路(Via Combusta)")
    if cons["saturn_in_1st"]:
        flags.append("土星落第1宫或逆行紧合ASC（求问方承压/受阻）")
    if cons["saturn_in_7th"]:
        flags.append("土星落第7宫或逆行紧合DSC（对方受阻或占星师需防判读盲区）")
    if cons["south_node_in_1st"]:
        flags.append("南交点落第1宫（精力/状态损耗）")
    if cons["lord_1_combust"]:
        flags.append("第1宫主星焦伤（求问人焦虑/看不清局势或受压制）")
    lines.append(f"- **根基性校验**：{cons['hour_ruler_matches_lord_1']['reason']}")
    lines.append("- **警示清单**：" + ("；".join(flags) if flags else "无特殊卦前警示，盘面清晰。"))

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Western Horary Astrology Whole-Sign Engine")
    parser.add_argument("--datetime", required=True, help="Local datetime, e.g. '2026-12-07 14:30'")
    parser.add_argument("--city", default=None, help="City name, e.g. '上海' or 'London'")
    parser.add_argument("--lat", type=float, default=None, help="Latitude (North positive)")
    parser.add_argument("--lon", type=float, default=None, help="Longitude (East positive)")
    parser.add_argument("--tz", default=None, help="IANA timezone, e.g. 'Asia/Shanghai'")
    parser.add_argument("--question", default="", help="Horary question text")
    parser.add_argument("--terms", choices=["ptolemaic", "egyptian"], default="ptolemaic", help="Terms system")
    parser.add_argument("--triplicity", choices=["dorothean", "lilly"], default="dorothean", help="Triplicity system")
    parser.add_argument("--format", choices=["json", "markdown", "both"], default="both", help="Output format")
    parser.add_argument("--svg", default=None, help="Optional output path for Whole-Sign SVG chart")

    args = parser.parse_args()
    chart = build_horary_chart(
        dt_str=args.datetime,
        city=args.city,
        lat=args.lat,
        lon=args.lon,
        tz=args.tz,
        question=args.question,
        terms_system=args.terms,
        triplicity_system=args.triplicity,
    )

    if args.svg:
        svg_path = render_whole_sign_svg(chart, args.svg)
        chart["meta"]["svg_path"] = svg_path

    if args.format == "json":
        print(json.dumps(chart, ensure_ascii=False, indent=2))
    elif args.format == "markdown":
        print(render_markdown_summary(chart))
    else:
        print(render_markdown_summary(chart))
        print("\n---JSON_DATA---\n")
        print(json.dumps(chart, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
