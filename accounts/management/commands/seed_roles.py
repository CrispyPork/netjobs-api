from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission

ROLE_PERMS = {
  "viewer": [
    "jobs.view_job","jobs.view_jobdevice","jobs.view_jobdevicelog",
    "templates_app.view_template","templates_app.view_templateversion",
    "inventory.view_device",
  ],
  "operator": [
    # viewer +
    "jobs.view_job","jobs.view_jobdevice","jobs.view_jobdevicelog",
    "templates_app.view_template","templates_app.view_templateversion",
    "inventory.view_device",
    "jobs.add_job","jobs.run_job","jobs.view_logs","jobs.export_job",
    "templates_app.use_template",
  ],
  "admin": ["*"],  # all perms
}

class Command(BaseCommand):
    def handle(self, *_args, **_kw):
        for role, codes in ROLE_PERMS.items():
            g, _ = Group.objects.get_or_create(name=role)
            if codes == ["*"]:
                perms = Permission.objects.all()
            else:
                perms = Permission.objects.filter(codename__in=[c.split(".")[-1] for c in codes])
            g.permissions.set(perms); g.save()
        self.stdout.write("roles seeded")
