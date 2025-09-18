from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import Template, TemplateVersion
from .serializers import TemplateSerializer, TemplateVersionSerializer
from jobs.models import Job
from accounts.permissions import HasModelPerm, AnyOf, PermByActionMixin
from rest_framework.permissions import IsAuthenticated
from difflib import unified_diff
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.db import transaction
from django.db.models import Max   # <-- add
from jobs.serializers import JobRunSerializer

class TemplateViewSet(PermByActionMixin, ModelViewSet):
    queryset = Template.objects.all().order_by("-updated_at")
    serializer_class = TemplateSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    permission_classes_by_action = {
        "list":     [IsAuthenticated, HasModelPerm("templates_app.view_template")],
        "retrieve": [IsAuthenticated, HasModelPerm("templates_app.view_template")],
        "create":   [IsAuthenticated, HasModelPerm("templates_app.manage_templates")],
        "partial_update":[IsAuthenticated, HasModelPerm("templates_app.manage_templates")],
        "versions": [IsAuthenticated],  # GET requires view, POST requires manage
        "runs":     [IsAuthenticated, HasModelPerm("templates_app.view_template")],
    }

    @action(detail=True, methods=["get","post"], url_path="versions")
    def versions(self, request, pk=None):
        tpl = self.get_object()
        if request.method == "GET":
            qs = tpl.versions.all()
            return Response(TemplateVersionSerializer(qs, many=True).data)
        if not request.user.has_perm("templates_app.manage_templates"):
          return Response(status=403)
        data = request.data or {}
        next_ver = (tpl.latest_version or 0) + 1
        tv = TemplateVersion.objects.create(
            template=tpl,
            version=next_ver,
            note=data.get("note",""),
            commands_text=data.get("commands_text",""),
            created_by=request.user if request.user.is_authenticated else None,
        )
        tpl.latest_version = next_ver
        tpl.updated_by = request.user if request.user.is_authenticated else None
        tpl.save(update_fields=["latest_version","updated_by","updated_at"])
        return Response(TemplateVersionSerializer(tv).data, status=201)

    @action(detail=True, methods=["get"])
    def runs(self, request, pk=None):
        qs = Job.objects.filter(template_version__template_id=pk)
        

        # map json-server style sorting to DRF
        sort = request.query_params.get("_sort")
        order = request.query_params.get("_order", "desc")
        if sort in {"when","started_at","schedule_at","created_at"}:
            field = {"when":"started_at"}.get(sort, sort)
            if order == "desc":
                field = "-" + field
            qs = qs.order_by(field)
        else:
            qs = qs.order_by("-started_at", "-created_at")

        page = self.paginate_queryset(qs)
        ser = JobRunSerializer(page or qs, many=True)
        return self.get_paginated_response(ser.data) if page is not None else Response(ser.data)

    @action(detail=False, methods=["get"], url_path="diff")
    def diff(self, request):
        # ?left=tid:ver&right=tid:ver
        def get_tv(s):
            tid, ver = map(int, s.split(":"))
            return TemplateVersion.objects.get(template_id=tid, version=ver)
        L = get_tv(request.query_params["left"]); R = get_tv(request.query_params["right"])
        diff = "\n".join(unified_diff(L.commands_text.splitlines(), R.commands_text.splitlines(),
                                    fromfile=f"{L.template.name} v{L.version}",
                                    tofile=f"{R.template.name} v{R.version}", lineterm=""))
        return Response({"left":{"tid":L.template_id,"ver":L.version},
                        "right":{"tid":R.template_id,"ver":R.version},
                        "diff": diff})

    def perform_create(self, serializer):
        u = self.request.user if self.request.user.is_authenticated else None
        serializer.save(created_by=u, updated_by=u)

    def perform_update(self, serializer):
        u = self.request.user if self.request.user.is_authenticated else None
        serializer.save(updated_by=u)

class TemplateVersionViewSet(PermByActionMixin, ModelViewSet):
    queryset = TemplateVersion.objects.all()
    serializer_class = TemplateVersionSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    permission_classes_by_action = {
        "list":     [IsAuthenticated, HasModelPerm("templates_app.view_template")],
        "retrieve": [IsAuthenticated, HasModelPerm("templates_app.view_template")],
        "create":   [IsAuthenticated, HasModelPerm("templates_app.manage_templates")],
        "partial_update":[IsAuthenticated, HasModelPerm("templates_app.manage_templates")],
        "versions": [IsAuthenticated],  # GET requires view, POST requires manage
        "runs":     [IsAuthenticated, HasModelPerm("templates_app.view_template")],
    }

    @transaction.atomic
    def perform_create(self, serializer):
        u = self.request.user if self.request.user.is_authenticated else None
        tpl = serializer.validated_data["template"]
        # lock template row to avoid races
        tpl = Template.objects.select_for_update().get(pk=tpl.pk)
        latest = TemplateVersion.objects.filter(template=tpl).aggregate(Max("version"))["version__max"] or 0
        ver = latest + 1
        obj = serializer.save(version=ver, created_by=u)
        # bump template.latest_version
        tpl.latest_version = ver
        tpl.save(update_fields=["latest_version", "updated_at", "updated_by"])
        return obj