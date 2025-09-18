# consumers.py
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone
from .models import Job, JobDevice, JobDeviceLog
from uuid import uuid4

def job_group(job_id: int) -> str: return f"job-{job_id}"
def jd_group(jd_id: int) -> str: return f"jd-{jd_id}"

class JobConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.job_id = int(self.scope["url_route"]["kwargs"]["job_id"])
        ok = await self._can_view_job(self.job_id)
        if not ok:
            await self.close(code=4403); return
        await self.accept()
        await self.send_json({"type":"job.hello","data":{"conn_id":str(uuid4()),"server_time":timezone.now().isoformat()}})
        await self.channel_layer.group_add(job_group(self.job_id), self.channel_name)
        for jd_id in await self._list_job_device_ids(self.job_id):
            await self.channel_layer.group_add(jd_group(jd_id), self.channel_name)
   
    async def disconnect(self, code):
        for name in list(self._groups):
            await self.channel_layer.group_discard(name, self.channel_name)
        self._groups.clear()

    async def receive_json(self, content, **kwargs):
        t = content.get("type")
        if t == "resume":
            after = (content.get("after") or {}).get("devices") or {}
            msgs = await self._replay_after(self.job_id, after)   # await the decorated fn
            for m in msgs:
                await self.send_json(m)
        elif t == "stop":
            await self._mark_stop(self.job_id, who=self.scope["user"].id)
            await self.channel_layer.group_send(job_group(self.job_id), {"type":"push","payload":{"type":"job.event","data":{"name":"user_stop"}}})
        elif t == "ping":
            await self.send_json({"type":"pong","data":{}})
        else:
            await self.send_json({"type":"error","data":{"code":"bad_request","message":"unknown type"}})

    async def push(self, event):
        await self.send_json(event["payload"])

    @database_sync_to_async
    def _can_view_job(self, job_id: int) -> bool:
        try:
            j = Job.objects.only("id","created_by").get(id=job_id)
        except Job.DoesNotExist:
            return False
        u = self.scope["user"]
        return u.is_authenticated and (u.is_superuser or j.created_by_id == u.id)

    @database_sync_to_async
    def _list_job_device_ids(self, job_id: int):
        return list(JobDevice.objects.filter(job_id=job_id).values_list("id", flat=True))

    @database_sync_to_async
    def _replay_after(self, job_id: int, after_map: dict):
        # normalize keys to int
        last_by_jd = {}
        for k, v in (after_map or {}).items():
            try:
                last_by_jd[int(k)] = int(v)
            except Exception:
                continue

        out = []
        q_jds = list(JobDevice.objects.filter(job_id=job_id).only("id").values_list("id", flat=True))
        # simple and clear: per-device fetch ordered by seq
        for jd_id in q_jds:
            last = last_by_jd.get(jd_id, 0)
            for log in JobDeviceLog.objects.filter(job_device_id=jd_id, seq__gt=last).order_by("seq"):
                out.append({
                    "type": "device.log",
                    "data": {
                        "job_device_id": jd_id,
                        "seq": log.seq,
                        "at": log.ts.isoformat(),
                        "stream": log.stream,
                        "line": log.line,
                    },
                })
        return out

    @database_sync_to_async
    def _mark_stop(self, job_id: int, who: int | None):
        return Job.objects.filter(id=job_id).update(stop_requested_by_id=who, stop_requested_at=timezone.now())
