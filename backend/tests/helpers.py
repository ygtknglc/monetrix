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
