from datetime import date
from decimal import Decimal

from invoice_agent.core import InvoiceReconciliationAgent
from invoice_agent.models import Expense, Invoice


def test_reconcile_matching_vendor_and_amount():
    agent = InvoiceReconciliationAgent(fuzzy_threshold=0.7)
    invoices = [
        Invoice(id="INV-001", vendor="Acme Corp", due_date=date(2026, 8, 31), amount=Decimal("100.00"), currency="USD"),
    ]
    expenses = [
        Expense(id="EXP-001", vendor="Acme Corporation", expense_date=date(2026, 8, 30), amount=Decimal("100.00"), currency="USD"),
    ]

    result = agent.reconcile(invoices, expenses)

    assert result.invoice_count == 1
    assert result.expense_count == 1
    assert len(result.matches) == 1
    assert result.matches[0].invoice_id == "INV-001"
    assert result.matches[0].expense_id == "EXP-001"


def test_reconcile_unmatched_invoice():
    agent = InvoiceReconciliationAgent(fuzzy_threshold=0.9)
    invoices = [
        Invoice(id="INV-001", vendor="Acme Corp", due_date=date(2026, 8, 31), amount=Decimal("100.00"), currency="USD"),
    ]
    expenses = [
        Expense(id="EXP-001", vendor="Beta Labs", expense_date=date(2026, 8, 30), amount=Decimal("100.00"), currency="USD"),
    ]

    result = agent.reconcile(invoices, expenses)

    assert len(result.matches) == 0
    assert len(result.unmatched_invoices) == 1
    assert len(result.unmatched_expenses) == 1
