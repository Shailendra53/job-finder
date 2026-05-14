import re
from pathlib import Path
from job_finder.llm_client import chat as llm_chat

RESUME_PATH = Path(__file__).parent.parent / "resume.txt"
RESUME_TEXT = RESUME_PATH.read_text() if RESUME_PATH.exists() else ""

# Sources that are searched with the user's preferred location — results are likely local
# but descriptions may specify a different location, so always verify with LLM.
LOCATION_SEARCHED_SOURCES = {"linkedin"}

# Dimension weights — must sum to 1.0
WEIGHTS = {
    "skills":    0.40,
    "seniority": 0.30,
    "growth":    0.15,
    "company":   0.15,
}

# Titles that are clearly non-software roles — skip LLM call entirely.
# These patterns match job titles that no software engineer resume would be relevant for.
_HARD_REJECT_TITLES = [
    # Non-technical roles
    r"\bquant(itative)?\s+(trader|analyst|researcher|strategist)\b",
    r"\b(fx|equity|derivatives|fixed income)\s+trader\b",
    r"\bportfolio manager\b",
    r"\bfund manager\b",
    r"\bfinancial analyst\b",
    r"\brisk analyst\b",
    r"\btrading analyst\b",
    r"\baccountant\b",
    r"\bauditor\b",
    r"\bsales(person| representative| manager| executive| director)\b",
    r"\bmarketing manager\b",
    r"\brecruiter\b",
    r"\bvfx artist\b",
    r"\b3d artist\b",
    r"\bcontent writer\b",
    r"\bcopywriter\b",
    r"\bgraphic designer\b",
    r"\bproduct designer\b",
    # Clearly junior — saves LLM call, LLM would score these near 0 anyway
    r"\bintern(ship)?\b",
    r"\bjunior\s+\w*\s*(engineer|developer|programmer)\b",
    r"\bgraduate\s+\w*\s*(engineer|developer|trainee|programme|program)\b",
    r"\bentry[\s-]?level\s+\w*\s*(engineer|developer|programmer)\b",
    r"\b(trainee|apprentice)\s+\w*\s*(engineer|developer|programmer)\b",
]
_HARD_REJECT_RE = re.compile("|".join(_HARD_REJECT_TITLES), re.IGNORECASE)

# US-only signals — hard gate before LLM (saves API cost)
_US_ONLY = re.compile(
    r"\b("
    r"us (only|residents?|citizens?|nationals?|work auth)"
    r"|united states only"
    r"|must (be |reside |live )?(in |based in )?(the )?u\.?s\.?a?\.?\b"
    r"|must be (located|based) in (the )?united states"
    r"|us work (authorization|authorisation|permit) required"
    r"|requires? (us|u\.s\.) work (authorization|authorisation)"
    r"|eligible to work in the (us|u\.s\.|united states)"
    r"|(eastern|pacific|central|mountain) (standard )?time(zone)? required"
    r"|must (work|be available) (in|during|on) (est|pst|cst|mst)\b"
    r"|north america only|americas? only"
    r"|open to (candidates in )?(the )?us (and|or) canada only"
    r")\b",
    re.IGNORECASE,
)

# Positive signals a remote job is open to any timezone / international
_GLOBAL_FRIENDLY = re.compile(
    r"\b("
    r"worldwide|world.?wide|any(where| timezone| country)"
    r"|global(ly)?|fully remote|all time ?zones?"
    r"|open to all|international candidates|work from anywhere"
    r")\b",
    re.IGNORECASE,
)


def pre_filter(job: dict) -> tuple:
    """Fast title check before calling LLM. Returns (should_skip, reason)."""
    title = job.get("title", "")
    if _HARD_REJECT_RE.search(title):
        return True, f"Title '{title}' matched non-software role filter"
    return False, ""


def _location_status(source: str, location: str, description: str) -> str:
    """Pre-LLM location check. Returns 'yes', 'no', or 'check'."""
    text = f"{location} {description}".lower()

    if _US_ONLY.search(text):
        return "no"

    if source in LOCATION_SEARCHED_SOURCES:
        return "check"

    if _GLOBAL_FRIENDLY.search(text):
        return "yes"

    return "check"


def score_job(job: dict, location: str = "", work_mode: str = "both") -> tuple:
    """
    Returns (final_score 0-100, reason str).

    Scoring flow:
      1. Fast pre-LLM location check
      2. LLM scores 4 dimensions + location + remote + domain flags
      3. Python applies hard gates (location, work_mode, domain, seniority)
      4. Weighted average → final score
    """
    title       = job.get("title", "")
    company     = job.get("company", "")
    source      = job.get("source", "")
    job_loc     = job.get("location", "")
    description = (job.get("description", "") or "")[:2500]

    loc_status  = _location_status(source, job_loc, description)
    if loc_status == "no":
        return 0, "[Location blocked] Job is restricted to US/Americas or requires US work authorization."

    source_hint = _source_hint(source, job_loc, loc_status, location, work_mode)
    prompt      = _build_prompt(title, company, job_loc, description, source_hint, location, work_mode)

    try:
        text = llm_chat(prompt)
        return _parse_response(text, work_mode)
    except Exception as e:
        from job_finder.logger import get_pipeline_logger
        get_pipeline_logger().error(f"[Matcher] Error scoring '{title}': {e}")
        return 0, "Error during scoring"


def _source_hint(source: str, job_loc: str, loc_status: str,
                 preferred_location: str, work_mode: str) -> str:
    if loc_status == "yes":
        return f"LOCATION: Pre-check confirmed this role is globally accessible. Set CAN_WORK = yes."

    if source in LOCATION_SEARCHED_SOURCES:
        return (
            f"LOCATION: This job was found via a {preferred_location} job search, so it is likely based there. "
            f"Read the description carefully — some listings specify a different location "
            f"(e.g. 'India-based', 'Relocation to X required', 'Must be in Y'). "
            f"If the role requires physical presence somewhere other than {preferred_location}, set CAN_WORK = no."
        )

    mode_hint = {
        "onsite": f"Candidate wants ON-SITE work in {preferred_location} only. Set CAN_WORK = no if on-site in {preferred_location} is not possible.",
        "remote": f"Candidate wants FULLY REMOTE work. Set CAN_WORK = no if the job requires physical presence anywhere.",
        "both":   f"Candidate is open to on-site in {preferred_location} OR fully remote.",
    }.get(work_mode, "")

    return (
        f"LOCATION: This is from a global remote job board. {mode_hint} "
        f"Check for timezone/country/work-auth restrictions. "
        f"Set CAN_WORK = no if clearly restricted to a region that excludes {preferred_location}. "
        f"Set CAN_WORK = yes if open globally or compatible with the candidate's preference. "
        f"Set CAN_WORK = unclear only if genuinely ambiguous."
    )


def _build_prompt(title: str, company: str, job_loc: str, description: str,
                  source_hint: str, preferred_location: str, work_mode: str) -> str:
    work_mode_label = {
        "onsite": f"on-site in {preferred_location} only",
        "remote": "fully remote (any location)",
        "both":   f"on-site in {preferred_location} or fully remote",
    }.get(work_mode, f"on-site in {preferred_location} or remote")

    resume_section = RESUME_TEXT[:3000] if RESUME_TEXT.strip() else "No resume provided."

    return f"""You are an expert technical recruiter and job screener. Your task is to evaluate how well a job posting matches a candidate's profile based solely on their resume.

{source_hint}

--- CANDIDATE RESUME ---
{resume_section}

--- JOB POSTING ---
Title: {title}
Company: {company}
Location: {job_loc}
Description:
{description}

--- EVALUATION INSTRUCTIONS ---
1. Identify the core technical skills, years of experience, and seniority level required by the job.
2. Compare the candidate's resume skills, experience depth, and career level against those requirements.
3. Determine whether the role is accessible given the candidate's work preference ({work_mode_label}).
4. Assess whether the role requires deep non-technical domain expertise the candidate lacks.
5. Think through your analysis before producing scores.

--- ANALYSIS ---
Skill Fit: <1-2 sentences on how well the candidate's demonstrated skills match the job's requirements>
Seniority: <1 sentence on whether the experience level is a match, too senior, or too junior>
Location/Remote: <1 sentence on whether the candidate can realistically work this role>

--- SCORES ---
SKILLS_SCORE: <0-100>
  90-100 = Strong match — job's core skills align with candidate's strengths
  70-85  = Good overlap — most skills present, minor gaps
  40-65  = Partial match — some key skills missing
  15-35  = Limited overlap — significant gaps
  0-10   = Misaligned — required skills not present in resume

SENIORITY_SCORE: <0-100>
  100 = Ideal fit for the candidate's level and years of experience
  75  = Slightly off (within 1-2 years or one level)
  50  = Noticeable gap (e.g. lead/management vs IC, or 2-3 yr mismatch)
  25  = Significant mismatch (substantially too senior or too junior)
  0   = Completely wrong level
  NOTE: At investment banks, "VP" is often a senior IC title — judge by required years of experience.

GROWTH_SCORE: <0-100>
  100 = Clear step forward — exciting tech, new domain, meaningful growth
  70  = Solid role — similar scope to what candidate already does
  40  = Lateral or slightly backward — older tech, reduced responsibility
  10  = Regression — legacy stack, step down in scope

COMPANY_SCORE: <0-100>
  100 = Top-tier tech company, well-known firm, or engineering-led unicorn
  70  = Solid tech company, well-funded startup, or reputable industry player
  40  = Traditional company with a software team
  10  = Unknown or unclear company reputation

--- GATES ---
CAN_WORK: yes/no/unclear
  Can the candidate realistically take this job given their work preference ({work_mode_label})?

IS_REMOTE: yes/no
  Is this role available as fully remote (no required physical presence at any location)?

DOMAIN_OK: yes/no
  yes = Role primarily requires technical/engineering skills the candidate has
  no  = Role requires deep specialized non-technical expertise (e.g. trading strategy, medical licensing,
        legal expertise, actuarial knowledge) that the candidate does not have based on their resume

REASON: <2-3 sentences covering skill fit, seniority match, location/remote situation, and any notable concerns>"""


def _parse_response(text: str, work_mode: str = "both") -> tuple:
    fields = {}
    for line in text.splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            clean_key = re.sub(r"\*", "", key).strip().upper()
            fields[clean_key] = re.sub(r"\*", "", val).strip().lower()

    def parse_score(key: str) -> int:
        raw = fields.get(key, "0")
        m = re.search(r"\d+", raw)
        return max(0, min(100, int(m.group()))) if m else 0

    skills    = parse_score("SKILLS_SCORE")
    seniority = parse_score("SENIORITY_SCORE")
    growth    = parse_score("GROWTH_SCORE")
    company   = parse_score("COMPANY_SCORE")

    can_work  = fields.get("CAN_WORK", "unclear")
    is_remote = fields.get("IS_REMOTE", "unclear")
    domain_ok = fields.get("DOMAIN_OK", "yes")

    reason_match = re.search(r"REASON:\s*(.+)", text, re.DOTALL)
    reason = reason_match.group(1).strip() if reason_match else ""

    if can_work == "no":
        return 0, f"[Location blocked] {reason}"

    if work_mode == "remote" and is_remote == "no":
        return 0, f"[Work mode mismatch] Candidate wants remote only but job requires on-site. {reason}"

    if seniority <= 20:
        return 0, f"[Level mismatch] {reason}"

    if domain_ok == "no":
        raw = int(skills * WEIGHTS["skills"] + seniority * WEIGHTS["seniority"] +
                  growth * WEIGHTS["growth"] + company * WEIGHTS["company"])
        return min(raw, 20), f"[Domain mismatch] {reason}"

    final = int(skills * WEIGHTS["skills"] + seniority * WEIGHTS["seniority"] +
                growth * WEIGHTS["growth"] + company * WEIGHTS["company"])

    if can_work == "unclear":
        final = min(final, 55)
        reason = f"[Location unconfirmed] {reason}"

    detail = f"[Skills:{skills} Seniority:{seniority} Growth:{growth} Company:{company}] {reason}"
    return final, detail
