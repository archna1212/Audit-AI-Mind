import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app import service
from app.auth import load_users, require_user

log = logging.getLogger("audit")


@asynccontextmanager
async def lifespan(app):
    load_users()               # fail closed: refuse to start if no users are configured
    service.startup()          # load chunks and build the search index once
    yield


app = FastAPI(title="Audit AI Mind", version="0.1", lifespan=lifespan)


class QueryIn(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    doc_id: Optional[str] = None


class Claim(BaseModel):
    text: Optional[str] = None
    quote: Optional[str] = None
    chunk_id: Optional[str] = None
    page: Optional[int] = None
    document: Optional[str] = None
    verified: bool


class QueryOut(BaseModel):
    answer: str
    abstained: bool
    claims: List[Claim]
    unverified_claims: int
    retrieved: List[dict]
    latency_ms: int


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")        # the web page is the Streamlit app; this is the API


@app.get("/health")
def health():
    docs = service.list_documents()
    return {"status": "ok", "documents": len(docs),
            "chunks": sum(d["chunks"] for d in docs),
            "retriever": service.CONFIG.get("retriever", "bm25")}


@app.get("/documents")
def documents(user: str = Depends(require_user)):
    return service.list_documents()


@app.post("/documents")
def upload(file: UploadFile = File(...), user: str = Depends(require_user)):
    data = file.file.read(service.MAX_UPLOAD_BYTES + 1)
    try:
        return service.add_document(data, name=file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/query", response_model=QueryOut)
def query(body: QueryIn, user: str = Depends(require_user)):
    try:
        return service.answer(body.question, body.doc_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except service.Busy as e:
        raise HTTPException(status_code=429, detail=str(e))
    except Exception as e:
        log.exception("query failed")
        msg = str(e)
        if any(k in msg for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
            raise HTTPException(status_code=503, detail="The language-model service is busy or over its free limit. Try again in a minute.")
        raise HTTPException(status_code=500, detail="Internal error; see the server log.")

