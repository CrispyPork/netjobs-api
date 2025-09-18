import time
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from celery import shared_task
from .models import Job, JobDevice, JobDeviceLog
from .ws_publish import send_job, send_jd
from django.db.models import Q

def _update_counters(job_id: int):
    agg = (JobDevice.objects
           .filter(job_id=job_id)
           .values_list("status")
           .order_by())
    counts = {"queued":0,"running":0,"success":0,"failed":0,"canceled":0}
    for (s,) in agg:
        if s == "queued": counts["queued"] += 1
        elif s == "running": counts["running"] += 1
        elif s == "completed": counts["success"] += 1
        elif s == "failed": counts["failed"] += 1
        elif s == "canceled": counts["canceled"] += 1
    Job.objects.filter(id=job_id).update(counters=counts)
    send_job(job_id, {"type":"job.counters","data":counts})
    return counts

@shared_task(queue="jobs.orchestrator")
def kick_due_jobs():
    now = timezone.now()
    due = (Job.objects
           .filter(status="queued", stop_requested=False)
           .filter(Q(schedule_at__lte=now) | Q(next_run_at__lte=now))
           .order_by("id")[:100])
    for j in due:
        orchestrate_job.delay(j.id)  # same module, no import cycle
@shared_task(queue="jobs.device")
def run_device(job_device_id: int):
    jd = JobDevice.objects.select_related("job").get(id=job_device_id)
    host = jd.hostname or (jd.device.hostname if jd.device_id else "")
    ok = str(host).lower().startswith("r")

    started = timezone.now()
    JobDevice.objects.filter(id=jd.id).update(started_at=started, step="1/30")
    send_jd(jd.id, {"type":"device.state","data":{
        "job_device_id": jd.id, "hostname": host, "status":"running", "step":"1/30",
        "started_at": started.isoformat(), "finished_at": None
    }})

    seq = jd.last_seq
    for t in range(1, 31):
        now = timezone.now()
        seq += 1
        JobDeviceLog.objects.create(job_device_id=jd.id, seq=seq, ts=now, step=f"{t}/30", stream="stdout", line=f"tick {t}: show something -> output line {t}")
        JobDevice.objects.filter(id=jd.id).update(last_seq=seq, step=f"{t}/30")
        send_jd(jd.id, {"type":"device.log","data":{"job_device_id":jd.id,"seq":seq,"at":now.isoformat(),"stream":"stdout","line":f"tick {t}: show something -> output line {t}"}})

        if not ok and t == 25:
            # fail at 25s
            seq += 1
            errts = timezone.now()
            JobDeviceLog.objects.create(job_device_id=jd.id, seq=seq, ts=errts, step=f"{t}/30", stream="stderr", line="simulated failure at 25s")
            JobDevice.objects.filter(id=jd.id).update(last_seq=seq, status="failed", finished_at=errts, step=f"{t}/30", fail_reason="simulated failure at 25s")
            send_jd(jd.id, {"type":"device.log","data":{"job_device_id":jd.id,"seq":seq,"at":errts.isoformat(),"stream":"stderr","line":"simulated failure at 25s"}})
            send_jd(jd.id, {"type":"device.done","data":{"job_device_id":jd.id,"status":"failed","duration_s":(errts-started).total_seconds(),"last_seq":seq}})
            _update_counters(jd.job_id)
            return
        time.sleep(1)

    # success at 30s
    finished = timezone.now()
    JobDevice.objects.filter(id=jd.id).update(status="completed", finished_at=finished, step="30/30")
    send_jd(jd.id, {"type":"device.done","data":{"job_device_id":jd.id,"status":"completed","duration_s":(finished-started).total_seconds(),"last_seq":seq}})
    _update_counters(jd.job_id)

@shared_task(queue="jobs.orchestrator")
def orchestrate_job(job_id: int):
    # start job
    Job.objects.filter(id=job_id, status="queued").update(status="running", started_at=timezone.now())
    send_job(job_id, {"type":"job.state","data":{"status":"running"}})
    _update_counters(job_id)

    while True:
        job = Job.objects.get(id=job_id)
        # stop launching if user stop or fail-stop reached
        counters = job.counters or _update_counters(job_id)
        if job.stop_requested or counters.get("failed", 0) >= job.fail_stop:
            if not job.stop_requested and counters.get("failed",0) >= job.fail_stop:
                Job.objects.filter(id=job_id).update(stop_requested=True, stop_reason="fail_stop", stopped_at=timezone.now())
                job.stop_requested = True
                send_job(job_id, {"type":"job.event","data":{"name":"fail_stop"}})

        if job.stop_requested:
            to_cancel = list(
                JobDevice.objects.select_related("device")
                .filter(job_id=job_id, status="queued")
            )
            if to_cancel:
                now = timezone.now()
                ids = [jd.id for jd in to_cancel]
                JobDevice.objects.filter(id__in=ids).update(status="canceled", finished_at=now, step="canceled")
                for jd in to_cancel:
                    host = jd.hostname or (jd.device.hostname if jd.device_id else "")
                    send_jd(jd.id, {
                        "type": "device.state",
                        "data": {
                            "job_device_id": jd.id,
                            "hostname": host,
                            "status": "canceled",
                            "step": "canceled",
                            "started_at": jd.started_at.isoformat() if jd.started_at else None,
                            "finished_at": now.isoformat(),
                        },
                    })
                    send_jd(jd.id, {
                        "type": "device.done",
                        "data": {
                            "job_device_id": jd.id,
                            "status": "canceled",
                            "duration_s": 0,
                            "last_seq": jd.last_seq,
                        },
                    })
                counters = _update_counters(job_id)

        running = JobDevice.objects.filter(job_id=job_id, status="running").count()
        slots = max(job.concurrency - running, 0)

        # claim up to slots queued devices and dispatch
        if not job.stop_requested and slots > 0:
            with transaction.atomic():
                claim = list(JobDevice.objects.select_for_update(skip_locked=True)
                             .filter(job_id=job_id, status="queued")
                             .order_by("id")[:slots])
                for jd in claim:
                    JobDevice.objects.filter(id=jd.id).update(status="running", started_at=timezone.now(), step="connect")
                    send_jd(jd.id, {"type":"device.state","data":{
                        "job_device_id": jd.id, "hostname": jd.hostname, "status":"running", "step":"connect",
                        "started_at": timezone.now().isoformat(), "finished_at": None
                    }})
                ids = [jd.id for jd in claim]
            for jd_id in ids:
                run_device.delay(jd_id)

        # recompute counters
        counters = _update_counters(job_id)
        queued = counters["queued"]; running = counters["running"]

        if queued == 0 and running == 0:
            # finalize
            if counters["failed"] >= job.fail_stop:
                final = "failed"
            elif job.stop_requested:
                final = "canceled"
            else:
                final = "completed"
            Job.objects.filter(id=job_id).update(status=final, finished_at=timezone.now())
            send_job(job_id, {"type":"job.state","data":{"status":final}})
            send_job(job_id, {"type":"job.done","data":{"status":final,"totals":counters}})
            return

        time.sleep(0.5)
