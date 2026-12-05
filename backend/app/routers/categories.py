from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app import ratelimit
from app.categorize.defaults import ensure_categories
from app.categorize.llm import Categorizer, LLMError, get_categorizer
from app.categorize.service import categorize_pending
from app.deps import Identity, Org, identity, open_org

router = APIRouter(tags=["categories"])


@router.get("/categories")
def list_categories(context: Org) -> list[dict]:
    return [{"id": str(c.id), "name": c.name, "kind": c.kind}
            for c in ensure_categories(context.session, context.org_id)]


@router.post("/categorize")
def categorize(
    who: Annotated[Identity, Depends(identity)],
    categorizer: Annotated[Categorizer | None, Depends(get_categorizer)],
) -> dict:
    # Not the Org dependency: that would keep a transaction open during the model call.
    with open_org(who.user_id, who.org_id) as context:
        if context.role != "owner":
            raise HTTPException(403, "Owner role required")
    if categorizer is None:
        raise HTTPException(503, "Yapay zekâ anahtarı yapılandırılmamış")
    if not ratelimit.questions.allow(f"{who.user_id}:{who.org_id}"):
        window = int(ratelimit.questions.window_s)
        raise HTTPException(429, "Çok fazla istek gönderdiniz. Bir dakika bekleyin.", headers={"Retry-After": str(window)})
    try:
        return categorize_pending(who.user_id, who.org_id, categorizer)
    except LLMError:
        raise HTTPException(502, "Yapay zekâ servisine ulaşılamadı") from None
