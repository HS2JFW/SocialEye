import asyncio
from datetime import datetime, timedelta, date
import re
import time
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET

import httpx
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.analyzer.aggregator import DIMENSIONS
from app.analyzer.provinces import extract_province
from app.db.models import GoogleTrendPoint, GoogleTrendTopic
from app.settings_service import get_setting_value
from app.system_monitor import task_tracker

TRENDING_RSS_URL = "https://trends.google.com/trending/rss?geo=TH"

EN_TO_TH_PROVINCE = {
    "bangkok": "กรุงเทพมหานคร",
    "krung thep maha nakhon": "กรุงเทพมหานคร",
    "chiang mai": "เชียงใหม่",
    "chiang rai": "เชียงราย",
    "chon buri": "ชลบุรี",
    "chonburi": "ชลบุรี",
    "phuket": "ภูเก็ต",
    "khon kaen": "ขอนแก่น",
    "nakhon ratchasima": "นครราชสีมา",
    "udon thani": "อุดรธานี",
    "ubon ratchathani": "อุบลราชธานี",
    "songkhla": "สงขลา",
    "surat thani": "สุราษฎร์ธานี",
    "nakhon si thammarat": "นครศรีธรรมราช",
    "nonthaburi": "นนทบุรี",
    "pathum thani": "ปทุมธานี",
    "samut prakan": "สมุทรปราการ",
    "samut sakhon": "สมุทรสาคร",
    "rayong": "ระยอง",
    "nakhon pathom": "นครปฐม",
    "phitsanulok": "พิษณุโลก",
    "phra nakhon si ayutthaya": "พระนครศรีอยุธยา",
    "ayutthaya": "พระนครศรีอยุธยา",
    "saraburi": "สระบุรี",
    "ratchaburi": "ราชบุรี",
    "kanchanaburi": "กาญจนบุรี",
    "phetchaburi": "เพชรบุรี",
    "prachuap khiri khan": "ประจวบคีรีขันธ์",
    "krabi": "กระบี่",
    "lampang": "ลำปาง",
    "nan": "น่าน",
    "phrae": "แพร่",
    "buri ram": "บุรีรัมย์",
    "buriram": "บุรีรัมย์",
    "surin": "สุรินทร์",
    "si sa ket": "ศรีสะเกษ",
    "roi et": "ร้อยเอ็ด",
    "maha sarakham": "มหาสารคาม",
    "kalasin": "กาฬสินธุ์",
    "sakon nakhon": "สกลนคร",
    "nakhon phanom": "นครพนม",
    "loei": "เลย",
    "nong khai": "หนองคาย",
    "chaiyaphum": "ชัยภูมิ",
    "chanthaburi": "จันทบุรี",
    "trat": "ตราด",
    "chachoengsao": "ฉะเชิงเทรา",
    "prachin buri": "ปราจีนบุรี",
    "sa kaeo": "สระแก้ว",
    "tak": "ตาก",
    "nakhon sawan": "นครสวรรค์",
    "phetchabun": "เพชรบูรณ์",
    "sukhothai": "สุโขทัย",
    "kamphaeng phet": "กำแพงเพชร",
    "phichit": "พิจิตร",
    "uttaradit": "อุตรดิตถ์",
    "lamphun": "ลำพูน",
    "mae hong son": "แม่ฮ่องสอน",
    "phayao": "พะเยา",
    "lop buri": "ลพบุรี",
    "sing buri": "สิงห์บุรี",
    "ang thong": "อ่างทอง",
    "chai nat": "ชัยนาท",
    "suphan buri": "สุพรรณบุรี",
    "nakhon nayok": "นครนายก",
    "samut songkhram": "สมุทรสงคราม",
    "trang": "ตรัง",
    "phatthalung": "พัทลุง",
    "satun": "สตูล",
    "chumphon": "ชุมพร",
    "ranong": "ระนอง",
    "phangnga": "พังงา",
    "phang nga": "พังงา",
    "yala": "ยะลา",
    "pattani": "ปัตตานี",
    "narathiwat": "นราธิวาส",
    "mukdahan": "มุกดาหาร",
    "yasothon": "ยโสธร",
    "amnat charoen": "อำนาจเจริญ",
    "bueng kan": "บึงกาฬ",
    "nong bua lam phu": "หนองบัวลำภู",
    "uthai thani": "อุทัยธานี",
}

MORAL_CLASSIFICATION_RULES = {
    "integrity": ["ทุจริต", "คอร์รัปชัน", "สินบน", "ป.ป.ช.", "โกง", "ยักยอก", "ฉ้อโกง", "คอลเซ็นเตอร์", "ฟอกเงิน", "ฮั้ว"],
    "discipline": ["วินัย", "จราจร", "เมาแล้วขับ", "กฎหมาย", "ตำรวจ", "จับกุม", "ฝ่าฝืน", "ใบสั่ง", "อุบัติเหตุ", "มลพิษ"],
    "public_mind": ["จิตอาสา", "บริจาค", "อาสาสมัคร", "กู้ภัย", "ช่วยเหลือ", "น้ำท่วม", "ผู้ประสบภัย", "แบ่งปัน"],
    "sufficiency": ["พอเพียง", "ประหยัด", "ยั่งยืน", "พลังงาน", "หนี้", "ออมเงิน", "zero waste", "esg", "เกษตร"],
    "gratitude": ["กตัญญู", "วันแม่", "วันพ่อ", "ผู้สูงอายุ", "ครู", "บุญคุณ", "พ่อแม่", "ไหว้ครู"],
}


def _normalize_province_name(geo_name: str) -> str:
    cleaned = re.sub(r"^(changwat|province of)\s+", "", geo_name.strip(), flags=re.IGNORECASE).strip()
    lower = cleaned.lower()
    if lower in EN_TO_TH_PROVINCE:
        return EN_TO_TH_PROVINCE[lower]
    th_prov = extract_province(cleaned)
    return th_prov if th_prov != "ระดับประเทศ" else cleaned


def _parse_traffic_num(traffic_str: str) -> int:
    if not traffic_str:
        return 0
    s = traffic_str.upper().replace(",", "").replace("+", "").strip()
    try:
        if s.endswith("M"):
            return int(float(s[:-1]) * 1_000_000)
        if s.endswith("K"):
            return int(float(s[:-1]) * 1_000)
        return int(float(s))
    except Exception:
        return 0


def _classify_trending_topic(title: str, news_title: str, custom_keywords: Dict[str, List[str]]) -> tuple:
    combined = f"{title} {news_title}".lower()
    for dim_key, kw_list in custom_keywords.items():
        for kw in kw_list:
            if kw and kw.lower() in combined:
                return dim_key, f"ตรงกับคำค้น: {kw}"
    for dim_key, rules in MORAL_CLASSIFICATION_RULES.items():
        for kw in rules:
            if kw in combined:
                return dim_key, f"เกี่ยวข้องกับประเด็น: {kw}"
    return "general", "กระแสค้นหายอดนิยมทั่วไป"


def _fetch_pytrends_batch_sync(keywords: List[str]) -> Dict[str, Any]:
    """Runs synchronous pytrends query for up to 5 keywords in Thailand (geo=TH)."""
    from pytrends.request import TrendReq

    pytrends = TrendReq(hl="th-TH", tz=420, timeout=(10, 25))
    kw_batch = keywords[:5]
    pytrends.build_payload(kw_batch, cat=0, timeframe="today 1-m", geo="TH")

    iot_df = pytrends.interest_over_time()
    daily_points = []
    if iot_df is not None and not iot_df.empty:
        for idx, row in iot_df.iterrows():
            d_str = idx.strftime("%Y-%m-%d")
            for kw in kw_batch:
                if kw in row:
                    daily_points.append({"date": d_str, "keyword": kw, "score": float(row[kw])})

    reg_df = pytrends.interest_by_region(resolution="REGION", inc_low_vol=True, inc_geo_code=False)
    regional_points = []
    if reg_df is not None and not reg_df.empty:
        for geo_name, row in reg_df.iterrows():
            prov_th = _normalize_province_name(str(geo_name))
            vals = [float(row[kw]) for kw in kw_batch if kw in row]
            if vals:
                avg_val = round(sum(vals) / len(vals), 2)
                if avg_val > 0:
                    regional_points.append({"province": prov_th, "score": avg_val})

    return {"daily": daily_points, "regional": regional_points}


async def _fetch_trending_rss() -> List[Dict[str, Any]]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; SocialEye/1.0)"}
    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.get(TRENDING_RSS_URL, headers=headers)
        res.raise_for_status()

    root = ET.fromstring(res.text)
    ns = {"ht": "https://trends.google.com/trending/rss"}
    items: List[Dict[str, Any]] = []

    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        traffic = (item.findtext("ht:approx_traffic", namespaces=ns) or "").strip()
        news_el = item.find("ht:news_item", namespaces=ns)
        news_title = ""
        news_url = ""
        if news_el is not None:
            news_title = (news_el.findtext("ht:news_item_title", namespaces=ns) or "").strip()
            news_url = (news_el.findtext("ht:news_item_url", namespaces=ns) or "").strip()

        if title:
            items.append({
                "title": title,
                "traffic": traffic,
                "traffic_num": _parse_traffic_num(traffic),
                "related_news_title": news_title,
                "related_news_url": news_url,
            })
    return items


async def run_google_trends_sync(session: AsyncSession) -> Dict[str, Any]:
    """Fetches Thailand Trending Searches RSS and 5-dimension Keyword Search Interest."""
    task_id = task_tracker.start_task("google_trends", "กำลังดึงข้อมูลจาก Google Trends (ประเทศไทย)", total=6)
    keywords_cfg = await get_setting_value(session, "google_trends_keywords", {})
    if not isinstance(keywords_cfg, dict):
        keywords_cfg = {}

    topics_saved = 0
    points_saved = 0
    errors: List[str] = []

    try:
        # 1. Fetch Thailand Trending RSS
        task_tracker.update_task(task_id, message="กำลังดึงกระแสคำค้นหายอดนิยมประจำวัน (geo=TH)...", current=1, total=6)
        try:
            rss_items = await _fetch_trending_rss()
            for it in rss_items[:30]:
                dim_key, relevance = _classify_trending_topic(it["title"], it["related_news_title"], keywords_cfg)
                existing = (
                    await session.execute(
                        select(GoogleTrendTopic)
                        .where(GoogleTrendTopic.title == it["title"])
                        .order_by(desc(GoogleTrendTopic.id))
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if existing and existing.fetched_at and (datetime.utcnow() - existing.fetched_at).total_seconds() < 43200:
                    existing.traffic = it["traffic"]
                    existing.traffic_num = it["traffic_num"]
                    existing.dimension = dim_key
                    existing.moral_relevance = relevance
                    existing.fetched_at = datetime.utcnow()
                else:
                    session.add(
                        GoogleTrendTopic(
                            title=it["title"],
                            traffic=it["traffic"],
                            traffic_num=it["traffic_num"],
                            dimension=dim_key,
                            moral_relevance=relevance,
                            related_news_title=it["related_news_title"],
                            related_news_url=it["related_news_url"],
                            published_at=datetime.utcnow(),
                            fetched_at=datetime.utcnow(),
                        )
                    )
                    topics_saved += 1
            await session.commit()
        except Exception as exc:
            errors.append(f"Trending RSS: {exc}")

        # 2. Fetch Keyword Search Interest per Dimension
        today_str = date.today().isoformat()
        for idx, (dim_key, dim_name) in enumerate(DIMENSIONS, start=2):
            kw_list = [str(k).strip() for k in (keywords_cfg.get(dim_key) or []) if str(k).strip()]
            task_tracker.update_task(
                task_id,
                message=f"กำลังดึงแนวโน้มคำค้นด้าน{dim_name} ({idx-1}/5)...",
                current=idx,
                total=6,
            )
            if not kw_list:
                continue
            try:
                batch_res = await asyncio.to_thread(_fetch_pytrends_batch_sync, kw_list)
                for pt in batch_res["daily"]:
                    existing_pt = (
                        await session.execute(
                            select(GoogleTrendPoint).where(
                                and_(
                                    GoogleTrendPoint.date == pt["date"],
                                    GoogleTrendPoint.dimension == dim_key,
                                    GoogleTrendPoint.keyword == pt["keyword"],
                                    GoogleTrendPoint.province == "ระดับประเทศ",
                                )
                            )
                        )
                    ).scalar_one_or_none()
                    if existing_pt:
                        existing_pt.interest_score = pt["score"]
                        existing_pt.fetched_at = datetime.utcnow()
                    else:
                        session.add(
                            GoogleTrendPoint(
                                date=pt["date"],
                                dimension=dim_key,
                                keyword=pt["keyword"],
                                interest_score=pt["score"],
                                province="ระดับประเทศ",
                            )
                        )
                    points_saved += 1

                for r_pt in batch_res["regional"]:
                    existing_reg = (
                        await session.execute(
                            select(GoogleTrendPoint).where(
                                and_(
                                    GoogleTrendPoint.date == today_str,
                                    GoogleTrendPoint.dimension == dim_key,
                                    GoogleTrendPoint.keyword == "__regional_avg__",
                                    GoogleTrendPoint.province == r_pt["province"],
                                )
                            )
                        )
                    ).scalar_one_or_none()
                    if existing_reg:
                        existing_reg.interest_score = r_pt["score"]
                        existing_reg.fetched_at = datetime.utcnow()
                    else:
                        session.add(
                            GoogleTrendPoint(
                                date=today_str,
                                dimension=dim_key,
                                keyword="__regional_avg__",
                                interest_score=r_pt["score"],
                                province=r_pt["province"],
                            )
                        )
                    points_saved += 1

                await session.commit()
                await asyncio.sleep(1.5)
            except Exception as exc:
                errors.append(f"{dim_name}: {exc}")

        msg = f"ซิงค์ Google Trends สำเร็จ (กระแสค้นหา {topics_saved} รายการ, จุดข้อมูล {points_saved} รายการ)"
        if errors:
            msg += f" — หมายเหตุ: {errors[0][:80]}"
        task_tracker.finish_task(task_id, msg, status="completed")
        return {"status": "success", "topics_saved": topics_saved, "points_saved": points_saved, "errors": errors, "message": msg}
    except Exception as exc:
        task_tracker.finish_task(task_id, f"ซิงค์ Google Trends ล้มเหลว: {exc}", status="failed")
        raise


async def get_google_trends_dashboard(session: AsyncSession, days: int = 30) -> Dict[str, Any]:
    """Builds the dedicated Google Trends Dashboard payload (0-100 Search Interest Index)."""
    start_date = (date.today() - timedelta(days=days)).isoformat()
    keywords_cfg = await get_setting_value(session, "google_trends_keywords", {})

    # National timeseries points
    nat_rows = (
        await session.execute(
            select(GoogleTrendPoint)
            .where(
                and_(
                    GoogleTrendPoint.province == "ระดับประเทศ",
                    GoogleTrendPoint.date >= start_date,
                )
            )
            .order_by(GoogleTrendPoint.date.asc())
        )
    ).scalars().all()

    by_date_dim: Dict[str, Dict[str, List[float]]] = {}
    kw_totals: Dict[str, Dict[str, List[float]]] = {k: {} for k, _ in DIMENSIONS}

    for r in nat_rows:
        if r.date not in by_date_dim:
            by_date_dim[r.date] = {}
        by_date_dim[r.date].setdefault(r.dimension, []).append(r.interest_score)
        if r.dimension in kw_totals:
            kw_totals[r.dimension].setdefault(r.keyword, []).append(r.interest_score)

    timeseries = []
    for d_str in sorted(by_date_dim.keys()):
        entry: Dict[str, Any] = {"date": d_str}
        for dk, _ in DIMENSIONS:
            vals = by_date_dim[d_str].get(dk, [])
            entry[dk] = round(sum(vals) / len(vals), 1) if vals else 0.0
        timeseries.append(entry)

    # Overview cards (last 7 days vs previous 7 days)
    recent_dates = sorted(by_date_dim.keys())
    last_7 = recent_dates[-7:]
    prev_7 = recent_dates[-14:-7]

    overview = []
    for dk, dname in DIMENSIONS:
        last_vals = [v for d in last_7 for v in by_date_dim[d].get(dk, [])]
        prev_vals = [v for d in prev_7 for v in by_date_dim[d].get(dk, [])]
        curr_avg = round(sum(last_vals) / len(last_vals), 1) if last_vals else 0.0
        prev_avg = round(sum(prev_vals) / len(prev_vals), 1) if prev_vals else 0.0
        delta = round(curr_avg - prev_avg, 1)

        top_kw = "-"
        if kw_totals[dk]:
            top_kw = max(kw_totals[dk].items(), key=lambda x: sum(x[1]) / max(1, len(x[1])))[0]

        overview.append({
            "key": dk,
            "name": dname,
            "score": curr_avg,
            "prev_score": prev_avg,
            "delta": delta,
            "top_keyword": top_kw,
            "keywords": keywords_cfg.get(dk, []) if isinstance(keywords_cfg, dict) else [],
        })

    # Regional Interest (provinces)
    reg_rows = (
        await session.execute(
            select(GoogleTrendPoint)
            .where(GoogleTrendPoint.province != "ระดับประเทศ")
            .order_by(desc(GoogleTrendPoint.date))
        )
    ).scalars().all()

    prov_map: Dict[str, Dict[str, float]] = {}
    for r in reg_rows:
        if r.province not in prov_map:
            prov_map[r.province] = {}
        if r.dimension not in prov_map[r.province]:
            prov_map[r.province][r.dimension] = r.interest_score

    provinces = []
    for prov, dims_dict in prov_map.items():
        avg_all = round(sum(dims_dict.values()) / max(1, len(dims_dict)), 1)
        provinces.append({
            "province": prov,
            "overall_interest": avg_all,
            "scores": {dk: round(dims_dict.get(dk, 0.0), 1) for dk, _ in DIMENSIONS},
        })
    provinces.sort(key=lambda x: x["overall_interest"], reverse=True)

    # Trending Topics
    topic_rows = (
        await session.execute(
            select(GoogleTrendTopic).order_by(desc(GoogleTrendTopic.fetched_at), desc(GoogleTrendTopic.traffic_num)).limit(40)
        )
    ).scalars().all()

    dim_name_map = dict(DIMENSIONS)
    trending_topics = [
        {
            "id": t.id,
            "title": t.title,
            "traffic": t.traffic or "-",
            "dimension": t.dimension or "general",
            "dimension_name": dim_name_map.get(t.dimension, "ทั่วไป"),
            "moral_relevance": t.moral_relevance,
            "related_news_title": t.related_news_title,
            "related_news_url": t.related_news_url,
            "fetched_at": t.fetched_at.isoformat() if t.fetched_at else None,
        }
        for t in topic_rows
    ]

    last_updated = None
    if topic_rows and topic_rows[0].fetched_at:
        last_updated = topic_rows[0].fetched_at.isoformat()
    elif nat_rows and nat_rows[-1].fetched_at:
        last_updated = nat_rows[-1].fetched_at.isoformat()

    return {
        "overview": overview,
        "timeseries": timeseries,
        "provinces": provinces[:30],
        "trending_topics": trending_topics,
        "keywords": keywords_cfg,
        "last_updated": last_updated,
    }
