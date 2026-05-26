from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse

from api.routes.pipeline import router as intent_router
from api.routes.pipeline_design import router as design_router
from api.routes.pipeline_schema import router as schema_router
from api.routes.pipeline_validation import router as validation_router
from api.routes.pipeline_repair import router as repair_router
from api.routes.pipeline_simulation import router as simulation_router

app = FastAPI(title="NL Compiler", version="0.1.0")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

app.include_router(intent_router)
app.include_router(design_router)
app.include_router(schema_router)
app.include_router(validation_router)
app.include_router(repair_router)
app.include_router(simulation_router)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
def health():
    return {"status": "ok"}