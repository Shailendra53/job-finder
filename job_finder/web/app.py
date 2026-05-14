import threading
import ollama
from fastapi import FastAPI, Request, Form, UploadFile, File
from job_finder.logger import get_server_logger

log = get_server_logger()
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path

from job_finder.storage import (
    init_db, get_jobs, get_job, get_stats,
    update_job_status, update_job_notes,
    hide_job, unhide_job,
    get_pipeline_locations,
    STATUS_OPTIONS,
)
from job_finder.pipeline import run_pipeline
from job_finder.config import OLLAMA_MODEL
from job_finder.profile_store import (
    load_profile_links, save_profile_links,
    load_location_prefs, save_location_prefs,
    read_resume, save_resume,
    parse_links_from_resume,
)

BASE_DIR = Path(__file__).parent
app = FastAPI(title="Job Finder")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# Mutable dict so in-place updates propagate to all templates without restart
_profile_links: dict = {}

_pipeline_running = False
_pipeline_stop = threading.Event()


@app.on_event("startup")
def startup():
    init_db()
    _profile_links.update(load_profile_links())
    templates.env.globals["profile_links"] = _profile_links


@app.on_event("shutdown")
def shutdown():
    if _pipeline_running:
        log.info("[Web] Server shutting down — signalling pipeline to stop...")
        _pipeline_stop.set()


PER_PAGE = 25


@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    status: str = "",
    source: str = "",
    pipeline_location: str = "",
    min_score: int = 0,
    show_hidden: int = 0,
    page: int = 1,
):
    viewing_hidden = bool(show_hidden)
    page = max(1, page)
    jobs, total = get_jobs(
        status=status or None,
        source=source or None,
        pipeline_location=pipeline_location or None,
        min_score=min_score,
        show_hidden=viewing_hidden,
        page=page,
        per_page=PER_PAGE,
    )
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    stats = get_stats()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "jobs": jobs,
        "stats": stats,
        "status_options": STATUS_OPTIONS,
        "pipeline_locations": get_pipeline_locations(),
        "filter_status": status,
        "filter_source": source,
        "filter_pipeline_location": pipeline_location,
        "filter_min_score": min_score,
        "show_hidden": viewing_hidden,
        "pipeline_running": _pipeline_running,
        "page": page,
        "total_pages": total_pages,
        "total_jobs": total,
        "per_page": PER_PAGE,
        "resume_ready": bool(read_resume().strip()),
        "location_ready": bool(load_location_prefs()["preferred_location"].strip()),
    })


@app.get("/job/{job_id}", response_class=HTMLResponse)
def job_detail(request: Request, job_id: int):
    job = get_job(job_id)
    if not job:
        return HTMLResponse("Job not found", status_code=404)
    return templates.TemplateResponse("job_detail.html", {
        "request": request,
        "job": job,
        "status_options": STATUS_OPTIONS,
    })


@app.post("/job/{job_id}/status")
def set_status(job_id: int, status: str = Form(...)):
    update_job_status(job_id, status)
    return RedirectResponse(f"/job/{job_id}", status_code=303)


@app.post("/job/{job_id}/notes")
def set_notes(job_id: int, notes: str = Form(...)):
    update_job_notes(job_id, notes)
    return RedirectResponse(f"/job/{job_id}", status_code=303)


@app.post("/job/{job_id}/hide")
def hide(job_id: int, next: str = Form(default="/")):
    hide_job(job_id)
    return RedirectResponse(next, status_code=303)


@app.post("/job/{job_id}/unhide")
def unhide(job_id: int, next: str = Form(default="/?show_hidden=1")):
    unhide_job(job_id)
    return RedirectResponse(next, status_code=303)


@app.post("/job/{job_id}/cover-letter")
def generate_cover_letter(job_id: int):
    job = get_job(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    return JSONResponse({"cover_letter": _do_generate_cover_letter(job)})


def _do_generate_cover_letter(job: dict) -> str:
    resume_text = read_resume()
    description = (job.get("description") or "")[:3000]
    prompt = f"""Write a professional cover letter for a job application.

Job Title: {job['title']}
Company: {job['company']}

Job Description:
{description}

Candidate Resume:
{resume_text}

Write a concise cover letter (3-4 paragraphs) that:
1. Opens with genuine enthusiasm for this specific role and company
2. Highlights 2-3 most relevant experiences and achievements from the resume
3. Connects the candidate's skills to the job requirements
4. Closes with a confident call to action

Write only the cover letter body text, no subject line or metadata."""

    try:
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0.7},
        )
        return response["message"]["content"].strip()
    except Exception as e:
        return f"Error generating cover letter: {e}"


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request, saved: int = 0, error: str = ""):
    return templates.TemplateResponse("profile.html", {
        "request": request,
        "links": _profile_links,
        "prefs": load_location_prefs(),
        "resume": read_resume(),
        "saved": bool(saved),
        "error": error,
        "pipeline_running": _pipeline_running,
    })


@app.post("/profile")
async def save_profile(
    request: Request,
    linkedin: str = Form(default=""),
    github: str = Form(default=""),
    website: str = Form(default=""),
    preferred_location: str = Form(default=""),
    work_mode: str = Form(default="both"),
    resume: str = Form(default=""),
    resume_file: UploadFile = File(default=None),
):
    new_links = {"linkedin": linkedin.strip(), "github": github.strip(), "website": website.strip()}
    save_profile_links(new_links)
    _profile_links.update(new_links)

    final_resume = resume
    if resume_file and resume_file.filename:
        raw = await resume_file.read()
        if resume_file.filename.lower().endswith(".pdf"):
            extracted = _extract_pdf_text(raw)
            if extracted.startswith("__error__"):
                return RedirectResponse(f"/profile?error={extracted[9:]}", status_code=303)
            final_resume = extracted
        else:
            final_resume = raw.decode("utf-8", errors="replace")

    if final_resume:
        save_resume(final_resume)
        # Auto-fill any empty link fields parsed from the newly saved resume
        parsed = parse_links_from_resume(final_resume)
        for key in ("linkedin", "github", "website"):
            if not new_links[key] and parsed.get(key):
                new_links[key] = parsed[key]

    save_profile_links(new_links)
    _profile_links.update(new_links)

    save_location_prefs({
        "preferred_location": preferred_location.strip(),
        "work_mode": work_mode if work_mode in ("onsite", "remote", "both") else "both",
    })

    return RedirectResponse("/profile?saved=1", status_code=303)


def _extract_pdf_text(content: bytes) -> str:
    try:
        import io
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() for page in reader.pages if page.extract_text()]
        return "\n".join(pages)
    except Exception as e:
        return f"__error__{e}"


@app.post("/run-pipeline")
def trigger_pipeline():
    global _pipeline_running
    if not _pipeline_running:
        _pipeline_stop.clear()
        _pipeline_running = True
        t = threading.Thread(target=_run_pipeline_task, daemon=True, name="pipeline")
        t.start()
    return RedirectResponse("/", status_code=303)


@app.post("/stop-pipeline")
def stop_pipeline():
    _pipeline_stop.set()
    return RedirectResponse("/", status_code=303)


@app.get("/api/pipeline-status")
def pipeline_status():
    return JSONResponse({"running": _pipeline_running})


@app.post("/api/shutdown")
def shutdown_server():
    import os, signal
    from pathlib import Path
    log.info("[Web] Shutdown requested from UI.")
    pid_file = Path(__file__).parent.parent.parent / ".server.pid"
    pid_file.unlink(missing_ok=True)
    threading.Timer(0.6, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()
    return JSONResponse({"ok": True})




def _run_pipeline_task():
    global _pipeline_running
    try:
        run_pipeline(stop_event=_pipeline_stop)
    finally:
        _pipeline_running = False
