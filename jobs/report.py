# jobs/report.py
from django.utils import timezone
from django.utils.html import escape
from datetime import timedelta
from .models import Job, JobDevice

def _fmt_dt(dt):
    if not dt: return "-"
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M:%S %Z")

def _fmt_dur(start, end):
    if not start or not end: return "-"
    sec = int((end - start).total_seconds())
    return str(timedelta(seconds=sec))

def build_job_report(job_id: int, fmt: str = "html"):
    job = (Job.objects
           .select_related("template_version")
           .prefetch_related("devices")
           .get(id=job_id))
    cmds = (job.task or {}).get("commands", []) or []
    devices = list(JobDevice.objects.filter(job=job).order_by("hostname","id"))

    if fmt == "md":
        lines = []
        lines.append(f"# Job Report: {escape(job.name)}")
        lines.append(f"- Status: **{job.status}**")
        lines.append(f"- Started: {_fmt_dt(job.started_at)}")
        lines.append(f"- Finished: {_fmt_dt(job.finished_at)}")
        lines.append(f"- Concurrency: {job.concurrency}  Fail-stop: {job.fail_stop}")
        if cmds:
            lines.append("\n## Commands")
            for c in cmds: lines.append(f"- `{c}`")
        lines.append("\n## Devices")
        for d in devices:
            lines.append(f"\n### {escape(d.hostname or str(d.device_id) or 'unknown')}")
            lines.append(f"- Result: **{d.status}**")
            lines.append(f"- Started: {_fmt_dt(d.started_at)}")
            lines.append(f"- Finished: {_fmt_dt(d.finished_at)}")
            lines.append(f"- Duration: {_fmt_dur(d.started_at, d.finished_at)}")
        text = "\n".join(lines)
        return text.encode(), "text/markdown; charset=utf-8", f"job-{job.id}-report.md"

    # default HTML
    def h(s): return escape(s) if isinstance(s, str) else s
    rows = []
    for d in devices:
        rows.append(f"""
<section style="border:1px solid #e5e7eb;border-radius:12px;padding:14px;margin:12px 0;">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <div style="font-weight:600;font-size:16px;">{h(d.hostname or d.device_id or 'unknown')}</div>
    <div style="padding:2px 8px;border-radius:9999px;background:{'#dcfce7' if d.status=='completed' else '#fee2e2'};font-size:12px;">
      {h('success' if d.status=='completed' else d.status)}
    </div>
  </div>
  <div style="margin-top:8px;color:#374151;font-size:13px;line-height:1.6;">
    <div><b>Started:</b> {_fmt_dt(d.started_at)}</div>
    <div><b>Finished:</b> {_fmt_dt(d.finished_at)}</div>
    <div><b>Duration:</b> {_fmt_dur(d.started_at, d.finished_at)}</div>
  </div>
</section>
""")
    cmds_html = ""
    if cmds:
        li = "".join(f"<li><code>{h(c)}</code></li>" for c in cmds)
        cmds_html = f"<h2>Commands</h2><ul>{li}</ul>"

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Job {h(job.id)} Report</title></head>
<body style="font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial;">
  <header style="border-bottom:1px solid #e5e7eb;padding:10px 0;margin-bottom:12px;">
    <h1 style="margin:0;">Job Report: {h(job.name)} (#{job.id})</h1>
    <div style="color:#374151;font-size:14px;">
      <b>Status:</b> {h(job.status)} |
      <b>Started:</b> {_fmt_dt(job.started_at)} |
      <b>Finished:</b> {_fmt_dt(job.finished_at)} |
      <b>Concurrency:</b> {job.concurrency} |
      <b>Fail-stop:</b> {job.fail_stop}
    </div>
  </header>
  {cmds_html}
  <h2>Devices</h2>
  {''.join(rows)}
  <footer style="color:#6b7280;font-size:12px;margin-top:24px;">Generated at {_fmt_dt(timezone.now())}</footer>
</body></html>"""
    return html.encode(), "text/html; charset=utf-8", f"job-{job.id}-report.html"
