# templates/serializers.py
from rest_framework import serializers
from .models import Template, TemplateVersion
from accounts.serializers import UserBriefSerializer

    
# templates_app/views.py
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from .models import Template
from jobs.models import Job
from rest_framework import serializers


class TemplateSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    updated_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by_user = UserBriefSerializer(source="created_by", read_only=True)
    updated_by_user = UserBriefSerializer(source="updated_by", read_only=True)


    class Meta:
        model = Template
        fields = ("id","name","description","latest_version",
                  "created_at","updated_at","created_by","updated_by","created_by_user","updated_by_user")
        read_only_fields = ("latest_version","created_at","updated_at","created_by","updated_by")

    def validate_name(self, v):
        if not str(v).strip():
            raise serializers.ValidationError("Template name is required.")
        return v

class TemplateVersionSerializer(serializers.ModelSerializer):
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    updated_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by_user = UserBriefSerializer(source="created_by", read_only=True)
    updated_by_user = UserBriefSerializer(source="updated_by", read_only=True)


    class Meta:
        model = TemplateVersion
        fields = ("id","template","version","note","engine","commands_text",
                  "vars_schema","example_vars","checksum","deprecated",
                  "created_at","created_by","created_by_user","updated_by","updated_by_user")
        read_only_fields = ("version","checksum","created_at","created_by")

    def validate_commands_text(self, v):
        if not str(v).strip():
            raise serializers.ValidationError("Commands text is required.")
        return v


