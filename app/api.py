from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from app.data import build_db
from app.query import plan, execute_readonly, TEMPLATES

DB=Path("analytics.db")
@asynccontextmanager
async def lifespan(app):
    if not DB.exists(): build_db(DB)
    yield
app=FastAPI(title="QueryPilot",version="1.0",lifespan=lifespan)
class Question(BaseModel):
    question: str = Field(min_length=3,max_length=500)
    mode: str = "template"
@app.get("/")
def index():
    return FileResponse(Path(__file__).parent/"index.html")
@app.get("/health")
def health():
    return {"status":"ok","data":"synthetic"}
@app.get("/questions")
def questions():
    return list(TEMPLATES)
@app.post("/query")
def query(request:Question):
    try:
        sql=plan(request.question,request.mode)
        return {"sql":sql,**execute_readonly(DB,sql)}
    except ValueError as exc:
        raise HTTPException(400,str(exc))
