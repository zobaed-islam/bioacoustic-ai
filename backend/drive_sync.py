"""Google Drive patient context JSON sync with local-first cache fallback.

Syncs `BioAcoustic_Memory/patient_context.json` using Google Drive API v3 when
GOOGLE_DRIVE_CREDENTIALS_JSON is configured, and persists locally to
`./data/patient_context.json` so the app always works offline-first.
"""

from __future__ import annotations

import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_LOCAL_PATH = Path(os.getenv("BIOACOUSTIC_DATA_DIR", "./data")) / "patient_context.json"
DRIVE_FOLDER_NAME = os.getenv("BIOACOUSTIC_DRIVE_FOLDER", "BioAcoustic_Memory")
DRIVE_FILENAME = "patient_context.json"


def default_patient_context(patient_id: str = "local_user") -> Dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "patient_id": patient_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "baseline": {
            "resting_hr_bpm": 70,
            "resting_rr_rpm": 14,
            "mains_frequency_hz": 50,
            "known_conditions": [],
            "medications": [],
            "allergies": [],
        },
        "active_context": {
            "current_symptoms": [],
            "recent_triggers": [],
            "sleep_hours_avg": 7.0,
            "hydration_liters_today": 2.0,
            "notes": "",
        },
        "sessions": [],
    }


class DriveContextStore:
    def __init__(self, local_path: Path = DEFAULT_LOCAL_PATH) -> None:
        self.local_path = local_path
        self.local_path.parent.mkdir(parents=True, exist_ok=True)
        self._drive_service = self._init_drive_service()

    def _init_drive_service(self) -> Optional[Any]:
        creds_path = os.getenv("GOOGLE_DRIVE_CREDENTIALS_JSON")
        if not creds_path or not os.path.exists(creds_path):
            return None
        try:
            from google.oauth2 import service_account  # type: ignore
            from googleapiclient.discovery import build  # type: ignore

            scopes = ["https://www.googleapis.com/auth/drive.file"]
            creds = service_account.Credentials.from_service_account_file(creds_path, scopes=scopes)
            return build("drive", "v3", credentials=creds, cache_discovery=False)
        except Exception:
            return None

    def _get_or_create_folder(self) -> Optional[str]:
        if not self._drive_service:
            return None
        q = (
            f"name='{DRIVE_FOLDER_NAME}' and mimeType='application/vnd.google-apps.folder' "
            "and trashed=false"
        )
        res = self._drive_service.files().list(q=q, spaces="drive", fields="files(id, name)").execute()
        files = res.get("files", [])
        if files:
            return files[0]["id"]
        meta = {"name": DRIVE_FOLDER_NAME, "mimeType": "application/vnd.google-apps.folder"}
        folder = self._drive_service.files().create(body=meta, fields="id").execute()
        return folder["id"]

    def _find_context_file(self, folder_id: str) -> Optional[str]:
        q = f"name='{DRIVE_FILENAME}' and '{folder_id}' in parents and trashed=false"
        res = self._drive_service.files().list(q=q, spaces="drive", fields="files(id, name)").execute()
        files = res.get("files", [])
        return files[0]["id"] if files else None

    def load(self) -> Dict[str, Any]:
        if self._drive_service:
            try:
                folder_id = self._get_or_create_folder()
                file_id = self._find_context_file(folder_id) if folder_id else None
                if file_id:
                    raw = self._drive_service.files().get_media(fileId=file_id).execute()
                    data = json.loads(raw.decode("utf-8"))
                    self._write_local(data)
                    return data
            except Exception:
                pass
        if self.local_path.exists():
            return json.loads(self.local_path.read_text(encoding="utf-8"))
        ctx = default_patient_context()
        self._write_local(ctx)
        return ctx

    def save(self, context: Dict[str, Any]) -> Dict[str, Any]:
        context["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_local(context)
        synced_to_drive = False
        if self._drive_service:
            try:
                from googleapiclient.http import MediaIoBaseUpload  # type: ignore

                folder_id = self._get_or_create_folder()
                if folder_id:
                    file_id = self._find_context_file(folder_id)
                    payload = json.dumps(context, indent=2).encode("utf-8")
                    media = MediaIoBaseUpload(io.BytesIO(payload), mimetype="application/json", resumable=False)
                    if file_id:
                        self._drive_service.files().update(fileId=file_id, media_body=media).execute()
                    else:
                        meta = {"name": DRIVE_FILENAME, "parents": [folder_id]}
                        self._drive_service.files().create(body=meta, media_body=media, fields="id").execute()
                    synced_to_drive = True
            except Exception:
                synced_to_drive = False
        return {"saved_local": str(self.local_path), "synced_to_drive": synced_to_drive}

    def _write_local(self, context: Dict[str, Any]) -> None:
        self.local_path.write_text(json.dumps(context, indent=2), encoding="utf-8")
