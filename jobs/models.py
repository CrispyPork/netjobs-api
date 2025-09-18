from django.conf import settings
from django.db import models
from templates_app.models import TemplateVersion
from inventory.models import Device

def default_counters():
    return {"queued": 0, "running": 0, "success": 0, "failed": 0, "canceled": 0}

class Job(models.Model):
    STATUS = (("queued","queued"),("running","running"),("completed","completed"),("failed","failed"),("canceled","canceled"))
    name = models.CharField(max_length=255)
    status = models.CharField(max_length=16, choices=STATUS, default="queued")
    device_count = models.PositiveIntegerField(default=0)
    concurrency = models.PositiveIntegerField(default=1)
    fail_stop = models.PositiveIntegerField(default=2)  # default=2 as agreed
    counters = models.JSONField(default=default_counters, blank=True)
    schedule_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    task = models.JSONField(default=dict, blank=True)  # {kind, timeout_sec, vars, commands}
    template_version = models.ForeignKey(TemplateVersion, null=True, blank=True, on_delete=models.SET_NULL, related_name="jobs")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    schedule = models.JSONField(default=dict, blank=True)      # {"mode":"once|weekly|monthly", ...}
    next_run_at = models.DateTimeField(null=True, blank=True)

    # stop intent (durable)
    stop_requested = models.BooleanField(default=False)
    stop_reason = models.CharField(max_length=16, blank=True)  # "", "user", "fail_stop"
    stopped_at = models.DateTimeField(null=True, blank=True)
    stopped_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="stopped_jobs")

    class Meta:
        permissions = [
            ("run_job", "Can run jobs"),
            ("cancel_job", "Can cancel jobs"),
            ("view_logs", "Can view job logs"),
            ("export_job", "Can export job output"),
        ]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["next_run_at"]),
        ]

class JobDevice(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="devices")
    device = models.ForeignKey(Device, null=True, blank=True, on_delete=models.SET_NULL)
    hostname = models.CharField(max_length=255)
    status = models.CharField(max_length=16, choices=Job.STATUS, default="queued")
    step = models.CharField(max_length=64, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    vars = models.JSONField(default=dict, blank=True)
    last_seq = models.BigIntegerField(default=0)
    fail_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["job", "status"]),
            models.Index(fields=["hostname"]),
        ]

class JobDeviceLog(models.Model):
    STREAM = (("stdout","stdout"),("stderr","stderr"))
    job_device = models.ForeignKey(JobDevice, on_delete=models.CASCADE, related_name="logs")
    seq = models.BigIntegerField()
    ts = models.DateTimeField()
    step = models.CharField(max_length=64, blank=True)
    stream = models.CharField(max_length=8, choices=STREAM, default="stdout")
    line = models.TextField()

    class Meta:
        unique_together = [("job_device","seq")]
        indexes = [
            models.Index(fields=["job_device","seq"]),
            models.Index(fields=["ts"]),
        ]
