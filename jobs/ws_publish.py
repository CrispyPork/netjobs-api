from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

_layer = None
def layer():
    global _layer
    if _layer is None:
        _layer = get_channel_layer()
    return _layer

def send_job(job_id: int, payload: dict):
    async_to_sync(layer().group_send)(f"job-{job_id}", {"type":"push","payload":payload})

def send_jd(jd_id: int, payload: dict):
    async_to_sync(layer().group_send)(f"jd-{jd_id}", {"type":"push","payload":payload})
