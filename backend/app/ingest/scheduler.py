from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.config import settings
from app.db.session import AsyncSessionLocal
from app.ingest.rss import run_ingestion_pipeline
from app.ingest.google_trends import run_google_trends_sync
from app.settings_service import get_setting_value

scheduler = AsyncIOScheduler()


async def scheduled_job():
    print("[SocialEye Scheduler] Starting scheduled ingest & evaluation job...")
    async with AsyncSessionLocal() as session:
        max_items = int(await get_setting_value(session, "max_items_per_feed", settings.MAX_ITEMS_PER_FEED))
        result = await run_ingestion_pipeline(session, max_items_per_feed=max_items)
        print(f"[SocialEye Scheduler] Completed job: {result}")


async def scheduled_google_trends_job():
    print("[SocialEye Scheduler] Starting scheduled Google Trends sync job...")
    async with AsyncSessionLocal() as session:
        result = await run_google_trends_sync(session)
        print(f"[SocialEye Scheduler] Completed Google Trends sync: {result}")


def start_scheduler():
    scheduler.add_job(
        scheduled_job,
        "interval",
        minutes=settings.INGEST_INTERVAL_MINUTES,
        id="socialeye_ingest_job",
        replace_existing=True,
    )
    scheduler.add_job(
        scheduled_google_trends_job,
        "interval",
        hours=6,
        id="google_trends_sync_job",
        replace_existing=True,
    )
    scheduler.start()


def reschedule_ingest_job(minutes: int):
    safe_minutes = max(5, int(minutes))
    if scheduler.running:
        scheduler.reschedule_job("socialeye_ingest_job", trigger="interval", minutes=safe_minutes)


def reschedule_google_trends_job(hours: int):
    safe_hours = max(1, int(hours))
    if scheduler.running:
        scheduler.reschedule_job("google_trends_sync_job", trigger="interval", hours=safe_hours)


def stop_scheduler():
    scheduler.shutdown()
