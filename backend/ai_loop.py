"""Iterative AI deep-analysis reasoning loop for acoustic bio-signals.

Combines deterministic DSP metrics, Signal Quality Gate verdicts, and Google Drive
patient context into a bounded Q&A loop until one of four grounded outcomes is reached:
- Within Baseline
- Re-record Needed
- Track & Monitor
- Seek Clinical Evaluation

Supports:
1. Native Google Gemini REST API (GEMINI_API_KEY)
2. OpenAI-compatible API (OPENAI_API_KEY / LLM_BASE_URL)
3. Deterministic offline clinical-safety fallback (no key required)
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any, Dict, List, Optional

VALID_OUTCOMES = {
    "Within Baseline",
    "Re-record Needed",
    "Track & Monitor",
    "Seek Clinical Evaluation",
}

SYSTEM_PROMPT = """You are a non-diagnostic acoustic bio-signal screening assistant.
Rules:
1. Never diagnose diseases or fabricate acoustic findings not present in the DSP JSON.
2. If quality_gate.passed is false, immediately return status="Re-record Needed" with exact re-recording steps.
3. Compare DSP metrics against patient baseline (resting_hr_bpm, resting_rr_rpm, active_context).
4. If information is ambiguous and qa_history has fewer than 3 answers, ask 3-5 concise, high-signal follow-up questions with selectable options.
5. Once enough context exists (or red flags are reported), emit a final outcome with status in:
   ["Within Baseline", "Re-record Needed", "Track & Monitor", "Seek Clinical Evaluation"],
   confidence (0.0-1.0), summary, and concrete next_steps.
Return strictly valid JSON with keys:
{
  "needs_more_info": bool,
  "questions": [{"id": str, "question": str, "options": [str], "allow_custom": true}],
  "outcome": null | {"status": str, "confidence": float, "summary": str, "next_steps": [str]}
}"""

CHAT_SYSTEM_PROMPT = """You are a calm, concise, non-diagnostic acoustic bio-signal screening assistant.
Answer the user's follow-up question using ONLY the provided DSP metrics, patient context, and Q&A history.
Never diagnose diseases or invent numbers not in the data. If active red flags (chest pain, fainting, severe shortness of breath) are mentioned, advise prompt clinical evaluation."""


def deterministic_fallback_iterate(
    dsp: Dict[str, Any],
    context: Dict[str, Any],
    qa_history: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Offline rule-based state machine so the app works without an external LLM key."""
    qg = dsp.get("quality_gate", {})
    if not qg.get("passed", False):
        return {
            "engine": "offline-rules",
            "needs_more_info": False,
            "questions": [],
            "outcome": {
                "status": "Re-record Needed",
                "confidence": 0.95,
                "summary": "Signal quality gate blocked analysis: " + "; ".join(qg.get("reasons", [])),
                "next_steps": qg.get("rerecord_tips", [])
                or ["Move to a quiet room and press the microphone steadily against skin."],
            },
        }

    bpm = dsp.get("estimated_bpm")
    rr = dsp.get("estimated_rr_rpm")
    beat_cv = dsp.get("beat_regularity_cv")
    baseline_hr = context.get("baseline", {}).get("resting_hr_bpm", 70)
    hr_delta = (bpm - baseline_hr) if (bpm is not None and baseline_hr is not None) else None

    joined_answers = " ".join((item.get("answer", "") for item in qa_history)).lower()
    red_flags = ["chest pain", "pressure", "faint", "shortness of breath", "short of breath", "dizzy", "severe"]
    if any(flag in joined_answers for flag in red_flags):
        return {
            "engine": "offline-rules",
            "needs_more_info": False,
            "questions": [],
            "outcome": {
                "status": "Seek Clinical Evaluation",
                "confidence": 0.88,
                "summary": "Reported symptom flags combined with acoustic screening warrant prompt medical evaluation.",
                "next_steps": [
                    "Seek in-person clinical evaluation or urgent care if symptoms are active.",
                    "Do not rely on phone microphone recordings to rule out cardiac or respiratory conditions.",
                ],
            },
        }

    ambiguous = (
        (hr_delta is not None and abs(hr_delta) >= 15)
        or (beat_cv is not None and beat_cv > 0.18)
        or (rr is not None and (rr < 10 or rr > 22))
        or (bpm is None and rr is None)
    )
    if ambiguous and len(qa_history) == 0:
        return {
            "engine": "offline-rules",
            "needs_more_info": True,
            "questions": [
                {
                    "id": "activity",
                    "question": "Activity level before recording?",
                    "options": ["Resting 5+ min", "Just walked / sat up", "Active / stressed"],
                    "allow_custom": True,
                },
                {
                    "id": "red_flags",
                    "question": "Any chest tightness, pain, dizziness, or shortness of breath?",
                    "options": ["None", "Mild tightness", "Chest pain / severe", "Dizzy / short of breath"],
                    "allow_custom": True,
                },
                {
                    "id": "triggers",
                    "question": "Recent triggers in the last 6 hours?",
                    "options": ["None", "Caffeine / tea / coffee", "Low water (<1L)", "Nicotine / stimulant"],
                    "allow_custom": True,
                },
                {
                    "id": "symptoms",
                    "question": "Current physical symptoms?",
                    "options": ["None", "Congestion / cough", "Headache / fatigue", "Fever / chills"],
                    "allow_custom": True,
                },
            ],
            "outcome": None,
        }

    if (hr_delta is not None and abs(hr_delta) >= 25) or (rr is not None and rr > 24):
        return {
            "engine": "offline-rules",
            "needs_more_info": False,
            "questions": [],
            "outcome": {
                "status": "Seek Clinical Evaluation",
                "confidence": 0.72,
                "summary": f"Acoustic estimate deviates markedly from baseline (BPM={bpm}, RR={rr}, baseline HR={baseline_hr}).",
                "next_steps": [
                    "Verify heart rate manually at the wrist or with a validated pulse oximeter.",
                    "If persistently elevated at rest, arrange clinical evaluation.",
                ],
            },
        }

    if ambiguous:
        return {
            "engine": "offline-rules",
            "needs_more_info": False,
            "questions": [],
            "outcome": {
                "status": "Track & Monitor",
                "confidence": 0.68,
                "summary": f"Mild variance from baseline detected (BPM={bpm}, RR={rr}, baseline HR={baseline_hr}).",
                "next_steps": [
                    "Hydrate, rest 15 minutes, and re-check in a quiet room.",
                    "Log trend across 2-3 sessions in your Drive context memory.",
                ],
            },
        }

    return {
        "engine": "offline-rules",
        "needs_more_info": False,
        "questions": [],
        "outcome": {
            "status": "Within Baseline",
            "confidence": 0.78,
            "summary": f"Acoustic metrics align with your recorded baseline (BPM={bpm}, RR={rr}).",
            "next_steps": [
                "Save session to context memory for longitudinal trend tracking.",
                "Remember this is a non-diagnostic screening tool, not a clinical stethoscope.",
            ],
        },
    }


def _call_gemini_rest(
    api_key: str,
    model: str,
    system_prompt: str,
    user_payload: str,
    json_mode: bool = True,
) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    gen_cfg: Dict[str, Any] = {"temperature": 0.2}
    if json_mode:
        gen_cfg["responseMimeType"] = "application/json"
    body = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_payload}]}],
            "generationConfig": gen_cfg,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    return raw["candidates"][0]["content"]["parts"][0]["text"]


def _call_openai_compat(
    api_key: str,
    base_url: str,
    model: str,
    system_prompt: str,
    user_payload: str,
    json_mode: bool = True,
) -> str:
    payload: Dict[str, Any] = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_payload},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    return raw["choices"][0]["message"]["content"]


def run_ai_iteration(
    dsp: Dict[str, Any],
    context: Dict[str, Any],
    qa_history: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Use native Gemini REST API (GEMINI_API_KEY), OpenAI-compat (OPENAI_API_KEY), or offline fallback."""
    if not dsp.get("quality_gate", {}).get("passed", False):
        return deterministic_fallback_iterate(dsp, context, qa_history)

    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    user_payload = json.dumps(
        {"dsp_metrics": dsp, "patient_context": context, "qa_history": qa_history},
        indent=2,
    )

    if gemini_key:
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        try:
            content = _call_gemini_rest(gemini_key, model, SYSTEM_PROMPT, user_payload, json_mode=True)
            parsed = json.loads(content)
            outcome = parsed.get("outcome")
            if outcome and outcome.get("status") not in VALID_OUTCOMES:
                return deterministic_fallback_iterate(dsp, context, qa_history)
            parsed["engine"] = "gemini"
            parsed["model"] = model
            return parsed
        except Exception as exc:
            fb = deterministic_fallback_iterate(dsp, context, qa_history)
            fb["fallback_reason"] = str(exc)
            return fb

    if openai_key:
        base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        try:
            content = _call_openai_compat(openai_key, base_url, model, SYSTEM_PROMPT, user_payload, json_mode=True)
            parsed = json.loads(content)
            outcome = parsed.get("outcome")
            if outcome and outcome.get("status") not in VALID_OUTCOMES:
                return deterministic_fallback_iterate(dsp, context, qa_history)
            parsed["engine"] = "openai"
            parsed["model"] = model
            return parsed
        except Exception as exc:
            fb = deterministic_fallback_iterate(dsp, context, qa_history)
            fb["fallback_reason"] = str(exc)
            return fb

    return deterministic_fallback_iterate(dsp, context, qa_history)


def run_ai_chat(
    dsp: Optional[Dict[str, Any]],
    context: Dict[str, Any],
    qa_history: List[Dict[str, str]],
    message: str,
) -> Dict[str, Any]:
    """Answer a free-form follow-up question grounded in the session metrics."""
    user_payload = json.dumps(
        {"dsp_metrics": dsp, "patient_context": context, "qa_history": qa_history, "user_question": message},
        indent=2,
    )
    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        try:
            reply = _call_gemini_rest(gemini_key, model, CHAT_SYSTEM_PROMPT, user_payload, json_mode=False)
            return {"engine": "gemini", "model": model, "reply": reply.strip()}
        except Exception:
            pass

    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        try:
            reply = _call_openai_compat(openai_key, base_url, model, CHAT_SYSTEM_PROMPT, user_payload, json_mode=False)
            return {"engine": "openai", "model": model, "reply": reply.strip()}
        except Exception:
            pass

    bpm = (dsp or {}).get("estimated_bpm")
    base = context.get("baseline", {}).get("resting_hr_bpm", 70)
    return {
        "engine": "offline-rules",
        "reply": (
            f"Offline mode active (configure GEMINI_API_KEY for full AI responses). "
            f"Latest estimate: {bpm if bpm is not None else 'N/A'} bpm vs {base} bpm baseline. "
            f"If you have chest pain, dizziness, or shortness of breath, seek in-person clinical evaluation."
        ),
    }
