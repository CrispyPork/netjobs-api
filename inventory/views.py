from rest_framework.viewsets import ModelViewSet
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from .models import Device
from .serializers import DeviceSerializer

class DeviceViewSet(ModelViewSet):
    queryset = Device.objects.all().order_by("id")
    serializer_class = DeviceSerializer
    permission_classes = [AllowAny]  # dev

    @action(detail=False, methods=["post"], url_path="import")
    def import_csv(self, request):
        text = request.body.decode() or request.data.get("data","")
        lines = [l for l in text.strip().splitlines() if l.strip()]
        if not lines: return Response({"devices": [], "errors": ["empty"]})
        headers = [h.strip().lower() for h in lines[0].split(",")]
        out, errs = [], []
        for i, line in enumerate(lines[1:], start=2):
            cells = [c.strip() for c in line.split(",")]
            row = dict(zip(headers, cells))
            if not row.get("hostname") or not row.get("ip"):
                errs.append(f"line {i}: missing hostname/ip"); continue
            out.append({"hostname": row["hostname"], "ip": row["ip"], "platform": row.get("platform",""), "site": row.get("site","")})
        return Response({"devices": out, "errors": errs})
