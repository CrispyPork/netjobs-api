from templates_app.models import Template, TemplateVersion

def test_template_version_create_increments_latest(db, admin_api):
    t = Template.objects.create(name="Backup Config", latest_version=1)
    TemplateVersion.objects.create(template=t, version=1, commands_text="show ver")

    r = admin_api.post(f"/api/templates/{t.id}/versions", {"note": "v2", "commands_text": "show run"}, format="json")
    assert r.status_code == 201, r.content
    t.refresh_from_db()
    assert t.latest_version == 2
    v2 = TemplateVersion.objects.get(template=t, version=2)
    assert v2.commands_text == "show run"

def test_diff_returns_hunks(db, admin_api):
    t = Template.objects.create(name="ACL Push", latest_version=2)
    TemplateVersion.objects.create(template=t, version=1, commands_text="conf t\naccess-list 1 permit 10.0.0.0/8\nend\n")
    TemplateVersion.objects.create(template=t, version=2, commands_text="conf t\naccess-list 1 permit 10.0.0.0/8\naccess-list 1 deny any\nend\n")

    r = admin_api.get(f"/api/templates/diff?left={t.id}:1&right={t.id}:2")
    assert r.status_code == 200, r.content
    diff = r.json()["diff"]
    assert "ACL Push v1" in diff
    assert "ACL Push v2" in diff
    assert "+access-list 1 deny any" in diff
