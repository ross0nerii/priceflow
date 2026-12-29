from __future__ import annotations
import base64, binascii, json
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.core import analyze, workbook, summarize_ai, MAX_BYTES, MAX_FILES

HERE=Path(__file__).resolve().parent
app=FastAPI(title="PriceFlow",version="1.0.0",description="Supplier quote ingestion and auditable comparison")
app.mount("/static",StaticFiles(directory=HERE/"static"),name="static")

class Document(BaseModel):
    filename: str=Field(min_length=1,max_length=150)
    supplier: str=Field(min_length=1,max_length=120)
    currency: str="USD"
    content_base64: str=Field(max_length=(MAX_BYTES*4//3)+16)
class CompareRequest(BaseModel):
    documents:list[Document]=Field(min_length=1,max_length=MAX_FILES)
class ExportRequest(BaseModel):
    report:dict

@app.get("/",include_in_schema=False)
def index():return FileResponse(HERE/"static/index.html")
@app.get("/health")
def health():return {"status":"ok","version":app.version}
@app.get("/api/demo")
def demo():
    folder=HERE.parent/"examples"
    paths=[("northstar.csv","Northstar"),("atlas.xlsx","Atlas"),("summit.pdf","Summit")]
    return analyze([(n,(folder/n).read_bytes(),s,"USD") for n,s in paths])
@app.post("/api/compare")
def compare_json(body:CompareRequest):
    docs=[]
    for d in body.documents:
        try: raw=base64.b64decode(d.content_base64,validate=True)
        except (ValueError,binascii.Error):raise HTTPException(422,"invalid base64 document")
        if len(raw)>MAX_BYTES:raise HTTPException(413,"file too large")
        docs.append((d.filename,raw,d.supplier,d.currency))
    return analyze(docs)
@app.post("/api/upload")
async def upload(files:list[UploadFile]=File(...), currency:str=Form("USD")):
    if len(files)>MAX_FILES:raise HTTPException(413,"too many files")
    docs=[]
    for f in files:
        raw=await f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise HTTPException(413,"file too large")
        name=Path(f.filename or "unknown").name
        docs.append((name,raw,Path(name).stem,currency));await f.close()
    return analyze(docs)
@app.post("/api/export")
def export(body:ExportRequest):
    r=body.report
    if len(json.dumps(r))>3*1024*1024:raise HTTPException(413,"report too large")
    try: payload=workbook(r)
    except (KeyError,TypeError,ValueError):raise HTTPException(422,"invalid report")
    return Response(payload,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":"attachment; filename=priceflow-report.xlsx"})
@app.post("/api/insight")
def insight(body:ExportRequest):
    try:return {"text":summarize_ai(body.report)}
    except Exception:raise HTTPException(503,"AI summary unavailable. Configure provider and retry; comparison remains available.")
