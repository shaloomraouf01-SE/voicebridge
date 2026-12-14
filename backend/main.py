"""
VoiceBridge backend — FastAPI + SQLite.

Run from the project root:
    pip install -r backend/requirements.txt
    uvicorn backend.main:app --reload

Then open http://127.0.0.1:8000  (website + API on one server)
API docs: http://127.0.0.1:8000/docs
"""
import os
import secrets
import sqlite3
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"
# On Vercel the filesystem is read-only except /tmp, so keep SQLite there.
# (It resets on cold starts there; fine for a demo.)
DB_PATH = (
    Path("/tmp/voicebridge.db")
    if os.environ.get("VERCEL")
    else BASE_DIR / "voicebridge.db"
)

app = FastAPI(title="VoiceBridge API", version="1.0.0")

# Allow the frontend to call the API even when opened from another origin
# (for example a static host or a local file during development).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Admin protection -------------------------------------------------------
# Set ADMIN_PASSWORD in the environment (Render: Environment tab;
# local PowerShell:  $env:ADMIN_PASSWORD = "your-password").
# Reading phrases stays public; creating, editing and deleting need the
# password, sent by the admin page in the X-Admin-Password header.
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")


def require_admin(x_admin_password: str = Header(default="")) -> None:
    if not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=503,
            detail="ADMIN_PASSWORD is not set on the server",
        )
    if not secrets.compare_digest(x_admin_password, ADMIN_PASSWORD):
        raise HTTPException(status_code=401, detail="Wrong admin password")


SEED_PHRASES = [
    ("I need water", "Daily"),
    ("I am hungry", "Food"),
    ("I need my medicine", "Health"),
    ("Please call my mother", "Family"),
    ("Please help me. I need help right now.", "Emergency"),
    ("Thank you very much", "Daily"),
]


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS phrases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Saved'
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM phrases").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO phrases (text, category) VALUES (?, ?)", SEED_PHRASES
            )


init_db()


class PhraseIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    category: str = Field(default="Saved", min_length=1, max_length=50)

    @field_validator("text", "category")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class PhraseOut(PhraseIn):
    id: int


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/phrases", response_model=list[PhraseOut])
def list_phrases(category: str | None = None):
    """READ — list all phrases, optionally filtered by category."""
    with get_db() as conn:
        if category:
            rows = conn.execute(
                "SELECT * FROM phrases WHERE category = ? ORDER BY id", (category,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM phrases ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@app.post("/api/phrases", response_model=PhraseOut, status_code=201,
          dependencies=[Depends(require_admin)])
def create_phrase(phrase: PhraseIn):
    """CREATE — save a new phrase."""
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO phrases (text, category) VALUES (?, ?)",
            (phrase.text.strip(), phrase.category.strip()),
        )
        phrase_id = cur.lastrowid
    return {"id": phrase_id, "text": phrase.text.strip(), "category": phrase.category.strip()}


@app.put("/api/phrases/{phrase_id}", response_model=PhraseOut,
         dependencies=[Depends(require_admin)])
def update_phrase(phrase_id: int, phrase: PhraseIn):
    """UPDATE — edit an existing phrase."""
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE phrases SET text = ?, category = ? WHERE id = ?",
            (phrase.text.strip(), phrase.category.strip(), phrase_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Phrase not found")
    return {"id": phrase_id, "text": phrase.text.strip(), "category": phrase.category.strip()}


@app.delete("/api/phrases/{phrase_id}", status_code=204,
            dependencies=[Depends(require_admin)])
def delete_phrase(phrase_id: int):
    """DELETE — remove a phrase."""
    with get_db() as conn:
        cur = conn.execute("DELETE FROM phrases WHERE id = ?", (phrase_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Phrase not found")
    return None


@app.get("/api/admin/check", dependencies=[Depends(require_admin)])
def admin_check():
    """Used by the admin page to verify the password."""
    return {"status": "ok"}


@app.get("/admin", include_in_schema=False)
def admin_page():
    """Backend dashboard UI (phrase manager)."""
    return FileResponse(FRONTEND_DIR / "admin.html")


# Serve the website itself, so one command runs everything.
# Mounted last so /api/* routes win.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
