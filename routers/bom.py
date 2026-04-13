import os
import tempfile
import shutil
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from services.parser import parse_bom_csv
from services.scraper import scrape_products
from services.club_profiles import get_club_profile_by_id
from services.pdf_generator import generate_pdf

router = APIRouter()


def _safe_remove(path: str):
    try:
        os.remove(path)
    except OSError:
        pass


@router.post("/generate-costing", response_class=FileResponse)
async def generate_costing(
    file: UploadFile = File(...),
    club_profile_id: str = Form(default=""),
    project_name: str = Form(default="Project")
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files accepted.")

    contents = await file.read()

    # Parse BOM
    try:
        bom_items = parse_bom_csv(contents)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not bom_items:
        raise HTTPException(status_code=400, detail="CSV is empty or malformed.")

    # Run sync Playwright scraping in a worker thread to keep the event loop responsive.
    scraped, screenshot_dir = await run_in_threadpool(scrape_products, bom_items)
    selected_profile = get_club_profile_by_id(club_profile_id)
    clean_project_name = str(project_name or "").strip() or "Project"

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        out_path = tmp.name

    try:
        await run_in_threadpool(generate_pdf, scraped, out_path, selected_profile, clean_project_name)
    finally:
        shutil.rmtree(screenshot_dir, ignore_errors=True)

    return FileResponse(
        out_path,
        media_type="application/pdf",
        filename="Proposed_Budget.pdf",
        background=BackgroundTask(_safe_remove, out_path),
    )
