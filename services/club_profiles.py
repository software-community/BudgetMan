import json
from pathlib import Path
from typing import Dict, List, Optional


BASE_DIR = Path(__file__).resolve().parent.parent
CLUBS_JSON_PATH = BASE_DIR / "static" / "clubs.json"


def _club_logo_for_id(profile_id: str) -> str:
    safe_id = str(profile_id or "").strip()
    if not safe_id:
        return ""
    return f"/static/clubs/{safe_id}.png"


def _normalize_officer(raw: Dict) -> Dict:
    return {
        "name": str(raw.get("name") or "").strip(),
        "entry_number": str(
            raw.get("entry_number")
            or raw.get("entry_no")
            or raw.get("roll_no")
            or raw.get("id")
            or ""
        ).strip(),
        "phone_number": str(raw.get("phone_number") or raw.get("phone") or raw.get("contact") or "").strip(),
    }


def _normalize_profile(raw: Dict) -> Optional[Dict]:
    profile_id = str(raw.get("id") or "").strip()
    club_name = str(raw.get("club_name") or raw.get("name") or "").strip()
    if not profile_id or not club_name:
        return None

    secretary_raw = raw.get("secretary") if isinstance(raw.get("secretary"), dict) else {}
    representative_raw = raw.get("representative") if isinstance(raw.get("representative"), dict) else {}

    if not secretary_raw and isinstance(raw.get("club_secretary"), dict):
        secretary_raw = raw["club_secretary"]
    if not representative_raw and isinstance(raw.get("club_representative"), dict):
        representative_raw = raw["club_representative"]

    return {
        "id": profile_id,
        "club_name": club_name,
        "club_logo_url": _club_logo_for_id(profile_id),
        "secretary": _normalize_officer(secretary_raw),
        "representative": _normalize_officer(representative_raw),
    }


def _load_profiles_from_json() -> List[Dict]:
    if not CLUBS_JSON_PATH.exists():
        return []

    try:
        payload = json.loads(CLUBS_JSON_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return []

    candidates = payload.get("profiles", payload) if isinstance(payload, dict) else payload
    if not isinstance(candidates, list):
        return []

    normalized: List[Dict] = []
    for item in candidates:
        if isinstance(item, dict):
            profile = _normalize_profile(item)
            if profile:
                normalized.append(profile)

    return normalized


def get_club_profiles() -> List[Dict]:
    return _load_profiles_from_json()


def get_club_profile_by_id(profile_id: Optional[str]) -> Dict:
    profiles = get_club_profiles()
    if not profiles:
        return {}

    selected_id = str(profile_id or "").strip()
    if selected_id:
        for profile in profiles:
            if profile.get("id") == selected_id:
                return profile

    return profiles[0]
