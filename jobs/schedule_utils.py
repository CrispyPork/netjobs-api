# jobs/schedule_utils.py
from datetime import datetime, timedelta
from django.utils import timezone

def compute_next_run(schedule: dict) -> datetime | None:
    if not schedule: return None
    now = timezone.now()
    mode = schedule.get("mode")
    tz = timezone.get_current_timezone()

    if mode == "once":
        at = schedule.get("at") or schedule.get("schedule_at")
        if not at: return None
        dt = timezone.make_aware(datetime.fromisoformat(at.replace("Z","")), tz) if "T" in at else None
        return dt if dt and dt > now else None

    if mode == "weekly":
        days = schedule.get("weekly", {}).get("days", [])
        t = schedule.get("weekly", {}).get("time")
        if not days or not t: return None
        hh, mm = map(int, t.split(":"))
        for i in range(14):
            d = (now + timedelta(days=i)).astimezone(tz).replace(hour=hh, minute=mm, second=0, microsecond=0)
            if d.weekday() in days and d > now:
                return d
        return None

    if mode == "monthly":
        day = int(schedule.get("monthly", {}).get("day", 1))
        t = schedule.get("monthly", {}).get("time")
        if not day or not t: return None
        hh, mm = map(int, t.split(":"))
        y, m = now.year, now.month
        def mk(Y,M,D): 
            from calendar import monthrange
            D = min(D, monthrange(Y,M)[1])
            return timezone.make_aware(datetime(Y,M,D,hh,mm), tz)
        cand = mk(y, m, day)
        return cand if cand > now else mk(y + (m==12), (m % 12)+1, day)
    return None
