from __future__ import annotations
from collections import defaultdict
from decimal import Decimal
from difflib import SequenceMatcher
from typing import Iterable

from .models import Expense, Invoice, ReconciliationMatch, ReconciliationResult


class InvoiceReconciliationAgent:
    """Agent for intelligent invoice and expense reconciliation."""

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
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()

    @staticmethod
    def _amount_similarity(a: Decimal, b: Decimal) -> float:
        if a == 0 or b == 0:
            return 0.0
        ratio = min(a, b) / max(a, b)
        return float(ratio)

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
