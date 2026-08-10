from decimal import Decimal
from pathlib import Path

from invoice_agent.core import InvoiceReconciliationAgent
from invoice_agent.models import DocumentRecord, DocumentType, PurchaseOrder


def test_three_way_match_flags_mismatch_and_drafts_email(tmp_path: Path) -> None:
    agent = InvoiceReconciliationAgent(fuzzy_threshold=0.7)

    po = PurchaseOrder(
        id="PO-100",
        vendor="Acme Corp",
        amount=Decimal("100.00"),
        currency="USD",
        reference="PO-100",
    )

    csv_path = tmp_path / "invoice.csv"
    csv_path.write_text("vendor,amount,reference\nAcme Corporation,100.00,PO-100\n", encoding="utf-8")

    receipt_path = tmp_path / "receipt.png"
    receipt_path.write_bytes(b"placeholder-image")

    documents = [
        DocumentRecord(path=str(csv_path), document_type=DocumentType.invoice, vendor="Acme Corporation", amount=Decimal("100.00"), reference="PO-100"),
        DocumentRecord(path=str(receipt_path), document_type=DocumentType.receipt, vendor="Acme Corp", amount=Decimal("95.00"), reference="PO-100"),
    ]

    result = agent.match_against_purchase_orders([po], documents)

    assert result.matched_count == 1
    assert len(result.exceptions) == 1
    assert result.exceptions[0].issue_type == "mismatch"
    assert "mismatch" in result.exceptions[0].explanation.lower()
    assert result.exceptions[0].requires_human_review is True
    assert len(result.vendor_email_drafts) == 1
    assert "dispute" in result.vendor_email_drafts[0].body.lower()


def test_three_way_match_routes_uncertain_case_to_human_review(tmp_path: Path) -> None:
    agent = InvoiceReconciliationAgent(fuzzy_threshold=0.7)

    po = PurchaseOrder(
        id="PO-200",
        vendor="Beta Labs",
        amount=Decimal("250.00"),
        currency="USD",
        reference="PO-200",
    )

    bank_statement_path = tmp_path / "statement.csv"
    bank_statement_path.write_text("vendor,amount,reference\nUnknown Vendor,240.00,PO-200\n", encoding="utf-8")

    result = agent.match_against_purchase_orders([po], [DocumentRecord(path=str(bank_statement_path), document_type=DocumentType.bank_statement, vendor="Unknown Vendor", amount=Decimal("240.00"), reference="PO-200")])

    assert result.matched_count == 0
    assert len(result.human_review_items) == 1
    assert result.human_review_items[0].reason.lower().startswith("uncertain")
