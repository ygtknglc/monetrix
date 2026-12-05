from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from app import ratelimit
from app.ask import service
from app.ask.llm import Analyst, get_analyst
from app.categorize.llm import LLMError
from app.deps import Identity, identity, open_org

router = APIRouter(tags=["ask"])


class QuestionIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500,
                                               pattern=r"^[^\x00]*$")]


@router.post("/ask")
def ask(
    body: QuestionIn,
    who: Annotated[Identity, Depends(identity)],  # not Org: no transaction during model calls
    analyst: Annotated[Analyst | None, Depends(get_analyst)],
) -> dict:
    with open_org(who.user_id, who.org_id):  # strangers are refused before anything else happens
        pass
    if analyst is None:
        raise HTTPException(503, "LLM is not configured")
    if not ratelimit.questions.allow(f"{who.user_id}:{who.org_id}"):
        window = int(ratelimit.questions.window_s)
        raise HTTPException(429, "Too many questions, wait a minute", headers={"Retry-After": str(window)})
    try:
        return asdict(service.ask(who.user_id, who.org_id, body.question, analyst))
    except LLMError:
        raise HTTPException(502, "The model could not answer") from None
