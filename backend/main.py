"""FastAPI server for the local-first BioAcoustic Studio MVP."""

from __future__ import annotations

import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ai_loop import run_ai_chat, run_ai_iteration
from drive_sync import DriveContextStore
from dsp_pipeline import analyze_bioacoustic_file, result_to_dict

app = FastAPI(title="BioAcoustic AI Studio API", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = DriveContextStore()
FRONTEND_HTML = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


class IterateRequest(BaseModel):
    dsp_result: Dict[str, Any]
    qa_history: List[Dict[str, str]] = []
    save_session: bool = False


class ChatRequest(BaseModel):
    dsp_result: Optional[Dict[str, Any]] = None
    qa_history: List[Dict[str, str]] = []
    message: str


@app.get("/api/health")
def health() -> Dict[str, Any]:
    engine = "gemini" if os.getenv("GEMINI_API_KEY") else ("openai" if os.getenv("OPENAI_API_KEY") else "offline-rules")
    return {"status": "ok", "service": "bioacoustic-studio", "version": "1.1.0", "ai_engine": engine}


@app.get("/api/context")
def get_context() -> Dict[str, Any]:
    return store.load()


@app.put("/api/context")
def update_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    return store.save(payload)


@app.post("/api/analyze")
async def analyze_audio(
    file: UploadFile = File(...),
    mode: str = Form("heart"),
    notch_hz: float = Form(50.0),
    custom_lo_hz: Optional[float] = Form(None),
    custom_hi_hz: Optional[float] = Form(None),
) -> Dict[str, Any]:
    suffix = os.path.splitext(file.filename or "clip.wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        ctx = store.load()
        baseline_hr = ctx.get("baseline", {}).get("resting_hr_bpm")
        custom_band = (
            (custom_lo_hz, custom_hi_hz)
            if (mode == "custom" and custom_lo_hz is not None and custom_hi_hz is not None)
            else None
        )
        res = analyze_bioacoustic_file(
            tmp_path,
            mode=mode,
            custom_band=custom_band,
            notch_hz=notch_hz if notch_hz >= 15 else None,
            baseline_hr_bpm=baseline_hr,
        )
        return result_to_dict(res)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/api/ai/iterate")
def ai_iterate(req: IterateRequest) -> Dict[str, Any]:
    ctx = store.load()
    decision = run_ai_iteration(req.dsp_result, ctx, req.qa_history)

    if req.save_session and decision.get("outcome"):
        session_entry = {
            "session_id": f"sess_{uuid.uuid4().hex[:10]}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mode": req.dsp_result.get("mode", "heart"),
            "audio_drive_file_id": None,
            "quality_gate": req.dsp_result.get("quality_gate", {}),
            "dsp_metrics": {
                "duration_sec": req.dsp_result.get("duration_sec"),
                "sample_rate_hz": req.dsp_result.get("sample_rate_hz"),
                "estimated_bpm": req.dsp_result.get("estimated_bpm"),
                "beat_regularity_cv": req.dsp_result.get("beat_regularity_cv"),
                "estimated_rr_rpm": req.dsp_result.get("estimated_rr_rpm"),
                "wheeze_band_ratio": req.dsp_result.get("wheeze_band_ratio"),
                "crackle_band_ratio": req.dsp_result.get("crackle_band_ratio"),
                "baseline_hr_delta_bpm": req.dsp_result.get("baseline_hr_delta_bpm"),
            },
            "qa_history": req.qa_history,
            "outcome": decision["outcome"],
        }
        ctx.setdefault("sessions", []).append(session_entry)
        sync_status = store.save(ctx)
        decision["sync_status"] = sync_status

    return decision


@app.post("/api/ai/chat")
def ai_chat(req: ChatRequest) -> Dict[str, Any]:
    ctx = store.load()
    return run_ai_chat(req.dsp_result, ctx, req.qa_history, req.message)


@app.get("/")
def serve_frontend() -> FileResponse:
    if not FRONTEND_HTML.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(FRONTEND_HTML))
