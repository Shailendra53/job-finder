import re
import json
from pathlib import Path

_ROOT = Path(__file__).parent.parent
PROFILE_JSON = _ROOT / "profile.json"
RESUME_PATH = _ROOT / "resume.txt"


def parse_location_from_resume(text: str) -> str:
    """
    Tries to extract the candidate's location from the resume.
    Resumes typically have: Line 1 = Name, Line 2 = Location (City, Country).
    Strips parenthetical notes like "(No VISA sponsorship required)".
    """
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    # Check lines 2 and 3 (skip the name on line 1)
    for line in lines[1:3]:
        candidate = re.sub(r'\(.*?\)', '', line).strip().rstrip(',|•-')
        # Looks like a location: short (≤ 4 words), no @ or digits at start
        if candidate and len(candidate.split()) <= 4 and '@' not in candidate and not candidate[0].isdigit():
            return candidate
    return ""


def parse_links_from_resume(text: str) -> dict:
    links = {"linkedin": "", "github": "", "website": ""}

    li = re.search(r'LinkedIn\s*:\s*(/\S+|https?://\S+)', text, re.IGNORECASE)
    if li:
        val = li.group(1).rstrip("|, \t")
        if val.startswith("/"):
            val = "https://linkedin.com/in" + val
        links["linkedin"] = val

    gh = re.search(r'GitHub\s*:\s*(/\S+|https?://\S+)', text, re.IGNORECASE)
    if gh:
        val = gh.group(1).rstrip("|, \t")
        if val.startswith("/"):
            val = "https://github.com" + val
        links["github"] = val

    web = re.search(r'(?:Website|Portfolio|Blog)\s*:\s*(https?://\S+)', text, re.IGNORECASE)
    if web:
        links["website"] = web.group(1).rstrip("|, \t")

    return links


def _read_json() -> dict:
    if PROFILE_JSON.exists():
        try:
            return json.loads(PROFILE_JSON.read_text())
        except Exception:
            pass
    return {}


def _write_json(data: dict):
    PROFILE_JSON.write_text(json.dumps(data, indent=2))


def load_profile_links() -> dict:
    data = _read_json()
    if data:
        return {"linkedin": data.get("linkedin", ""),
                "github":   data.get("github", ""),
                "website":  data.get("website", "")}
    # First run: parse from resume
    resume = read_resume()
    links = parse_links_from_resume(resume)
    save_profile_links(links)
    return links


def save_profile_links(links: dict):
    data = _read_json()
    data.update(links)
    _write_json(data)


def load_location_prefs() -> dict:
    data = _read_json()
    return {
        "preferred_location": data.get("preferred_location", ""),
        "work_mode":          data.get("work_mode", "both"),
    }


def save_location_prefs(prefs: dict):
    data = _read_json()
    data.update(prefs)
    _write_json(data)


def read_resume() -> str:
    return RESUME_PATH.read_text(encoding="utf-8") if RESUME_PATH.exists() else ""


def save_resume(text: str):
    RESUME_PATH.write_text(text, encoding="utf-8")
