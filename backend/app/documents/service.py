"""Store a document as embedded chunks, find the chunks closest to a question, and answer from them.

Embedding and model calls happen outside database transactions. Row-level security keeps every search
inside the caller's organization; the model only ever sees the excerpts that were found.
"""

import uuid
from dataclasses import dataclass, field

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.ask.llm import Analyst
from app.categorize.masking import mask, pseudonyms, unmask
from app.deps import open_org
from app.documents.embed import Embedder
from app.documents.extract import UnreadableDocument, chunk_pages
from app.models import Document, DocumentChunk

MAX_CHUNKS = 400
MAX_INVOICE_CHARS = 20_000
SEARCH_LIMIT = 5


@dataclass
class Hit:
    document_id: str
    filename: str
    page: int
    content: str
    score: float  # cosine similarity, 1 is identical


@dataclass
class DocumentAnswer:
    status: str  # 'ok', 'unanswerable' or 'empty' (no documents to search)
    answer: str | None = None
    sources: list[Hit] = field(default_factory=list)


def store(
    user_id: uuid.UUID, org_id: uuid.UUID, filename: str, pages: list[str], embedder: Embedder
) -> Document:
    chunks = chunk_pages(pages)
    if not chunks:
        raise UnreadableDocument("Belgede okunabilir metin yok. Taranmış (resim) PDF'ler desteklenmiyor.")
    if len(chunks) > MAX_CHUNKS:
        raise UnreadableDocument("Belge çok uzun.")
    vectors = embedder.embed([chunk.content for chunk in chunks])
    with open_org(user_id, org_id) as context:
        if context.role != "owner":  # checked again: the role may have changed while embedding
            raise HTTPException(403, "Owner role required")
        document = Document(org_id=org_id, filename=filename[:255], pages=len(pages), chunks=len(chunks))
        context.session.add(document)
        context.session.flush()
        context.session.add_all(
            DocumentChunk(org_id=org_id, document_id=document.id, ordinal=n, page=chunk.page,
                          content=chunk.content, embedding=vector)
            for n, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
        )
        context.session.flush()
        context.session.expunge(document)
    return document


def search(session: Session, vector: list[float], limit: int = SEARCH_LIMIT) -> list[Hit]:
    """Nearest chunks by cosine distance. RLS has already narrowed the rows to one organization."""
    # The HNSW index is searched before RLS filters rows; keep scanning until enough visible rows are found.
    session.execute(text("select set_config('hnsw.iterative_scan', 'relaxed_order', true)"))
    distance = DocumentChunk.embedding.cosine_distance(vector)
    rows = session.execute(
        select(DocumentChunk.document_id, Document.filename, DocumentChunk.page, DocumentChunk.content, distance)
        .join(Document, (Document.org_id == DocumentChunk.org_id) & (Document.id == DocumentChunk.document_id))
        .order_by(distance)
        .limit(limit)
    )
    hits = [Hit(str(doc), name, page, content, round(1 - float(d), 3)) for doc, name, page, content, d in rows]
    return sorted(hits, key=lambda hit: -hit.score)  # relaxed_order can return them slightly out of order


def find(user_id: uuid.UUID, org_id: uuid.UUID, query: str, embedder: Embedder) -> list[Hit]:
    [vector] = embedder.embed([query])
    with open_org(user_id, org_id) as context:
        return search(context.session, vector)


def read_invoice(
    user_id: uuid.UUID, org_id: uuid.UUID, document_id: uuid.UUID, analyst: Analyst
) -> dict[str, str | None]:
    """Fields proposed from a stored document. Nothing is saved; the owner confirms them as an invoice."""
    with open_org(user_id, org_id) as context:
        chunks = context.session.scalars(
            select(DocumentChunk.content)
            .where(DocumentChunk.org_id == org_id, DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.ordinal)
        ).all()
        names = pseudonyms(context.session, org_id)
    if not chunks:
        raise HTTPException(404, "Document not found")
    content = "\n".join(chunks)  # neighbouring chunks overlap a little, which does no harm here
    if len(content) > MAX_INVOICE_CHARS:  # refused rather than cut: the total is often on the last page
        raise HTTPException(422, "Belge bir fatura için çok uzun.")
    fields = analyst.read_invoice(mask(content, names))
    if fields is None:
        raise HTTPException(422, "Belgede fatura bulunamadı.")
    if fields["vendor"]:
        fields = {**fields, "vendor": unmask(fields["vendor"], {p: n for n, p in names.items()})}
    return fields


def answer(
    user_id: uuid.UUID, org_id: uuid.UUID, question: str, embedder: Embedder, analyst: Analyst
) -> DocumentAnswer:
    [vector] = embedder.embed([question])
    with open_org(user_id, org_id) as context:
        hits = search(context.session, vector)
        names = pseudonyms(context.session, org_id)
    if not hits:
        return DocumentAnswer("empty")
    real = {pseudonym: name for name, pseudonym in names.items()}
    excerpts = [
        {"number": n, "document": mask(hit.filename, names), "page": hit.page, "text": mask(hit.content, names)}
        for n, hit in enumerate(hits, start=1)
    ]
    reply = analyst.answer_documents(mask(question, names), excerpts)
    if reply is None:
        return DocumentAnswer("unanswerable", sources=hits)
    text_, cited = reply
    sources = [hits[n - 1] for n in sorted(set(cited)) if 1 <= n <= len(hits)] or hits
    return DocumentAnswer("ok", unmask(text_, real), sources)


def listing(session: Session) -> list[Document]:
    return list(session.scalars(select(Document).order_by(Document.created_at.desc())))
