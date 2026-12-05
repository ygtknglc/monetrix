import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import aliased

from app import ratelimit
from app.ask.llm import Analyst, get_analyst
from app.categorize.llm import LLMError
from app.categorize.masking import mask, pseudonyms, unmask
from app.deps import Identity, Language, Org, OrgContext, Owner, identity, open_org
from app.insights.scan import scan
from app.models import Anomaly, Category, Counterparty, Transaction

router = APIRouter(prefix="/anomalies", tags=["anomalies"])


def _query(org_id: uuid.UUID):
    related = aliased(Transaction)
    return (
        select(Anomaly, Transaction, Counterparty.name, Category.name, related.booked_on)
        .join(Transaction, Transaction.id == Anomaly.transaction_id)
        .outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .outerjoin(related, related.id == Anomaly.related_transaction_id)
        .where(Anomaly.org_id == org_id)
        .order_by(Anomaly.dismissed, Transaction.booked_on.desc(), Anomaly.kind, Anomaly.id)
    )


@router.get("")
def list_anomalies(context: Org, language: Language) -> list[dict]:
    return [
        {
            "id": anomaly.id, "kind": anomaly.kind, "baseline": str(anomaly.baseline), "score": str(anomaly.score),
            "dismissed": anomaly.dismissed, "related_booked_on": related_on,
            "explanation": anomaly.explanation if anomaly.explanation_lang == language else None,
            "transaction": {
                "id": transaction.id, "booked_on": transaction.booked_on, "amount": str(transaction.amount),
                "description": transaction.description, "counterparty": counterparty, "category": category,
            },
        }
        for anomaly, transaction, counterparty, category, related_on in context.session.execute(_query(context.org_id))
    ]


@router.post("/scan")
def rescan(context: Owner) -> dict:
    return {"open": scan(context.session, context.org_id)}


class AnomalyPatch(BaseModel):
    dismissed: bool


def _get(context: OrgContext, anomaly_id: uuid.UUID) -> Anomaly:
    anomaly = context.session.scalar(
        select(Anomaly).where(Anomaly.id == anomaly_id, Anomaly.org_id == context.org_id)
    )
    if anomaly is None:
        raise HTTPException(404, "Anomaly not found")
    return anomaly


@router.patch("/{anomaly_id}")
def update(anomaly_id: uuid.UUID, body: AnomalyPatch, context: Owner) -> dict:
    _get(context, anomaly_id).dismissed = body.dismissed
    return {"dismissed": body.dismissed}


@router.post("/{anomaly_id}/explain")
def explain(
    anomaly_id: uuid.UUID,
    who: Annotated[Identity, Depends(identity)],  # not Org: no transaction during the model call
    analyst: Annotated[Analyst | None, Depends(get_analyst)],
    language: Language,
) -> dict:
    with open_org(who.user_id, who.org_id) as context:
        if context.role != "owner":
            raise HTTPException(403, "Owner role required")
        anomaly = _get(context, anomaly_id)
        if anomaly.explanation and anomaly.explanation_lang == language:
            return {"explanation": anomaly.explanation}
        _, transaction, counterparty, category, related_on = context.session.execute(
            _query(who.org_id).where(Anomaly.id == anomaly_id)
        ).one()
        names = pseudonyms(context.session, who.org_id)
        basis = (anomaly.baseline, anomaly.related_transaction_id)  # what the model is told
        facts = {
            "kind": anomaly.kind, "date": transaction.booked_on.isoformat(), "amount": str(transaction.amount),
            "usual_amount": str(anomaly.baseline), "category": category,
            "description": mask(transaction.description, names), "counterparty": names.get(counterparty),
            "same_payment_on": related_on.isoformat() if related_on else None,
        }
    if analyst is None:
        raise HTTPException(503, "LLM is not configured")
    if not ratelimit.questions.allow(f"{who.user_id}:{who.org_id}"):
        window = int(ratelimit.questions.window_s)
        raise HTTPException(429, "Too many model requests, wait a minute", headers={"Retry-After": str(window)})
    try:
        text = analyst.explain_anomaly(facts)
    except LLMError:
        raise HTTPException(502, "The model could not answer") from None
    text = unmask(text, {pseudonym: name for name, pseudonym in names.items()}).replace("\x00", "")
    with open_org(who.user_id, who.org_id) as context:
        anomaly = _get(context, anomaly_id)
        related = anomaly.related_transaction_id
        if (anomaly.baseline, related) != basis:
            raise HTTPException(409, "Bulgu bu sırada değişti. Yeniden deneyin.")
        anomaly.explanation, anomaly.explanation_lang = text, language
    return {"explanation": text}
