from pathlib import Path
import sys
import asyncio
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from routers import bom

BASE_DIR = Path(__file__).resolve().parent

if sys.platform == "win32":
	asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

app = FastAPI(title="BOM Costing Generator")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(bom.router)


@app.get("/", include_in_schema=False)
async def portal_home():
	return FileResponse(BASE_DIR / "static" / "index.html")
