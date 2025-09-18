from django.contrib import admin
from .models import Job, JobDevice, JobDeviceLog
admin.site.register(Job)
admin.site.register(JobDevice)
admin.site.register(JobDeviceLog)
