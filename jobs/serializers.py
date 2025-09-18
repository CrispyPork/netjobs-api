from rest_framework import serializers
from .models import Job, JobDevice, JobDeviceLog
from templates_app.models import TemplateVersion
from accounts.serializers import UserBriefSerializer

class JobDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobDevice
        fields = ("id","job","device","hostname","status","step","started_at","finished_at","vars","last_seq","fail_reason")

class JobDeviceLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobDeviceLog
        fields = ("seq","ts","step","stream","line")

class TemplateVersionSlimSerializer(serializers.ModelSerializer):
    template = serializers.SerializerMethodField()
    class Meta:
        model = TemplateVersion
        fields = ("id","version","note","engine","checksum","deprecated","template")
        read_only_fields = fields
    def get_template(self, obj):
        return getattr(obj.template, "id", None)

class JobSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by_user = UserBriefSerializer(source="created_by", read_only=True)

    class Meta:
        model = Job
        fields = (
            "id","name","status","device_count","concurrency","fail_stop",
            "counters","schedule_at","started_at","finished_at","schedule","next_run_at",
            "template_version","created_by","created_at","created_by_user",
            # new read-only stop intent fields
            "stop_requested","stop_reason","stopped_at","stopped_by",
        )
        read_only_fields = (
            "status","device_count","counters","started_at","finished_at",
            "next_run_at","created_by","created_at","created_by_user",
            "stop_requested","stop_reason","stopped_at","stopped_by",
        )

class JobDetailSerializer(JobSerializer):
    template_version = TemplateVersionSlimSerializer(read_only=True)
    class Meta(JobSerializer.Meta):
        fields = JobSerializer.Meta.fields + ("task","template_version",)

class JobRunSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by_user = UserBriefSerializer(source="created_by", read_only=True)
    template_version = TemplateVersionSlimSerializer(read_only=True)

    class Meta:
        model = Job
        fields = ("id","name","status","schedule_at","started_at","finished_at","created_by","created_by_user","template_version")
        read_only_fields = fields

    # Optional: enforce sane inputs on create/update if you use this serializer for POST
    def validate(self, data):
        data.setdefault("fail_stop", 2)
        return data
