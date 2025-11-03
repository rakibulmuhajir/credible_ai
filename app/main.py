import os
from fastapi import FastAPI, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from supabase import create_client, Client
import requests
from bs4 import BeautifulSoup

from . import ai_service

# Supabase setup
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI()

templates = Jinja2Templates(directory="app/templates")


# --- Routes ---

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/", response_class=RedirectResponse)
async def create_submission(url: str = Form(...)):
    supabase.table("submissions").insert({"url": url, "status": "pending"}).execute()
    return RedirectResponse(url="/", status_code=303)

@app.get("/login", response_class=HTMLResponse)
async def login_form(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login", response_class=RedirectResponse)
async def login(request: Request, email: str = Form(...), password: str = Form(...)):
    try:
        res = supabase.auth.sign_in_with_password({"email": email, "password": password})
        response = RedirectResponse(url="/dashboard", status_code=303)
        response.set_cookie(key="access_token", value=res.session.access_token)
        return response
    except Exception:
        return RedirectResponse(url="/login", status_code=303)

@app.get("/dashboard", response_class=HTMLResponse)
async def view_dashboard(request: Request):
    access_token = request.cookies.get("access_token")
    if not access_token:
        return RedirectResponse(url="/login")

    try:
        user = supabase.auth.get_user(access_token)
        if not user:
            return RedirectResponse(url="/login")

        submissions_res = supabase.table("submissions").select("*").eq("status", "pending").execute()
        submissions = submissions_res.data

        return templates.TemplateResponse("dashboard.html", {"request": request, "submissions": submissions})
    except Exception:
        return RedirectResponse(url="/login")


@app.get("/api/submission/{submission_id}/ai_verdict")
async def get_ai_verdict(submission_id: int):
    # Fetch submission
    submission_res = supabase.table("submissions").select("*").eq("id", submission_id).single().execute()
    submission = submission_res.data

    # Scrape content
    try:
        response = requests.get(submission['url'], timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')
        content = "\\n".join([p.get_text() for p in soup.find_all('p')])
    except Exception:
        content = "Could not scrape content."

    # Get AI verdict
    ai_verdict = ai_service.generate_verdict(content)
    return ai_verdict

@app.post("/submission/{submission_id}/factcheck", response_class=RedirectResponse)
async def submit_fact_check(submission_id: int, rating: str = Form(...), explanation: str = Form(...)):
    supabase.table("submissions").update({"status": "completed"}).eq("id", submission_id).execute()
    supabase.table("fact_checks").insert({"submission_id": submission_id, "rating": rating, "explanation": explanation}).execute()
    return RedirectResponse(url="/dashboard", status_code=303)

@app.get("/results", response_class=HTMLResponse)
async def view_results(request: Request):
    data = supabase.table("fact_checks").select("*, submissions(*)").execute()
    return templates.TemplateResponse("results.html", {"request": request, "fact_checks": data.data})

@app.get("/factcheck/{factcheck_id}", response_class=HTMLResponse)
async def factcheck_detail(request: Request, factcheck_id: int):
    data = supabase.table("fact_checks").select("*, submissions(*)").eq("id", factcheck_id).single().execute()
    return templates.TemplateResponse("factcheck_detail.html", {"request": request, "fact_check": data.data})

@app.get("/logout", response_class=RedirectResponse)
async def logout():
    response = RedirectResponse(url="/")
    response.delete_cookie("access_token")
    return response
