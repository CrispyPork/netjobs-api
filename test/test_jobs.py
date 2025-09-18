from django.utils import timezone
from jobs.models import Job, JobDevice, JobDeviceLog
from inventory.models import Device

def test_create_job_creates_jobdevices(db, operator_api):
    # seed inventory (not strictly required for mock)
    Device.objects.get_or_create(hostname="sw-core-1", defaults={"ip":"10.0.0.11"})
    Device.objects.get_or_create(hostname="sw-edge-2", defaults={"ip":"10.0.0.22"})

    payload = {
        "name": "Backup",
        "concurrency": 2,
        "fail_stop": 1,
        "schedule_at": None,
        "task": {"kind": "ssh", "timeout_sec": 60, "vars": {"username": "net"}, "commands": ["show ver"]},
        "devices": [{"hostname": "sw-core-1", "vars": {"vlan": "10"}}, {"hostname": "sw-edge-2"}],
        "template_version_id": None,
    }
    r = operator_api.post("/api/jobs", payload, format="json")
    assert r.status_code == 201, r.content
    job_id = r.data["id"]
    job = Job.objects.get(id=job_id)
    assert job.device_count == 2
    assert JobDevice.objects.filter(job=job).count() == 2

def test_logs_pagination(db, operator_api):
    # make a job/device/logs
    j = Job.objects.create(name="T", status="queued")
    jd = JobDevice.objects.create(job=j, hostname="sw-core-1", status="running")
    now = timezone.now()
    for i in range(1, 6):  # seq 1..5
        JobDeviceLog.objects.create(job_device=jd, seq=i, ts=now, step="run", stream="stdout", line=f"L{i}")

    # ask for >2, limit 2 => seq 3,4
    r = operator_api.get(f"/api/jobDevices/{jd.id}/logs?seq__gt=2&_limit=2")
    assert r.status_code == 200
    data = r.json()
    assert [row["seq"] for row in data] == [3, 4]
    # next page
    r2 = operator_api.get(f"/api/jobDevices/{jd.id}/logs?seq__gt=4&_limit=2")
    assert [row["seq"] for row in r2.json()] == [5]
