def test_viewer_cannot_create_template(db, viewer_api):
    r = viewer_api.post("/api/templates", {"name": "NewTpl"}, format="json")
    assert r.status_code in (401, 403)

def test_viewer_cannot_create_job(db, viewer_api):
    payload = {
        "name": "X",
        "concurrency": 1,
        "fail_stop": 1,
        "task": {"kind": "ssh", "timeout_sec": 60, "vars": {}, "commands": ["show ver"]},
        "devices": [{"hostname": "h1"}],
    }
    r = viewer_api.post("/api/jobs", payload, format="json")
    assert r.status_code in (401, 403)

def test_viewer_cannot_read_logs_without_perm(db, viewer_api):
    # no special setup; just hit endpoint
    r = viewer_api.get("/api/jobDevices/1/logs")
    assert r.status_code in (401, 403)
