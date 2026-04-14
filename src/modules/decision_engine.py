"""
Decision engine for routing and action determination
"""

from typing import Dict, Any, Tuple
from src.models import (
    QueryTypeEnum, UrgencyEnum, ActionEnum, TriageDecision,
    ExtractedFields, ClassificationResult, ComplianceCheckResult
)
from src.config import settings
from src.logger import get_logger

logger = get_logger("decision_engine")


class DecisionEngine:
    """Rule-based decision engine for email routing and escalation"""
    
    # Rules configuration
    ESCALATION_RULES = {
        "low_classification_confidence": 0.7,
        "missing_critical_fields": True,
        "legal_heir_claim": True,
        "compliance_failed": True,
        "high_urgency": True,
    }
    
    TEAM_ROUTING = {
        QueryTypeEnum.TRANSACTION_REJECTION: "Transactions Team",
        QueryTypeEnum.BANK_ACCOUNT_UPDATE: "KYC Team",
        QueryTypeEnum.CAPITAL_GAIN_STATEMENT: "Reporting Team",
        QueryTypeEnum.LEGAL_HEIR_CLAIM: "Legal Team",
        QueryTypeEnum.GENERAL_INQUIRY: "Support Team",
        QueryTypeEnum.CONTACT_REQUEST: "Support Team",
        QueryTypeEnum.UNKNOWN: "Support Team",
    }
    
    CRITICAL_FIELDS = {
        QueryTypeEnum.TRANSACTION_REJECTION: ["folio_number", "transaction_id"],
        QueryTypeEnum.BANK_ACCOUNT_UPDATE: ["folio_number", "phone_number"],
        QueryTypeEnum.CAPITAL_GAIN_STATEMENT: ["folio_number"],
        QueryTypeEnum.LEGAL_HEIR_CLAIM: ["folio_number", "customer_name"],
        QueryTypeEnum.GENERAL_INQUIRY: [],
        QueryTypeEnum.CONTACT_REQUEST: [],
    }
    
    def __init__(self):
        """Initialize decision engine"""
        logger.info("Decision Engine initialized")
    
    def make_decision(
        self,
        classification: QueryTypeEnum,
        classification_confidence: float,
        extracted_fields: ExtractedFields,
        compliance_check: ComplianceCheckResult,
        email_subject: str,
        email_body: str
    ) -> TriageDecision:
        """
        Make routing and action decision
        
        Args:
            classification: Classified query type
            classification_confidence: Confidence score (0-1)
            extracted_fields: Extracted structured fields
            compliance_check: Compliance validation result
            email_subject: Email subject
            email_body: Email body
            
        Returns:
            TriageDecision with action and routing info
        """
        
        # Determine if escalation is needed
        requires_escalation, escalation_reason = self._check_escalation_rules(
            classification,
            classification_confidence,
            extracted_fields,
            compliance_check
        )
        
        # Determine action
        if requires_escalation:
            action = ActionEnum.ESCALATE
            reason = escalation_reason
            requires_review = True
        elif extracted_fields.missing_information and len(extracted_fields.missing_information) > 0:
            action = ActionEnum.ASK_INFO
            reason = f"Missing information: {', '.join(extracted_fields.missing_information)}"
            requires_review = False
        elif compliance_check.passed and classification_confidence >= self.ESCALATION_RULES["low_classification_confidence"]:
            action = ActionEnum.AUTO_REPLY
            reason = "Routine query with sufficient compliance context"
            requires_review = False
        else:
            action = ActionEnum.ESCALATE
            reason = "Unable to generate safe automatic response"
            requires_review = True
        
        # Determine team assignment
        assigned_team = self.TEAM_ROUTING.get(classification, "Support Team")
        
        decision = TriageDecision(
            action=action,
            assigned_team=assigned_team,
            urgency=extracted_fields.urgency,
            requires_human_review=requires_review,
            reason=reason,
            escalation_reason=escalation_reason if requires_escalation else None
        )
        
        logger.info(
            f"Decision made: {action.value} -> {assigned_team} "
            f"(urgency: {extracted_fields.urgency.value})"
        )
        
        return decision
    
    def _check_escalation_rules(
        self,
        classification: QueryTypeEnum,
        classification_confidence: float,
        extracted_fields: ExtractedFields,
        compliance_check: ComplianceCheckResult
    ) -> Tuple[bool, str]:
        """
        Check all escalation rules
        
        Returns:
            Tuple of (should_escalate, reason)
        """
        
        escalation_checks = []
        
        # Rule 1: Low classification confidence
        if classification_confidence < self.ESCALATION_RULES["low_classification_confidence"]:
            escalation_checks.append(
                f"Low classification confidence ({classification_confidence:.2f} < {self.ESCALATION_RULES['low_classification_confidence']})"
            )
        
        # Rule 2: Missing critical fields
        critical_fields = self.CRITICAL_FIELDS.get(classification, [])
        missing_critical = [
            field for field in critical_fields
            if not getattr(extracted_fields, field.replace('_', '_'), None)
        ]
        
        if missing_critical and self.ESCALATION_RULES["missing_critical_fields"]:
            escalation_checks.append(
                f"Missing critical fields: {', '.join(missing_critical)}"
            )
        
        # Rule 3: Legal heir claim - always escalate
        if classification == QueryTypeEnum.LEGAL_HEIR_CLAIM and self.ESCALATION_RULES["legal_heir_claim"]:
            escalation_checks.append("Legal heir claim requires human handling")
        
        # Rule 4: Compliance failed
        if not compliance_check.passed and self.ESCALATION_RULES["compliance_failed"]:
            escalation_checks.append(
                f"Compliance check failed: {compliance_check.compliance_notes or 'Unable to generate safe response'}"
            )
        
        # Rule 5: High urgency
        if extracted_fields.urgency == UrgencyEnum.HIGH and self.ESCALATION_RULES["high_urgency"]:
            escalation_checks.append("High urgency query")
        
        # Rule 6: Manual escalation flag
        if extracted_fields.requires_human_intervention:
            escalation_checks.append("Query marked for human intervention")
        
        # Determine if we should escalate
        should_escalate = len(escalation_checks) > 0
        reason = " | ".join(escalation_checks) if escalation_checks else "No escalation needed"
        
        if should_escalate:
            logger.warning(f"ESCALATION TRIGGERED: {reason}")
        
        return should_escalate, reason
    
    def get_suggested_response_template(self, action: ActionEnum, query_type: QueryTypeEnum) -> str:
        """
        Get response template based on action and query type
        """
        
        templates = {
            (ActionEnum.AUTO_REPLY, QueryTypeEnum.BANK_ACCOUNT_UPDATE): (
                "To add a new bank account to your folio, please submit a request along with:\n"
                "1. A cancelled cheque from the new bank account\n"
                "2. Your valid KYC documents\n"
                "3. Your folio number\n\n"
                "Please reply with these documents, and we will process your request shortly."
            ),
            
            (ActionEnum.AUTO_REPLY, QueryTypeEnum.GENERAL_INQUIRY): (
                "Thank you for reaching out to us. We appreciate your enquiry.\n"
                "Our team will review your request and get back to you within 48 hours.\n"
                "For urgent matters, please contact our support team directly."
            ),
            
            (ActionEnum.AUTO_REPLY, QueryTypeEnum.CONTACT_REQUEST): (
                "Thank you for contacting us. We have received your request.\n"
                "Our team will get back to you shortly with the requested information."
            ),
            
            (ActionEnum.ASK_INFO, QueryTypeEnum.TRANSACTION_REJECTION): (
                "Thank you for reaching out about your transaction.\n"
                "To help us investigate your concern, please provide:\n"
                "- Your folio number\n"
                "- Transaction ID or date\n"
                "- Detailed description of the issue\n\n"
                "Once we have this information, we will look into your matter immediately."
            ),
            
            (ActionEnum.ASK_INFO, QueryTypeEnum.LEGAL_HEIR_CLAIM): (
                "Thank you for your enquiry regarding legal heir claims.\n"
                "This is a sensitive matter that requires proper documentation.\n"
                "Please contact our legal team directly with the required supporting documents.\n"
                "Our team will guide you through the process."
            ),
            
            (ActionEnum.ESCALATE, QueryTypeEnum.LEGAL_HEIR_CLAIM): (
                "We have received your legal heir claim request.\n"
                "This matter requires immediate attention from our legal team.\n"
                "They will contact you within 24 hours to process your application.\n"
                "Thank you for your patience."
            ),
        }
        
        # Return template or generic fallback
        return templates.get(
            (action, query_type),
            "We are reviewing your request and will get back to you shortly. Thank you for reaching out."
        )
    
    def determine_risk_level(
        self,
        classification: QueryTypeEnum,
        compliance_check: ComplianceCheckResult,
        classification_confidence: float
    ) -> str:
        """Determine overall risk level"""
        
        if not compliance_check.passed or classification_confidence < 0.5:
            return "High"
        elif compliance_check.risk_level == "High":
            return "High"
        elif classification_confidence < 0.7:
            return "Medium"
        else:
            return "Low"


# Global decision engine instance
decision_engine = DecisionEngine()
