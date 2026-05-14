import sqlite3
from typing import Optional
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "jobs.db"

STATUS_OPTIONS = ["new", "saved", "applied", "interview", "offer", "rejected"]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                external_id TEXT,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT,
                url TEXT NOT NULL UNIQUE,
                description TEXT,
                posted_date TEXT,
                scraped_at TEXT NOT NULL,
                match_score INTEGER DEFAULT 0,
                match_reason TEXT,
                status TEXT DEFAULT 'new',
                notes TEXT DEFAULT '',
                is_hidden INTEGER DEFAULT 0,
                pipeline_location TEXT DEFAULT ''
            )
        """)
        # Migration: add pipeline_location to existing DBs that predate this column
        try:
            conn.execute("ALTER TABLE jobs ADD COLUMN pipeline_location TEXT DEFAULT ''")
        except Exception:
            pass  # column already exists
        conn.commit()


def job_exists(url: str) -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM jobs WHERE url = ?", (url,)).fetchone()
        return row is not None


def insert_job(job: dict) -> Optional[int]:
    if job_exists(job["url"]):
        return None
    with get_conn() as conn:
        cur = conn.execute("""
            INSERT INTO jobs (source, external_id, title, company, location, url, description,
                              posted_date, scraped_at, match_score, match_reason, status,
                              pipeline_location)
            VALUES (:source, :external_id, :title, :company, :location, :url, :description,
                    :posted_date, :scraped_at, :match_score, :match_reason, :status,
                    :pipeline_location)
        """, {
            "source":            job.get("source", ""),
            "external_id":       job.get("external_id", ""),
            "title":             job.get("title", ""),
            "company":           job.get("company", ""),
            "location":          job.get("location", ""),
            "url":               job["url"],
            "description":       job.get("description", ""),
            "posted_date":       job.get("posted_date", ""),
            "scraped_at":        datetime.now().isoformat(),
            "match_score":       job.get("match_score", 0),
            "match_reason":      job.get("match_reason", ""),
            "status":            "new",
            "pipeline_location": job.get("pipeline_location", ""),
        })
        conn.commit()
        return cur.lastrowid


def get_jobs(
    status: str = None,
    source: str = None,
    pipeline_location: str = None,
    min_score: int = 0,
    show_hidden: bool = False,
    page: int = 1,
    per_page: int = 25,
) -> tuple[list, int]:
    if show_hidden:
        query = "SELECT * FROM jobs WHERE is_hidden = 1"
        params: list = []
    else:
        query = "SELECT * FROM jobs WHERE is_hidden = 0 AND match_score >= ?"
        params = [min_score]

    if status and not show_hidden:
        query += " AND status = ?"
        params.append(status)
    if source:
        query += " AND source = ?"
        params.append(source)
    if pipeline_location:
        query += " AND pipeline_location = ?"
        params.append(pipeline_location)
    query += " ORDER BY match_score DESC, scraped_at DESC"

    with get_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
        offset = (page - 1) * per_page
        rows = conn.execute(query + " LIMIT ? OFFSET ?", params + [per_page, offset]).fetchall()
        return [dict(r) for r in rows], total


def get_pipeline_locations() -> list:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT pipeline_location FROM jobs "
            "WHERE pipeline_location != '' ORDER BY pipeline_location"
        ).fetchall()
        return [r[0] for r in rows]


def get_job(job_id: int) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None


def update_job_status(job_id: int, status: str):
    with get_conn() as conn:
        conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
        conn.commit()


def update_job_notes(job_id: int, notes: str):
    with get_conn() as conn:
        conn.execute("UPDATE jobs SET notes = ? WHERE id = ?", (notes, job_id))
        conn.commit()


def hide_job(job_id: int):
    with get_conn() as conn:
        conn.execute("UPDATE jobs SET is_hidden = 1 WHERE id = ?", (job_id,))
        conn.commit()


def unhide_job(job_id: int):
    with get_conn() as conn:
        conn.execute("UPDATE jobs SET is_hidden = 0 WHERE id = ?", (job_id,))
        conn.commit()


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM jobs WHERE is_hidden = 0").fetchone()[0]
        hidden = conn.execute("SELECT COUNT(*) FROM jobs WHERE is_hidden = 1").fetchone()[0]
        by_status = conn.execute("""
            SELECT status, COUNT(*) as count FROM jobs
            WHERE is_hidden = 0 GROUP BY status
        """).fetchall()
        new_today = conn.execute("""
            SELECT COUNT(*) FROM jobs
            WHERE is_hidden = 0 AND date(scraped_at) = date('now')
        """).fetchone()[0]
        return {
            "total": total,
            "hidden": hidden,
            "new_today": new_today,
            "by_status": {row["status"]: row["count"] for row in by_status},
        }
