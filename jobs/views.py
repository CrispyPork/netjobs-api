import json
from django.http import StreamingHttpResponse
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Job, JobDevice, JobDeviceLog
from .serializers import JobSerializer, JobDeviceSerializer, JobDeviceLogSerializer
from accounts.permissions import HasModelPerm, AnyOf, PermByActionMixin
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from rest_framework_simplejwt.authentication import JWTAuthentication
from accounts.permissions import HasModelPerm, AnyOf, PermByActionMixin
from jobs.serializers import JobDetailSerializer
from .schedule_utils import compute_next_run
# jobs/views.py
from django.utils import timezone
from django.db import transaction
from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import action
from .report import build_job_report
from django.http import HttpResponse
from  django.http import JsonResponse
from datetime import timedelta
from django.utils import timezone

from .models import Job, JobDevice, JobDeviceLog
from .serializers import (
    JobSerializer,
    JobDetailSerializer,
    JobDeviceSerializer,
    JobDeviceLogSerializer,
)

CANON = {"queued": 0, "running": 0, "success": 0, "failed": 0, "canceled": 0}

class JobViewSet(ModelViewSet):
    queryset = Job.objects.all().order_by("-created_at")
    permission_classes = [IsAuthenticated]
    authentication_classes = (JWTAuthentication,)
    serializer_class = JobSerializer

    def get_serializer_class(self):
        return JobDetailSerializer if self.action == "retrieve" else JobSerializer
    


    @transaction.atomic
    def create(self, request, *args, **kwargs):
        # Create Job
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        job: Job = ser.save(created_by=request.user)

        # Enforce counters shape and schedule mirror
        c = dict(CANON); c.update(job.counters or {})
        job.counters = c
        if job.schedule_at and not job.next_run_at:
            job.next_run_at = job.schedule_at
        if not job.fail_stop:
            job.fail_stop = 2
        job.save(update_fields=["counters", "next_run_at", "fail_stop"])

        # Optional device seeding: request.data.devices = [{device: id}|{hostname, vars?}] or [device_id,...]
        raw_devs = request.data.get("devices") or []
        created = 0
        for item in raw_devs:
            if isinstance(item, (int, str)):
                # Device FK only
                JobDevice.objects.create(job=job, device_id=int(item), hostname="", status="queued")
                created += 1
            elif isinstance(item, dict):
                dev_id = item.get("device")
                hostname = (item.get("hostname") or "").strip()
                vars_ = item.get("vars") or {}
                # Either device FK or manual hostname must exist
                if dev_id or hostname:
                    JobDevice.objects.create(
                        job=job,
                        device_id=dev_id,
                        hostname=hostname or "",
                        vars=vars_,
                        status="queued",
                        last_seq=0,
                    )
                    created += 1

        if created:
            job.device_count = created
            job.counters["queued"] = created
            job.save(update_fields=["device_count", "counters"])

        out = JobDetailSerializer(job).data
        headers = self.get_success_headers(out)
        return Response(out, status=status.HTTP_201_CREATED, headers=headers)

    def partial_update(self, request, *args, **kwargs):
        # Soft stop via PATCH {status:"canceled"}; orchestrator halts new launches
        job = self.get_object()
        if request.data.get("status") == "canceled" and not job.stop_requested:
            job.stop_requested = True
            job.stop_reason = "user"
            job.stopped_at = timezone.now()
            job.stopped_by = request.user
            job.save(update_fields=["stop_requested", "stop_reason", "stopped_at", "stopped_by"])
        serializer = self.get_serializer(job)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def devices(self, request, pk=None):
        qs = JobDevice.objects.filter(job_id=pk).order_by("id")
        return Response(JobDeviceSerializer(qs, many=True).data)

    @action(detail=True, methods=["get"])
    def export(self, request, pk=None):
        fmt = (request.query_params.get("format") or "ndjson").lower()
        job = self.get_object()
        fmt = "txt"

        if fmt == "ndjson":
            def gen():
                print("generating ndjson...")
                yield json.dumps({
                    "type": "job",
                    "job": {
                        "id": job.id, "name": job.name, "status": job.status,
                        "started_at": job.started_at.isoformat() if job.started_at else None,
                        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
                        "concurrency": job.concurrency, "fail_stop": job.fail_stop,
                        "counters": job.counters,
                        "commands": (job.task or {}).get("commands", []),
                    },
                }) + "\n"
                for jd in JobDevice.objects.filter(job_id=job.id).order_by("id"):
                    yield json.dumps({
                        "type": "device",
                        "device": {
                            "id": jd.id, "hostname": jd.hostname, "status": jd.status,
                            "started_at": jd.started_at.isoformat() if jd.started_at else None,
                            "finished_at": jd.finished_at.isoformat() if jd.finished_at else None,
                        },
                    }) + "\n"
                    for log in JobDeviceLog.objects.filter(job_device_id=jd.id).order_by("seq").iterator(chunk_size=1000):
                        yield json.dumps({
                            "type": "log",
                            "job_device_id": jd.id,
                            "hostname": jd.hostname,
                            "seq": log.seq,
                            "ts": log.ts.isoformat(),
                            "step": log.step,
                            "stream": log.stream,
                            "line": log.line,
                        }) + "\n"

            resp = StreamingHttpResponse(gen(), content_type="application/x-ndjson; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="job-{job.id}.ndjson"'
            return resp

        if fmt == "csv":
            lines = ["job_id,job_device_id,hostname,seq,ts,step,stream,line"]
            for jd in JobDevice.objects.filter(job_id=job.id).order_by("id"):
                for log in JobDeviceLog.objects.filter(job_device_id=jd.id).order_by("seq").iterator(chunk_size=1000):
                    def q(s): 
                        s = "" if s is None else str(s)
                        return '"' + s.replace('"','""') + '"'
                    lines.append(",".join([
                        str(job.id), str(jd.id), q(jd.hostname), str(log.seq),
                        q(log.ts.isoformat()), q(log.step), q(log.stream), q(log.line)
                    ]))
            body = "\n".join(lines)
            resp = HttpResponse(body, content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="job-{job.id}.csv"'
            return resp

        if fmt == "json":
            data = {
                "job": {
                    "id": job.id, "name": job.name, "status": job.status,
                    "started_at": job.started_at, "finished_at": job.finished_at,
                    "concurrency": job.concurrency, "fail_stop": job.fail_stop,
                    "counters": job.counters, "commands": (job.task or {}).get("commands", []),
                },
                "devices": [],
            }
            for jd in JobDevice.objects.filter(job_id=job.id).order_by("id"):
                dev = {
                    "id": jd.id, "hostname": jd.hostname, "status": jd.status,
                    "started_at": jd.started_at, "finished_at": jd.finished_at, "logs": []
                }
                for log in JobDeviceLog.objects.filter(job_device_id=jd.id).order_by("seq").iterator(chunk_size=1000):
                    dev["logs"].append({
                        "seq": log.seq, "ts": log.ts, "step": log.step, "stream": log.stream, "line": log.line
                    })
                data["devices"].append(dev)
            return JsonResponse(data)

        if fmt == "txt":
            def fmt_dt(dt):
                return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M:%S %Z") if dt else "-"

            def fmt_dur(start, end):
                if not start or not end:
                    return "-"
                sec = int((end - start).total_seconds())
                return str(timedelta(seconds=sec))

            lines = []
            cmds = (job.task or {}).get("commands", []) or []

            # Job header
            lines.append(f"Job {job.id} {job.name} [{job.status}]")
            lines.append(f"Started: {fmt_dt(job.started_at)}  Finished: {fmt_dt(job.finished_at)}")
            lines.append(f"Concurrency: {job.concurrency}  Fail-stop: {job.fail_stop}")
            if cmds:
                lines.append("Commands: " + " | ".join(cmds))

            # Per-device banner + logs
            for jd in JobDevice.objects.filter(job_id=job.id).order_by("id"):
                lines.append("")  # spacer
                lines.append("=" * 80)
                lines.append(f"Hostname: {jd.hostname or jd.id}")
                lines.append(f"Status: {jd.status}")
                lines.append(f"Started: {fmt_dt(jd.started_at)}")
                lines.append(f"Finished: {fmt_dt(jd.finished_at)}")
                lines.append(f"Duration: {fmt_dur(jd.started_at, jd.finished_at)}")
                lines.append("=" * 80)

                for log in JobDeviceLog.objects.filter(job_device_id=jd.id).order_by("seq").iterator(chunk_size=1000):
                    lines.append(f"[{log.ts}] {log.step or ''} {log.stream}: {log.line}")

            body = "\n".join(lines)
            resp = HttpResponse(body, content_type="text/plain; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename=\"job-{job.id}.txt\"'
            return resp

        return Response({"detail": "unsupported format"}, status=400)
    

    @action(detail=True, methods=["get"], url_path="device-logs/(?P<device_id>[^/.]+)")
    def device_logs(self, request, pk=None, device_id=None):
        after_seq = int(request.query_params.get("after_seq") or 0)
        limit = min(int(request.query_params.get("_limit") or 1000), 1000)
        qs = (
            JobDeviceLog.objects
            .filter(job_device_id=device_id, seq__gt=after_seq)
            .order_by("seq")[:limit]
        )
        return Response(JobDeviceLogSerializer(qs, many=True).data)


class JobDeviceViewSet(PermByActionMixin,ReadOnlyModelViewSet):
    queryset = JobDevice.objects.select_related("job").all()
    serializer_class = JobDeviceSerializer
    permission_classes = [IsAuthenticated]
    permission_classes_by_action = {
        "list":     [IsAuthenticated, HasModelPerm("jobs.view_jobdevice")],
        "retrieve": [IsAuthenticated, HasModelPerm("jobs.view_jobdevice")],
        "logs":     [IsAuthenticated, HasModelPerm("jobs.view_logs")],
    }
    

    @action(detail=True, methods=["get"])
    def logs(self, request, pk=None):
        seq_gt = request.query_params.get("seq__gt")
        qs = JobDeviceLog.objects.filter(job_device_id=pk)
        if seq_gt: qs = qs.filter(seq__gt=int(seq_gt))
        qs = qs.order_by("seq")[: int(request.query_params.get("_limit", 1000))]
        return Response(JobDeviceLogSerializer(qs, many=True).data)
    
    # jobs/views.py
    def partial_update(self, request, pk=None):
        job = self.get_object()
        if request.data.get("status")=="canceled":
            job.status="canceled"; job.save(update_fields=["status"])
            JobDevice.objects.filter(job=job, status__in=["queued","running"]).update(status="canceled")
        return Response(JobSerializer(job).data)

