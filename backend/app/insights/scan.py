"""Run detection over an organization's transactions and bring the stored findings up to date."""

import re
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.categorize.rules import normalize
from app.insights.anomaly import Payment, detect
from app.models import Anomaly, Category, Counterparty, Transaction


def scan(session: Session, org_id: uuid.UUID) -> int:
    """Return the number of open findings.

    The user's dismissals are kept. A stored explanation is kept only while the facts behind it hold.
    """
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"anomalies:{org_id}", 0))))
    rows = session.execute(
        select(Transaction.id, Transaction.booked_on, Transaction.amount, Transaction.description,
               Category.name, Counterparty.normalized)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
        .where(Transaction.org_id == org_id, or_(Category.kind.is_(None), Category.kind != "transfer"))
        .order_by(Transaction.booked_on, Transaction.occurrence, Transaction.id)
    )
    payments = []
    for key, booked_on, amount, description, category, counterparty in rows:
        payee = counterparty or normalize(description)
        # numbers in a description (invoice, month) must not split one payee into many groups
        group = f"category:{category}" if category else f"payee:{counterparty or normalize(re.sub(r'[0-9]+', ' ', description))}"
        payments.append(Payment(key, booked_on, amount, group, payee))

    stored = {
        (a.transaction_id, a.kind): a for a in session.scalars(select(Anomaly).where(Anomaly.org_id == org_id))
    }
    open_findings = 0
    for finding in detect(payments):
        anomaly = stored.pop((finding.transaction_id, finding.kind), None)
        if anomaly is None:
            anomaly = Anomaly(org_id=org_id, transaction_id=finding.transaction_id, kind=finding.kind, dismissed=False)
            session.add(anomaly)
        elif (anomaly.baseline, anomaly.related_transaction_id) != (finding.baseline, finding.related_id):
            anomaly.explanation = None  # it quotes numbers that are no longer true
        anomaly.baseline, anomaly.score = finding.baseline, finding.score
        anomaly.related_transaction_id = finding.related_id
        open_findings += not anomaly.dismissed
    for gone in stored.values():
        session.delete(gone)
    session.flush()
    return open_findings
