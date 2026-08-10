from __future__ import annotations
import csv
from collections import defaultdict
from decimal import Decimal
from difflib import SequenceMatcher
from pathlib import Path
from typing import Iterable

from .models import (
    DocumentRecord,
    DocumentType,
    Expense,
    ExceptionRecord,
    HumanReviewItem,
    Invoice,
    PurchaseOrder,
    ReconciliationMatch,
    ReconciliationResult,
    VendorEmailDraft,
)


class InvoiceReconciliationAgent:
    """Agent for intelligent invoice, receipt, and statement reconciliation."""

    def __init__(self, fuzzy_threshold: float = 0.7):
        self.fuzzy_threshold = fuzzy_threshold

    def reconcile(
        self,
        invoices: Iterable[Invoice],
        expenses: Iterable[Expense],
    ) -> ReconciliationResult:
        invoices = list(invoices)
        expenses = list(expenses)
        matches: list[ReconciliationMatch] = []
        unmatched_invoices = invoices.copy()
        unmatched_expenses = expenses.copy()

        vendor_index: dict[str, list[Expense]] = defaultdict(list)
        for expense in expenses:
            vendor_index[expense.vendor.lower()].append(expense)

        for invoice in invoices:
            candidate_expenses = vendor_index.get(invoice.vendor.lower(), [])
            if not candidate_expenses:
                candidate_expenses = expenses
            best_match = self._score_invoice_expense(invoice, candidate_expenses)
            if best_match is None:
                continue

            expense, matched_amount, confidence = best_match
            if confidence >= self.fuzzy_threshold:
                matches.append(
                    ReconciliationMatch(
                        invoice_id=invoice.id,
                        expense_id=expense.id,
                        matched_amount=matched_amount,
                        confidence=confidence,
                    )
                )
                if invoice in unmatched_invoices:
                    unmatched_invoices.remove(invoice)
                if expense in unmatched_expenses:
                    unmatched_expenses.remove(expense)

        notes = self._generate_notes(matches, unmatched_invoices, unmatched_expenses)

        return ReconciliationResult(
            invoice_count=len(invoices),
            expense_count=len(expenses),
            matches=matches,
            unmatched_invoices=unmatched_invoices,
            unmatched_expenses=unmatched_expenses,
            notes=notes,
        )

    def ingest_documents(self, file_paths: Iterable[str]) -> list[DocumentRecord]:
        return [self._ingest_document(path) for path in list(file_paths)]

    def match_against_purchase_orders(
        self,
        purchase_orders: Iterable[PurchaseOrder],
        documents: Iterable[DocumentRecord | str],
    ) -> ReconciliationResult:
        purchase_orders = list(purchase_orders)
        normalized_documents = [
            document if isinstance(document, DocumentRecord) else self._ingest_document(document)
            for document in documents
        ]

        matches: list[ReconciliationMatch] = []
        exceptions: list[ExceptionRecord] = []
        human_review_items: list[HumanReviewItem] = []
        vendor_email_drafts: list[VendorEmailDraft] = []
        assigned_documents: set[str] = set()
        matched_count = 0

        for purchase_order in purchase_orders:
            vendor_score = 0.0
            matched_for_po = 0
            for document in normalized_documents:
                if document.path in assigned_documents:
                    continue

                vendor_score = self._fuzzy_similarity(purchase_order.vendor, document.vendor)
                reference_match = self._reference_matches(purchase_order, document)
                amount_matches = self._amount_matches(purchase_order.amount, document.amount)

                if reference_match and vendor_score >= 0.7:
                    if document.amount is None:
                        human_review_items.append(
                            HumanReviewItem(
                                document_path=document.path,
                                reason="Uncertain match because the document is missing an amount for approval.",
                                purchase_order_id=purchase_order.id,
                            )
                        )
                        assigned_documents.add(document.path)
                        continue

                    if amount_matches:
                        matches.append(
                            ReconciliationMatch(
                                invoice_id=purchase_order.id,
                                expense_id=document.path,
                                matched_amount=document.amount or purchase_order.amount,
                                confidence=round(max(vendor_score, 0.75), 2),
                            )
                        )
                        matched_count += 1
                        matched_for_po += 1
                        assigned_documents.add(document.path)
                        continue

                    exception = ExceptionRecord(
                        issue_type="mismatch",
                        explanation=(
                            f"This is an amount mismatch for {document.path}. "
                            f"Purchase order total is {purchase_order.amount}, while the document shows {document.amount}."
                        ),
                        document_path=document.path,
                        purchase_order_id=purchase_order.id,
                        requires_human_review=True,
                        confidence=round(vendor_score, 2),
                    )
                    exceptions.append(exception)
                    vendor_email_drafts.append(
                        VendorEmailDraft(
                            vendor=document.vendor or purchase_order.vendor,
                            subject=f"Follow-up on disputed items for {purchase_order.id}",
                            body=(
                                f"Hello {document.vendor or purchase_order.vendor},\n\n"
                                f"We are raising a dispute for the amount on purchase order {purchase_order.id}. "
                                f"The purchase order total is {purchase_order.amount} {purchase_order.currency}, "
                                f"but the document we received shows {document.amount} {document.currency}. "
                                f"Please review and confirm the correct amount.\n\n"
                                f"Thank you,\nAccounts Payable"
                            ),
                        )
                    )
                    assigned_documents.add(document.path)
                    continue

                if vendor_score >= 0.7 and document.amount is not None and not amount_matches:
                    exception = ExceptionRecord(
                        issue_type="mismatch",
                        explanation=(
                            f"The document looks related to {purchase_order.id} but the amount differs from the purchase order."
                        ),
                        document_path=document.path,
                        purchase_order_id=purchase_order.id,
                        requires_human_review=True,
                        confidence=round(vendor_score, 2),
                    )
                    exceptions.append(exception)
                    vendor_email_drafts.append(
                        VendorEmailDraft(
                            vendor=document.vendor or purchase_order.vendor,
                            subject=f"Follow-up on disputed items for {purchase_order.id}",
                            body=(
                                f"Hello {document.vendor or purchase_order.vendor},\n\n"
                                f"We are raising a dispute for the amount on purchase order {purchase_order.id}. "
                                f"Please review the discrepancy and confirm the correct amount.\n\n"
                                f"Thank you,\nAccounts Payable"
                            ),
                        )
                    )
                    assigned_documents.add(document.path)
                    continue

                if vendor_score >= 0.7 and document.amount is None:
                    human_review_items.append(
                        HumanReviewItem(
                            document_path=document.path,
                            reason="Uncertain match because the document is missing an amount for approval.",
                            purchase_order_id=purchase_order.id,
                        )
                    )
                    assigned_documents.add(document.path)
                    continue

                if reference_match and vendor_score < 0.7:
                    human_review_items.append(
                        HumanReviewItem(
                            document_path=document.path,
                            reason="Uncertain match because the vendor name does not closely align with the purchase order.",
                            purchase_order_id=purchase_order.id,
                        )
                    )
                    assigned_documents.add(document.path)
                    continue

                if matched_for_po > 0 and vendor_score >= 0.7 and reference_match:
                    exception = ExceptionRecord(
                        issue_type="duplicate",
                        explanation=(
                            f"The document appears to be a duplicate for {purchase_order.id} because it matches an already-accepted document."
                        ),
                        document_path=document.path,
                        purchase_order_id=purchase_order.id,
                        requires_human_review=False,
                        confidence=round(vendor_score, 2),
                    )
                    exceptions.append(exception)
                    assigned_documents.add(document.path)

        notes = self._generate_three_way_notes(matches, exceptions, human_review_items)

        return ReconciliationResult(
            invoice_count=len(purchase_orders),
            expense_count=len(normalized_documents),
            matches=matches,
            unmatched_invoices=[],
            unmatched_expenses=[],
            notes=notes,
            matched_count=matched_count,
            exceptions=exceptions,
            human_review_items=human_review_items,
            vendor_email_drafts=vendor_email_drafts,
        )

    def _ingest_document(self, path: str) -> DocumentRecord:
        candidate = Path(path)
        lower_name = candidate.name.lower()

        if candidate.suffix.lower() == ".csv":
            return self._ingest_csv(candidate)

        document_type = DocumentType.invoice
        if "receipt" in lower_name:
            document_type = DocumentType.receipt
        elif "bank" in lower_name or "statement" in lower_name:
            document_type = DocumentType.bank_statement

        return DocumentRecord(
            path=str(candidate),
            document_type=document_type,
            vendor="Unknown",
            amount=None,
            reference=None,
            description=f"Imported {candidate.suffix or 'document'}",
            extracted_text=f"Placeholder ingestion for {candidate.name}",
        )

    def _ingest_csv(self, path: Path) -> DocumentRecord:
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except (FileNotFoundError, OSError):
            return DocumentRecord(path=str(path), document_type=DocumentType.invoice, vendor="Unknown", amount=None)

        if not rows:
            return DocumentRecord(path=str(path), document_type=DocumentType.invoice, vendor="Unknown", amount=None)

        row = rows[0]
        amount = self._parse_amount(row.get("amount") or row.get("total") or row.get("value"))
        reference = row.get("reference") or row.get("po") or row.get("purchase_order")
        vendor = row.get("vendor") or row.get("supplier") or row.get("name") or "Unknown"
        document_type = DocumentType.invoice
        if "receipt" in path.name.lower():
            document_type = DocumentType.receipt
        elif "bank" in path.name.lower() or "statement" in path.name.lower():
            document_type = DocumentType.bank_statement

        return DocumentRecord(
            path=str(path),
            document_type=document_type,
            vendor=vendor,
            amount=amount,
            reference=reference,
            description="Imported from CSV",
            extracted_text=", ".join(value for value in row.values() if value),
        )

    def _score_invoice_expense(
        self,
        invoice: Invoice,
        candidate_expenses: list[Expense],
    ) -> tuple[Expense, Decimal, float] | None:
        best_candidate = None
        best_score = 0.0
        best_amount = Decimal("0")

        for expense in candidate_expenses:
            vendor_score = self._fuzzy_similarity(invoice.vendor, expense.vendor)
            amount_score = self._amount_similarity(invoice.amount, expense.amount)
            combined_confidence = (vendor_score * 0.6) + (amount_score * 0.4)

            if combined_confidence > best_score:
                best_score = combined_confidence
                best_candidate = expense
                best_amount = min(invoice.amount, expense.amount)

        if best_candidate is None:
            return None

        return best_candidate, best_amount, round(best_score, 2)

    @staticmethod
    def _fuzzy_similarity(a: str, b: str) -> float:
        if not a or not b:
            return 0.0
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()

    @staticmethod
    def _amount_similarity(a: Decimal, b: Decimal) -> float:
        if a == 0 or b == 0:
            return 0.0
        ratio = min(a, b) / max(a, b)
        return float(ratio)

    @staticmethod
    def _reference_matches(purchase_order: PurchaseOrder, document: DocumentRecord) -> bool:
        if not purchase_order.reference or not document.reference:
            return False
        return purchase_order.reference.lower() in document.reference.lower() or document.reference.lower() in purchase_order.reference.lower()

    @staticmethod
    def _amount_matches(expected_amount: Decimal, observed_amount: Decimal | None) -> bool:
        if observed_amount is None:
            return False
        return observed_amount == expected_amount

    @staticmethod
    def _parse_amount(raw_value: object | None) -> Decimal | None:
        if raw_value is None:
            return None
        if isinstance(raw_value, Decimal):
            return raw_value
        if isinstance(raw_value, (int, float)):
            return Decimal(str(raw_value))
        text = str(raw_value).strip()
        if not text:
            return None
        try:
            return Decimal(text.replace(",", ""))
        except Exception:
            return None

    @staticmethod
    def _generate_notes(
        matches: list[ReconciliationMatch],
        unmatched_invoices: list[Invoice],
        unmatched_expenses: list[Expense],
    ) -> str:
        note_lines = [
            f"Found {len(matches)} matched pairs.",
            f"Unmatched invoices: {len(unmatched_invoices)}.",
            f"Unmatched expenses: {len(unmatched_expenses)}.",
        ]
        if unmatched_invoices:
            note_lines.append("Review unmatched invoices for missing payments or supplier issues.")
        if unmatched_expenses:
            note_lines.append("Review unmatched expenses for vendor credit or duplicate records.")
        return "\n".join(note_lines)

    @staticmethod
    def _generate_three_way_notes(
        matches: list[ReconciliationMatch],
        exceptions: list[ExceptionRecord],
        human_review_items: list[HumanReviewItem],
    ) -> str:
        note_lines = [
            f"Matched documents: {len(matches)}.",
            f"Exceptions identified: {len(exceptions)}.",
            f"Items sent for human review: {len(human_review_items)}.",
        ]
        if exceptions:
            note_lines.append("Review exceptions for mismatches or duplicate submissions.")
        if human_review_items:
            note_lines.append("Uncertain cases require manual approval before posting.")
        return "\n".join(note_lines)
