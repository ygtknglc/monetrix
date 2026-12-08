import json

PASSWORD = "correct-horse-battery"
MAPPING = {"header_row": 1, "date": "Tarih", "date_format": "dmy", "description": "Açıklama",
           "decimal": ",", "amount": "Tutar", "counterparty": "Karşı Taraf"}


def register(client, email, org):
    body = client.post("/auth/register", json={"email": email, "password": PASSWORD, "org_name": org}).json()
    return {"Authorization": f"Bearer {body['token']}", "X-Org-Id": body["org_id"]}


def add_viewer(client, owner, email="v@x.com"):
    viewer = register(client, email, "V")
    client.post("/members", headers=owner, json={"email": email, "role": "viewer"})
    return {**viewer, "X-Org-Id": owner["X-Org-Id"]}


def new_account(client, headers, opening="0"):
    return client.post("/accounts", headers=headers, json={"name": "Main", "opening_balance": opening}).json()["id"]


def statement(*rows):
    """rows: (date, description, amount, counterparty)"""
    lines = ["Tarih;Açıklama;Tutar;Karşı Taraf"] + [";".join(row) for row in rows]
    return "\n".join(lines).encode()


def upload(client, headers, account_id, data, mapping=MAPPING, filename="s.csv"):
    return client.post(f"/accounts/{account_id}/uploads", headers=headers,
                       files={"file": (filename, data)}, data={"mapping": json.dumps(mapping)})


def pdf(*pages):
    """A minimal PDF with one line of plain ASCII text per page; an empty string makes a page without text."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for page in pages:
        escaped = page.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 10 Tf 20 800 Td ({escaped}) Tj ET" if page else ""
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        content = len(objects)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {content} 0 R "
                       f"/Resources << /Font << /F1 3 0 R >> >> >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out.encode("latin-1")))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(out.encode("latin-1"))
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode("latin-1")
