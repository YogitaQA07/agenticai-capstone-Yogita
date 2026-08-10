from __future__ import annotations
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, PositiveInt


class DocumentType(str, Enum):
    invoice = "invoice"
    expense = "expense"


class Invoice(BaseModel):
    id: str = Field(..., description="Unique invoice identifier")
    vendor: str
    due_date: date
    amount: Decimal
    currency: str = "USD"
    description: Optional[str] = None


class Expense(BaseModel):
    id: str = Field(..., description="Unique expense record identifier")
    vendor: str
    expense_date: date
    amount: Decimal
    currency: str = "USD"
    category: Optional[str] = None
    description: Optional[str] = None


class ReconciliationMatch(BaseModel):
    invoice_id: str
    expense_id: str
    matched_amount: Decimal
    confidence: float


class ReconciliationResult(BaseModel):
    invoice_count: int
    expense_count: int
    matches: list[ReconciliationMatch]
    unmatched_invoices: list[Invoice]
    unmatched_expenses: list[Expense]
    notes: Optional[str] = None
