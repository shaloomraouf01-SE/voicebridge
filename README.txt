VoiceBridge — website + FastAPI backend
=======================================

What is inside
--------------
frontend/   The website (index.html, about.html, faq.html,
            how-it-works.html, phrase-library.html, glass.css)
backend/    FastAPI app (main.py) + SQLite database (created on first run)

Run it
------
From this folder:

    pip install -r backend/requirements.txt

Set the admin password first (needed to add/edit/delete phrases):
    PowerShell:  $env:ADMIN_PASSWORD = "your-password"
    bash:        export ADMIN_PASSWORD="your-password"

Then run:
    python -m uvicorn backend.main:app --reload

Then open:
    http://127.0.0.1:8000          the website
    http://127.0.0.1:8000/docs     API documentation (try the endpoints here)
    http://127.0.0.1:8000/admin    backend dashboard (manage phrases)

CRUD API
--------
GET    /api/phrases              list phrases (?category=Daily to filter)
POST   /api/phrases              create  {"text": "...", "category": "Saved"}
PUT    /api/phrases/{id}         update a phrase
DELETE /api/phrases/{id}         delete a phrase
GET    /api/health               health check

Reading phrases is public. Adding, editing and deleting need the admin
password (sent in the X-Admin-Password header), so use the /admin page to
manage phrases; the Phrase library page shows saved phrases with Speak.
Phrases are stored in backend/voicebridge.db (SQLite), so they stay saved
after a restart.

Note: opening the HTML files directly (file://) still shows the site, but
saving phrases needs the backend running, because the page talks to the API.

Before deploying publicly
-------------------------
There is no login yet: anyone who can open the site can add, edit or delete
phrases through the API. That is fine for local use and demos, but add
authentication (or make the API read-only for visitors) before putting it
on a public URL. The frontend calls the API on the same origin, so deploy
frontend + backend together from this one server.
