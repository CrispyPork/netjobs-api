from django.conf import settings
from django.db import models
# templates_app/models.py
from django.db import models
from django.conf import settings
import hashlib


class Template(models.Model):
    name = models.CharField(max_length=255, unique=True)
    tags = models.JSONField(default=list, blank=True)
    latest_version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    description = models.TextField(blank=True, default="")

    class Meta:
        permissions = [
            ("use_template", "Can use templates to create jobs"),
            ("manage_templates", "Can create/update templates and versions"),
        ]




class TemplateVersion(models.Model):
    template = models.ForeignKey("Template", on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    note = models.CharField(max_length=500, blank=True)
    commands_text = models.TextField()

    # NEW: describe inputs and provide a quick test set
    vars_schema   = models.JSONField(default=dict, blank=True)   # e.g. {"vlan":{"type":"int","required":true}}
    example_vars  = models.JSONField(default=dict, blank=True)   # e.g. {"vlan": 10, "intf": "Gi1/0/1"}

    # NEW: templating engine + integrity
    engine   = models.CharField(max_length=20, default="simple", choices=[("simple","Simple"), ("jinja2","Jinja2")])
    checksum = models.CharField(max_length=64, blank=True, editable=False)  # SHA256 of commands_text (+engine)

    # lifecycle
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    deprecated = models.BooleanField(default=False)  # optional: allow hiding old versions

    class Meta:
        unique_together = [("template", "version")]
        ordering = ["-version"]
        indexes = [
            models.Index(fields=["template", "-version"]),
        ]

    def save(self, *a, **kw):
        h = hashlib.sha256()
        h.update((self.engine or "").encode())
        h.update(b"\n")
        h.update((self.commands_text or "").encode())
        self.checksum = h.hexdigest()
        super().save(*a, **kw)

