"""
Pydantic models for type safety and validation
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class QueryTypeEnum(str, Enum):
    """Query types"""
    TRANSACTION_REJECTION = "Transaction Rejection"
    BANK_ACCOUNT_UPDATE = "Bank Account Update"
    CAPITAL_GAIN_STATEMENT = "Capital Gain Statement"
    GENERAL_INQUIRY = "General Inquiry"
    CONTACT_REQUEST = "Contact Request"
    LEGAL_HEIR_CLAIM = "Legal Heir Claim"
    UNKNOWN = "Unknown"


class UrgencyEnum(str, Enum):
    """Urgency levels"""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class ActionEnum(str, Enum):
    """Action types"""
    AUTO_REPLY = "Auto-Reply"
    ASK_INFO = "Ask Info"
    ESCALATE = "Escalate"


class ExtractedFields(BaseModel):
    """Extracted structured fields from email"""
    customer_name: Optional[str] = None
    folio_number: Optional[str] = None
    transaction_id: Optional[str] = None
    query_type: Optional[str] = None
    issue_summary: Optional[str] = None
    urgency: UrgencyEnum = UrgencyEnum.MEDIUM
    missing_information: List[str] = Field(default_factory=list)
    requires_human_intervention: bool = False
    phone_number: Optional[str] = None
    account_number: Optional[str] = None


class RawEmail(BaseModel):
    """Raw email as fetched from Outlook"""
    email_id: str
    subject: str
    body_html: Optional[str] = None
    body_text: Optional[str] = None
    sender_email: EmailStr
    sender_name: Optional[str] = None
    received_date: datetime
    is_unread: bool = True
    has_attachments: bool = False
    attachment_names: List[str] = Field(default_factory=list)


class PreprocessedEmail(BaseModel):
    """Preprocessed, cleaned email"""
    email_id: str
    subject: str
    body: str
    sender_email: str
    sender_name: Optional[str] = None
    received_date: datetime
    language: str = "en"


class ClassificationResult(BaseModel):
    """Classification results"""
    query_type: QueryTypeEnum
    confidence_score: float = Field(ge=0, le=1)
    alternative_types: Optional[List[tuple]] = None  # [(type, score), ...]


class ExtractionResult(BaseModel):
    """Field extraction results"""
    fields: ExtractedFields
    extraction_confidence: float = Field(ge=0, le=1)


class SummarizationResult(BaseModel):
    """Email summary"""
    summary: str
    bullet_points: List[str] = Field(max_items=3)
    key_terms: List[str] = Field(default_factory=list)


class ComplianceCheckResult(BaseModel):
    """Compliance validation results"""
    passed: bool
    confidence_score: float = Field(ge=0, le=1)
    reference_docs_used: List[str] = Field(default_factory=list)
    compliance_notes: Optional[str] = None
    risk_level: str = Field(default="Low")  # Low, Medium, High
    violations: List[str] = Field(default_factory=list)


class GeneratedResponse(BaseModel):
    """Generated response for customer"""
    response_text: str
    template_used: Optional[str] = None
    tone: str = "formal"
    includes_escalation_note: bool = False


class TriageDecision(BaseModel):
    """Final triage decision"""
    action: ActionEnum
    assigned_team: str
    urgency: UrgencyEnum
    requires_human_review: bool
    reason: str
    escalation_reason: Optional[str] = None


class TriageResult(BaseModel):
    """Complete triage result"""
    email_id: str
    
    # Classification
    classification: QueryTypeEnum
    classification_confidence: float
    
    # Summary
    summary: str
    bullet_points: List[str]
    
    # Field Extraction
    extracted_fields: ExtractedFields
    extraction_confidence: float
    
    # Compliance
    compliance_check_passed: bool
    reference_docs_used: List[str]
    compliance_confidence: float
    compliance_notes: Optional[str] = None
    risk_level: str
    
    # Response Generation
    suggested_response: str
    
    # Decision & Routing
    action: ActionEnum
    assigned_team: str
    requires_human_review: bool
    decision_reason: str
    
    # Metadata
    processed_at: datetime = Field(default_factory=datetime.utcnow)
    processing_time_seconds: float
    model_version: str = "1.0"


class DocumentChunk(BaseModel):
    """Document chunk for RAG"""
    chunk_id: str
    document_name: str
    content: str
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ComplianceDocument(BaseModel):
    """Compliance document metadata"""
    doc_id: str
    name: str
    doc_type: str  # e.g., "SEBI_Guideline", "AMFI_Regulation", "Internal_SOP"
    version: str
    upload_date: datetime
    total_chunks: int
    is_active: bool = True


class AuditLog(BaseModel):
    """Audit log entry"""
    log_id: str
    email_id: str
    action: str
    timestamp: datetime
    user: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    status: str  # success, failed, escalated
