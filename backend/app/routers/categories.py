from fastapi import APIRouter

from app.categorize.defaults import ensure_categories
from app.deps import Org

router = APIRouter(tags=["categories"])


@router.get("/categories")
def list_categories(context: Org) -> list[dict]:
    return [{"id": str(c.id), "name": c.name, "kind": c.kind}
            for c in ensure_categories(context.session, context.org_id)]
