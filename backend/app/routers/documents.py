import uuid
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete

from app import ratelimit
from app.ask.llm import Analyst, get_analyst
from app.categorize.llm import LLMError
from app.deps import Identity, Org, Owner, identity, open_org
from app.documents import service
from app.documents.embed import Embedder, EmbeddingUnavailable, get_embedder
from app.documents.extract import UnreadableDocument, read_pages, tesseract
from app.models import Document

MAX_BYTES = 10 * 1024 * 1024
router = APIRouter(tags=["documents"])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500, pattern=r"^[^\x00]*$")]


class QueryIn(BaseModel):
    query: Text


class QuestionIn(BaseModel):
    question: Text


def _embedding_unavailable() -> HTTPException:
    return HTTPException(503, "Embedding model is not available")


def _shown(document: Document) -> dict:
    return {"id": str(document.id), "filename": document.filename, "pages": document.pages,
            "chunks": document.chunks, "created_at": document.created_at.isoformat() if document.created_at else None}


def _limit(who: Identity) -> None:
    if not ratelimit.questions.allow(f"{who.user_id}:{who.org_id}"):
        window = int(ratelimit.questions.window_s)
        raise HTTPException(429, "Too many questions, wait a minute", headers={"Retry-After": str(window)})


def _require_owner(who: Identity) -> None:
    with open_org(who.user_id, who.org_id) as context:  # strangers are refused before anything else happens
        if context.role != "owner":
            raise HTTPException(403, "Owner role required")


@router.get("/documents")
def list_documents(context: Org) -> list[dict]:
    return [_shown(document) for document in service.listing(context.session)]


@router.post("/documents", status_code=201)
def upload_document(
    who: Annotated[Identity, Depends(identity)],  # not Owner: no transaction while the model embeds
    embedder: Annotated[Embedder, Depends(get_embedder)],
    file: Annotated[UploadFile, File()],
) -> dict:
    _require_owner(who)
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Belge en fazla 10 MB olabilir")
    try:
        pages = read_pages(data, ocr=tesseract())
        document = service.store(who.user_id, who.org_id, file.filename or "belge.pdf", pages, embedder)
    except UnreadableDocument as error:
        raise HTTPException(422, str(error)) from None
    except EmbeddingUnavailable:
        raise _embedding_unavailable() from None
    with open_org(who.user_id, who.org_id) as context:
        stored = context.session.get(Document, document.id)
        return _shown(stored)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, context: Owner) -> None:
    deleted = context.session.execute(delete(Document).where(Document.id == document_id))
    if deleted.rowcount == 0:
        raise HTTPException(404, "Document not found")


@router.post("/documents/{document_id}/read-invoice")
def read_invoice(
    document_id: uuid.UUID,
    who: Annotated[Identity, Depends(identity)],  # not Owner: no transaction while the model reads
    analyst: Annotated[Analyst | None, Depends(get_analyst)],
) -> dict:
    _require_owner(who)
    if analyst is None:
        raise HTTPException(503, "LLM is not configured")
    _limit(who)
    try:
        return service.read_invoice(who.user_id, who.org_id, document_id, analyst)
    except LLMError:
        raise HTTPException(502, "The model could not answer") from None


@router.post("/documents/search")
def search_documents(
    body: QueryIn,
    who: Annotated[Identity, Depends(identity)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
) -> dict:
    with open_org(who.user_id, who.org_id):
        pass
    try:
        hits = service.find(who.user_id, who.org_id, body.query, embedder)
    except EmbeddingUnavailable:
        raise _embedding_unavailable() from None
    return {"hits": [asdict(hit) for hit in hits]}


@router.post("/documents/ask")
def ask_documents(
    body: QuestionIn,
    who: Annotated[Identity, Depends(identity)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    analyst: Annotated[Analyst | None, Depends(get_analyst)],
) -> dict:
    with open_org(who.user_id, who.org_id):
        pass
    if analyst is None:
        raise HTTPException(503, "LLM is not configured")
    _limit(who)
    try:
        return asdict(service.answer(who.user_id, who.org_id, body.question, embedder, analyst))
    except EmbeddingUnavailable:
        raise _embedding_unavailable() from None
    except LLMError:
        raise HTTPException(502, "The model could not answer") from None
