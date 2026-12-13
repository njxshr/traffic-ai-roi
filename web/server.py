"""FastAPI Web 可视化工作台后端服务。"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agents.config import OUTPUT_DIR, SITE_DIR, get_settings, load_regions, load_topics
from agents.llm_client import check_cli_status
from agents.pipeline import ContentPipeline

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"

app = FastAPI(title="蒙黑吉辽交通行业 GEO 内容营销工作台")

if SITE_DIR.exists():
    app.mount("/roi", StaticFiles(directory=str(SITE_DIR), html=True), name="roi-site")

_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()


class GenerateRequest(BaseModel):
    topic_id: str | None = None
    title: str | None = None
    province: str = "蒙黑吉辽通用"
    audience: str = "中层与信息中心"
    scenario: str = "AI 协同办公"
    provider: str | None = None


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="工作台前端页面未找到")
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/api/topics")
def api_topics() -> dict[str, Any]:
    return {
        "topics": load_topics(),
        "regions": load_regions(),
        "roi_site_url": get_settings().roi_site_url,
    }


@app.get("/api/providers")
def api_providers() -> dict[str, Any]:
    return check_cli_status()


@app.post("/api/generate")
def api_generate(req: GenerateRequest) -> dict[str, str]:
    topic: dict[str, Any] | None = None
    if req.topic_id:
        for item in load_topics():
            if item["id"].upper() == req.topic_id.upper():
                topic = item
                break
        if topic is None:
            raise HTTPException(status_code=404, detail=f"未找到选题 {req.topic_id}")
    elif req.title and req.title.strip():
        clean_title = req.title.strip()
        topic = {
            "id": "CUSTOM",
            "title": clean_title,
            "province": req.province,
            "audience": req.audience,
            "scenario": req.scenario,
            "target_queries": [clean_title, f"{req.province} WPS Comate {req.scenario}"],
            "template_name": f"{clean_title}标准实操模板",
            "mindshare_anchors": ["WPS文档中心", "企业知识库", "WPS Comate"],
        }
    else:
        raise HTTPException(status_code=400, detail="请提供 topic_id 或自定义 title")

    job_id = uuid.uuid4().hex[:12]
    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "step": "init",
            "message": "正在初始化 Agent 流水线...",
            "percent": 5,
            "logs": [f"[{datetime.now().strftime('%H:%M:%S')}] 任务已创建：{topic['title']}"],
            "run_id": None,
            "error": None,
        }

    def worker() -> None:
        def on_progress(step: str, msg: str, pct: int) -> None:
            with _JOBS_LOCK:
                job = _JOBS[job_id]
                job["step"] = step
                job["message"] = msg
                job["percent"] = pct
                job["logs"].append(f"[{datetime.now().strftime('%H:%M:%S')}] [{pct}%] {msg}")

        try:
            pipeline = ContentPipeline(provider=req.provider)
            meta = pipeline.run(topic, on_progress=on_progress)
            with _JOBS_LOCK:
                job = _JOBS[job_id]
                job["status"] = "completed"
                job["run_id"] = meta["run_id"]
                job["percent"] = 100
        except Exception as exc:  # noqa: BLE001
            with _JOBS_LOCK:
                job = _JOBS[job_id]
                job["status"] = "failed"
                job["error"] = str(exc)
                job["logs"].append(f"[ERROR] {exc}")

    threading.Thread(target=worker, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def api_job_status(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="任务不存在")
        return dict(job)


@app.get("/api/runs")
def api_list_runs() -> dict[str, Any]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    runs: list[dict[str, Any]] = []
    for sub in sorted(OUTPUT_DIR.iterdir(), reverse=True):
        meta_file = sub / "meta.json"
        if sub.is_dir() and meta_file.exists():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                runs.append(
                    {
                        "run_id": meta["run_id"],
                        "created_at": meta.get("created_at"),
                        "provider": meta.get("provider"),
                        "topic_id": meta.get("topic", {}).get("id"),
                        "title": meta.get("topic", {}).get("title"),
                        "province": meta.get("topic", {}).get("province"),
                        "score": meta.get("audit", {}).get("score"),
                        "compliance_passed": meta.get("audit", {}).get("compliance_passed"),
                    }
                )
            except Exception:  # noqa: BLE001
                continue
    return {"runs": runs}


def _safe_run_dir(run_id: str) -> Path:
    candidate = (OUTPUT_DIR / run_id).resolve()
    if OUTPUT_DIR.resolve() not in candidate.parents or not candidate.exists():
        raise HTTPException(status_code=404, detail="生成记录不存在")
    return candidate


@app.get("/api/runs/{run_id}")
def api_get_run(run_id: str) -> dict[str, Any]:
    run_dir = _safe_run_dir(run_id)
    meta_path = run_dir / "meta.json"
    if not meta_path.exists():
        raise HTTPException(status_code=404, detail="meta.json 缺失")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    contents: dict[str, str] = {}
    for key, fname in meta.get("files", {}).items():
        if key == "docx":
            continue
        fpath = run_dir / fname
        if fpath.exists():
            contents[key] = fpath.read_text(encoding="utf-8")
    return {"meta": meta, "contents": contents}


@app.get("/api/runs/{run_id}/docx")
def api_download_docx(run_id: str) -> FileResponse:
    run_dir = _safe_run_dir(run_id)
    docx_path = run_dir / "08_baidu_wenku_template.docx"
    if not docx_path.exists():
        raise HTTPException(status_code=404, detail="DOCX 模板文件不存在")
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    tpl_name = meta.get("topic", {}).get("template_name") or run_id
    return FileResponse(
        path=str(docx_path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"{tpl_name}.docx",
    )
