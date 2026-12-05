import uuid
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from app.deps import Owner
from app.ingest.importer import import_rows
from app.ingest.parse import Mapping, clean_text, column_names, parse_rows
from app.ingest.reader import UnreadableFile, read_rows
from app.routers.accounts import get_account

MAX_BYTES = 5 * 1024 * 1024
router = APIRouter(tags=["uploads"])


def _read(file: UploadFile) -> list[list[object]]:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Dosya en fazla 5 MB olabilir")
    try:
        return read_rows(data, file.filename or "")
    except UnreadableFile as error:
        raise HTTPException(422, str(error)) from None


@router.post("/uploads/preview")
def preview(context: Owner, file: Annotated[UploadFile, File()], header_row: Annotated[int, Form(ge=1, le=50)] = 1) -> dict:
    rows = _read(file)
    try:
        columns = column_names(rows, header_row)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    sample = rows[header_row : header_row + 10]
    return {"columns": columns, "rows": [[clean_text(cell, 200) for cell in row] for row in sample]}


@router.post("/accounts/{account_id}/uploads", status_code=201)
def create_upload(
    account_id: uuid.UUID, context: Owner, file: Annotated[UploadFile, File()], mapping: Annotated[str, Form()]
) -> dict:
    account = get_account(context, account_id)
    try:
        parsed_mapping = Mapping.model_validate_json(mapping)
    except ValidationError:
        raise HTTPException(422, "Sütun eşleştirmesi geçersiz") from None
    rows = _read(file)
    try:
        parsed, errors = parse_rows(rows, parsed_mapping)
    except (ValueError, UnreadableFile) as error:
        raise HTTPException(422, str(error)) from None
    upload = import_rows(context.session, context.org_id, account.id, file.filename or "", parsed, errors)
    return {
        "id": str(upload.id), "imported": upload.imported, "skipped": upload.skipped, "failed": upload.failed,
        "errors": [asdict(error) for error in errors[:100]],
    }
