from __future__ import annotations
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    invoice = "invoice"
    receipt = "receipt"
    bank_statement = "bank_statement"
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


class PurchaseOrder(BaseModel):
    id: str
    vendor: str
    amount: Decimal
    currency: str = "USD"
    reference: Optional[str] = None
    description: Optional[str] = None


class DocumentRecord(BaseModel):
    path: str
    document_type: DocumentType
    vendor: str
    amount: Optional[Decimal] = None
    currency: str = "USD"
    reference: Optional[str] = None
    description: Optional[str] = None
    extracted_text: Optional[str] = None


class ReconciliationMatch(BaseModel):
    invoice_id: str
    expense_id: str
    matched_amount: Decimal
    confidence: float


class ExceptionRecord(BaseModel):
    issue_type: str
    explanation: str
    document_path: str
    purchase_order_id: Optional[str] = None
    requires_human_review: bool = False
    confidence: float = 0.0


class HumanReviewItem(BaseModel):
    document_path: str
    reason: str
    purchase_order_id: Optional[str] = None


class VendorEmailDraft(BaseModel):
    vendor: str
    subject: str
    body: str


class ReconciliationResult(BaseModel):
    invoice_count: int
    expense_count: int
    matches: list[ReconciliationMatch]
    unmatched_invoices: list[Invoice]
    unmatched_expenses: list[Expense]
    notes: Optional[str] = None
    matched_count: int = 0
    exceptions: list[ExceptionRecord] = Field(default_factory=list)
    human_review_items: list[HumanReviewItem] = Field(default_factory=list)
    vendor_email_drafts: list[VendorEmailDraft] = Field(default_factory=list)
