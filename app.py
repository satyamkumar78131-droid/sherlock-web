"""Sherlock web — username se social media accounts dhoondo (phone pe).

Original tool: sherlock-project/sherlock (MIT, 120k+ stars).
Ye wrapper usi library ko FastAPI ke peeche chalata hai:
  username daalo -> 400+ sites pe check -> mile hue accounts ki list.

NSFW sites hamesha bahar rakhi jati hain. Koi data save nahi hota,
koi login nahi, sirf public profile URLs check hoti hain.
"""

import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data.json")

with open(DATA_FILE, "r", encoding="utf-8") as f:
    _raw = json.load(f)
_raw.pop("$schema", None)
# NSFW sites kabhi check nahi hongi.
SITE_DATA = {k: v for k, v in _raw.items() if not v.get("isNSFW")}
TOTAL_SITES = len(SITE_DATA)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,32}$")

app = FastAPI(title="Sherlock Web")

JOBS = {}
JOBS_LOCK = threading.Lock()
MAX_JOBS = 20


class SearchRequest(BaseModel):
    username: str = ""



def _read_progress(prog_file):
    try:
        with open(prog_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _run_scan(job_id, username):
    job = JOBS[job_id]
    errors = []
    # Scan 4 hisso me, har hissa ALAG process me (scan_chunk.py):
    # ek hi process me memory ~100MB per chunk badhti hai aur wapas
    # kam nahi hoti — 462 sites pe peak ~500MB, Render 512MB plan
    # OOM kill kar deta tha. Alag process khatam hote hi OS memory
    # wapas le leta hai; server hamesha ~100MB pe rehta hai.
    items = list(SITE_DATA.items())
    n = 4
    chunk = (len(items) + n - 1) // n
    base_checked = 0
    tmp_files = []
    try:
        for i in range(n):
            part = dict(items[i * chunk:(i + 1) * chunk])
            if not part:
                continue
            chunk_file = f"/tmp/sherlock-{job_id}-{i}.json"
            out_file = f"/tmp/sherlock-{job_id}-{i}.jsonl"
            prog_file = f"/tmp/sherlock-{job_id}-{i}.prog"
            tmp_files += [chunk_file, out_file, prog_file]
            with open(chunk_file, "w", encoding="utf-8") as f:
                json.dump(part, f)
            for f in (out_file, prog_file):
                try:
                    os.remove(f)
                except FileNotFoundError:
                    pass
            try:
                p = subprocess.Popen(
                    [sys.executable, os.path.join(BASE_DIR, "scan_chunk.py"),
                     username, chunk_file, out_file, prog_file],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                deadline = time.time() + 240
                while p.poll() is None:
                    prog = _read_progress(prog_file)
                    if prog:
                        with JOBS_LOCK:
                            job["checked"] = base_checked + prog["checked"]
                    if time.time() > deadline:
                        p.kill()
                        errors.append(f"chunk {i} timeout")
                        break
                    time.sleep(1)
                if p.returncode not in (0, None):
                    errors.append(f"chunk {i} exit {p.returncode}")
                try:
                    with open(out_file, "r", encoding="utf-8") as f:
                        for line in f:
                            with JOBS_LOCK:
                                job["found"].append(json.loads(line))
                except FileNotFoundError:
                    pass
                prog = _read_progress(prog_file)
                done_in_chunk = prog["checked"] if prog else 0
                base_checked += done_in_chunk
                with JOBS_LOCK:
                    job["checked"] = base_checked
            except Exception as e:
                errors.append(str(e)[:100])
    finally:
        for f in tmp_files:
            try:
                os.remove(f)
            except FileNotFoundError:
                pass
    with JOBS_LOCK:
        job["status"] = "done" if job["checked"] >= TOTAL_SITES else "error"
        if errors:
            job["error"] = "; ".join(errors)[:200]
        job["finished"] = time.time()


@app.get("/health")
def health():
    return {"status": "healthy", "sites": TOTAL_SITES}


@app.post("/api/search")
def search(req: SearchRequest):
    username = (req.username or "").strip()
    if not USERNAME_RE.match(username):
        return JSONResponse(
            status_code=400,
            content={"detail": "Username galat hai — sirf A-Z, 0-9, _, . , - (max 32)."},
        )
    with JOBS_LOCK:
        if len(JOBS) >= MAX_JOBS:
            old = sorted(JOBS.values(), key=lambda j: j.get("created", 0))
            for j in old[: len(JOBS) - MAX_JOBS + 1]:
                JOBS.pop(j["job_id"], None)
        job_id = uuid.uuid4().hex[:12]
        JOBS[job_id] = {
            "job_id": job_id,
            "username": username,
            "status": "running",
            "checked": 0,
            "total": TOTAL_SITES,
            "found": [],
            "error": "",
            "created": time.time(),
        }
    threading.Thread(target=_run_scan, args=(job_id, username), daemon=True).start()
    return {"job_id": job_id, "total": TOTAL_SITES}


@app.get("/api/job/{job_id}")
def job_status(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            return JSONResponse(status_code=404, content={"detail": "Job nahi mila."})
        return {
            "job_id": job["job_id"],
            "username": job["username"],
            "status": job["status"],
            "checked": job["checked"],
            "total": job["total"],
            "found": list(job["found"]),
            "error": job["error"],
        }


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sherlock — Username Search</title>
<style>
body{font-family:system-ui,sans-serif;background:#0f1115;color:#eee;margin:0;padding:20px}
h1{font-size:22px;margin:0 0 4px} p{color:#aaa;margin:0 0 16px;font-size:14px}
.row{display:flex;gap:8px} input{flex:1;padding:12px;border-radius:10px;border:1px solid #333;background:#1a1d24;color:#fff;font-size:16px}
button{padding:12px 18px;border-radius:10px;border:0;background:#2f81f7;color:#fff;font-size:16px}
button:disabled{opacity:.5}
#status{margin:14px 0;color:#9ecbff;font-size:14px}
.card{background:#1a1d24;border:1px solid #2a2e38;border-radius:10px;padding:12px;margin:8px 0}
.card a{color:#7db3ff;text-decoration:none;font-size:16px;word-break:break-all}
.card small{color:#888;display:block;margin-top:2px}
.bar{height:8px;background:#222;border-radius:4px;overflow:hidden;margin-top:8px}
.bar i{display:block;height:100%;background:#2f81f7;width:0%}
.muted{color:#888;font-size:13px;margin-top:16px}
</style></head><body>
<h1>🔍 Sherlock</h1>
<p>Username daalo — <span id="sites">…</span> sites pe check hoga, kahan account hai.</p>
<div class="row">
<input id="u" placeholder="username — jaise satya" maxlength="32" autocomplete="off">
<button id="go" onclick="go()">Search</button>
</div>
<div id="status"></div>
<div class="bar" id="barwrap" style="display:none"><i id="bar"></i></div>
<div id="out"></div>
<p class="muted">Sirf public profiles check hote hain. Apna username ya permission wala username hi dhoondo. Kuch results galat bhi ho sakte hain — link khol ke khud check karo.</p>
<script>
let timer=null;
async function go(){
  const u=document.getElementById('u').value.trim();
  if(!u) return;
  document.getElementById('go').disabled=true;
  document.getElementById('out').innerHTML='';
  document.getElementById('barwrap').style.display='block';
  const r=await fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u})});
  const d=await r.json();
  if(!r.ok){ document.getElementById('status').textContent=d.detail||'Error'; document.getElementById('go').disabled=false; return; }
  const id=d.job_id;
  if(timer) clearInterval(timer);
  let fails=0;
  timer=setInterval(async ()=>{
    let res,j;
    try{ res=await fetch('/api/job/'+id); j=await res.json(); }
    catch(e){ fails++; if(fails>=3){ clearInterval(timer); document.getElementById('status').textContent='Server restart ho gaya — dobara Search dabao.'; document.getElementById('go').disabled=false; } return; }
    if(!res.ok){ fails++; if(fails>=3){ clearInterval(timer); document.getElementById('status').textContent='Server restart ho gaya — dobara Search dabao.'; document.getElementById('go').disabled=false; } return; }
    fails=0;
    document.getElementById('bar').style.width=Math.round(j.checked/j.total*100)+'%';
    document.getElementById('status').textContent=
      j.status==='running' ? `Check ho raha hai… ${j.checked}/${j.total} sites` :
      j.status==='done' ? `Ho gaya — ${j.found.length} accounts mile (${j.checked} sites checked)` :
      ('Error: '+(j.error||'fail'));
    document.getElementById('out').innerHTML=j.found.map(f=>
      `<div class="card"><a href="${f.url}" target="_blank" rel="noopener">${f.site} ↗</a></div>`).join('')
      || (j.status==='done' ? '<p class="muted">Kahin account nahi mila.</p>' : '');
    if(j.status!=='running'){ clearInterval(timer); document.getElementById('go').disabled=false; }
  },1500);
}
fetch('/health').then(r=>r.json()).then(d=>{document.getElementById('sites').textContent=d.sites;});
</script></body></html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE
