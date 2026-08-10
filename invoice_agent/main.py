from datetime import date
from decimal import Decimal

from .core import InvoiceReconciliationAgent
from .models import DocumentRecord, DocumentType, Expense, Invoice, PurchaseOrder


def main() -> None:
    agent = InvoiceReconciliationAgent(fuzzy_threshold=0.75)

    invoices = [
        Invoice(id="INV-001", vendor="Acme Corp", due_date=date(2026, 8, 31), amount=Decimal("1500.00"), currency="USD", description="Cloud services subscription"),
        Invoice(id="INV-002", vendor="Beta Labs", due_date=date(2026, 9, 5), amount=Decimal("320.00"), currency="USD", description="Office supplies delivery"),
        Invoice(id="INV-003", vendor="Northwind", due_date=date(2026, 9, 10), amount=Decimal("780.00"), currency="USD", description="Quarterly software license"),
    ]

    expenses = [
        Expense(id="EXP-101", vendor="Acme Corporation", expense_date=date(2026, 8, 29), amount=Decimal("1499.99"), currency="USD", category="IT", description="Cloud subscription"),
        Expense(id="EXP-102", vendor="Beta Labs", expense_date=date(2026, 9, 1), amount=Decimal("320.00"), currency="USD", category="Supplies", description="Printer paper"),
        Expense(id="EXP-103", vendor="Northwind", expense_date=date(2026, 9, 8), amount=Decimal("780.00"), currency="USD", category="Software", description="License renewal"),
    ]

    purchase_orders = [
        PurchaseOrder(id="PO-100", vendor="Acme Corp", amount=Decimal("1500.00"), currency="USD", reference="PO-100"),
        PurchaseOrder(id="PO-200", vendor="Northwind", amount=Decimal("780.00"), currency="USD", reference="PO-200"),
    ]
    documents = [
        DocumentRecord(path="invoice.pdf", document_type=DocumentType.invoice, vendor="Acme Corporation", amount=Decimal("1500.00"), reference="PO-100"),
        DocumentRecord(path="receipt-image.png", document_type=DocumentType.receipt, vendor="Acme Corp", amount=Decimal("1450.00"), reference="PO-100"),
        DocumentRecord(path="northwind-bank-statement.csv", document_type=DocumentType.bank_statement, vendor="Northwind", amount=Decimal("780.00"), reference="PO-200"),
    ]

    reconciliation_result = agent.reconcile(invoices, expenses)
    three_way_result = agent.match_against_purchase_orders(purchase_orders, documents)

    print("Invoice/expense reconciliation:")
    print(reconciliation_result.model_dump_json(indent=2, ensure_ascii=False))
    print("\nThree-way purchase-order matching:")
    print(three_way_result.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
