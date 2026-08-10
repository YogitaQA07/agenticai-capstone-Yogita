from datetime import date
from decimal import Decimal

from .core import InvoiceReconciliationAgent
from .models import Expense, Invoice


def main() -> None:
    agent = InvoiceReconciliationAgent(fuzzy_threshold=0.75)

    invoices = [
        Invoice(id="INV-001", vendor="Acme Corp", due_date=date(2026, 8, 31), amount=Decimal("1500.00"), currency="USD", description="Cloud services"),
        Invoice(id="INV-002", vendor="Beta Labs", due_date=date(2026, 9, 5), amount=Decimal("320.00"), currency="USD", description="Office supplies"),
    ]

    expenses = [
        Expense(id="EXP-101", vendor="Acme Corporation", expense_date=date(2026, 8, 29), amount=Decimal("1499.99"), currency="USD", category="IT", description="Cloud subscription"),
        Expense(id="EXP-102", vendor="Beta Labs", expense_date=date(2026, 9, 1), amount=Decimal("320.00"), currency="USD", category="Supplies", description="Printer paper"),
    ]

    result = agent.reconcile(invoices, expenses)

    print(result.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
