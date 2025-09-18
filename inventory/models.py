from django.db import models

class Device(models.Model):
    hostname = models.CharField(max_length=255, unique=True)
    ip = models.GenericIPAddressField()
    platform = models.CharField(max_length=64, blank=True)
    site = models.CharField(max_length=128, blank=True)
    tags = models.JSONField(default=list, blank=True)  # list[str]
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.hostname
