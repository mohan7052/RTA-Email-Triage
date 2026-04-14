"""
Main triage orchestrator - coordinates all modules
"""

import time
from datetime import datetime
from typing import Optional
from src.models import (
    RawEmail, PreprocessedEmail, TriageResult, QueryTypeEnum,
    ClassificationResult, ExtractionResult, SummarizationResult,
    ComplianceCheckResult, GeneratedResponse, TriageDecision, UrgencyEnum
)
from src.modules.preprocessing import preprocessor
from src.modules.llm import llm_service
from src.modules.rag import compliance_rag
from src.modules.decision_engine import decision_engine
from src.logger import get_logger

logger = get_logger("orchestrator")


class TriageOrchestrator:
    """Main orchestration engine for email triage"""
    
    def __init__(self):
        """Initialize triage orchestrator"""
        self.preprocessor = preprocessor
        self.llm = llm_service
        self.rag = compliance_rag
        self.decision_engine = decision_engine
        logger.info("Triage Orchestrator initialized")
    
    def process_email(self, raw_email: RawEmail) -> TriageResult:
        """
        Complete end-to-end email processing pipeline
        
        Args:
            raw_email: Raw email from source (Outlook)
            
        Returns:
            Complete TriageResult with all analysis
        """
        
        start_time = time.time()
        logger.info(f"Starting triage for email {raw_email.email_id}")
        
        try:
            # Step 1: Preprocess email
            logger.debug("Step 1: Preprocessing email")
            preprocessed = self.preprocessor.preprocess(raw_email)
            
            # Step 2: Classify email
            logger.debug("Step 2: Classifying email")
            classification_result = self._classify_email(preprocessed)
            
            # Step 3: Extract fields
            logger.debug("Step 3: Extracting fields")
            extraction_result = self._extract_fields(preprocessed, classification_result)
            
            # Step 4: Summarize email
            logger.debug("Step 4: Summarizing email")
            summary_result = self._summarize_email(preprocessed)
            
            # Step 5: RAG - Retrieve compliance context
            logger.debug("Step 5: Retrieving compliance context")
            compliance_docs = self.rag.retrieve_context(preprocessed.body)
            
            # Step 6: Generate response
            logger.debug("Step 6: Generating response")
            suggested_response = self._generate_response(
                preprocessed,
                extraction_result,
                compliance_docs,
                classification_result
            )
            
            # Step 7: Validate compliance
            logger.debug("Step 7: Validating compliance")
            compliance_check = self._validate_compliance(suggested_response, compliance_docs)
            
            # Step 8: Make routing decision
            logger.debug("Step 8: Making routing decision")
            decision = self._make_decision(
                classification_result,
                extraction_result,
                compliance_check,
                preprocessed
            )
            
            # Step 9: Compile final result
            processing_time = time.time() - start_time
            
            result = TriageResult(
                email_id=raw_email.email_id,
                classification=classification_result.query_type,
                classification_confidence=classification_result.confidence_score,
                summary=summary_result.summary,
                bullet_points=summary_result.bullet_points,
                extracted_fields=extraction_result.fields,
                extraction_confidence=extraction_result.extraction_confidence,
                compliance_check_passed=compliance_check.passed,
                reference_docs_used=compliance_check.reference_docs_used,
                compliance_confidence=compliance_check.confidence_score,
                compliance_notes=compliance_check.compliance_notes,
                risk_level=compliance_check.risk_level,
                suggested_response=suggested_response,
                action=decision.action,
                assigned_team=decision.assigned_team,
                requires_human_review=decision.requires_human_review,
                decision_reason=decision.reason,
                processing_time_seconds=processing_time
            )
            
            logger.info(
                f"Triage completed for {raw_email.email_id}: "
                f"{decision.action.value} -> {decision.assigned_team} "
                f"({processing_time:.2f}s)"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing email {raw_email.email_id}: {str(e)}", exc_info=True)
            
            # Return minimal result on error
            return self._create_error_result(raw_email, str(e), time.time() - start_time)
    
    def _classify_email(self, email: PreprocessedEmail) -> ClassificationResult:
        """Classify email using LLM"""
        try:
            result = self.llm.classify_email(email.subject, email.body)
            
            query_type = QueryTypeEnum(result.get("query_type", "Unknown"))
            confidence = float(result.get("confidence_score", 0.0))
            
            return ClassificationResult(
                query_type=query_type,
                confidence_score=min(max(confidence, 0.0), 1.0)
            )
        except Exception as e:
            logger.warning(f"Classification failed: {str(e)}")
            return ClassificationResult(
                query_type=QueryTypeEnum.UNKNOWN,
                confidence_score=0.0
            )
    
    def _extract_fields(
        self,
        email: PreprocessedEmail,
        classification: ClassificationResult
    ) -> ExtractionResult:
        """Extract fields using LLM"""
        try:
            result = self.llm.extract_fields(email.subject, email.body)
            
            from src.models import ExtractedFields
            
            # Determine urgency based on classification
            urgency = UrgencyEnum.MEDIUM
            if classification.query_type in [QueryTypeEnum.LEGAL_HEIR_CLAIM]:
                urgency = UrgencyEnum.HIGH
            
            extracted = ExtractedFields(
                customer_name=result.get("customer_name"),
                folio_number=result.get("folio_number"),
                transaction_id=result.get("transaction_id"),
                query_type=classification.query_type.value,
                issue_summary=result.get("issue_summary"),
                urgency=urgency,
                missing_information=result.get("missing_information", []),
                phone_number=result.get("phone_number"),
                account_number=result.get("account_number")
            )
            
            # Check for critical missing fields
            critical_fields = decision_engine.CRITICAL_FIELDS.get(classification.query_type, [])
            missing_critical = [
                field for field in critical_fields
                if not getattr(extracted, field.replace('-', '_'), None)
            ]
            
            if missing_critical:
                extracted.missing_information.extend(missing_critical)
                extracted.requires_human_intervention = True
            
            return ExtractionResult(
                fields=extracted,
                extraction_confidence=0.8  # LLM extraction confidence
            )
        except Exception as e:
            logger.warning(f"Field extraction failed: {str(e)}")
            return ExtractionResult(
                fields=ExtractedFields(
                    urgency=UrgencyEnum.MEDIUM,
                    missing_information=["all"]
                ),
                extraction_confidence=0.0
            )
    
    def _summarize_email(self, email: PreprocessedEmail) -> SummarizationResult:
        """Summarize email using LLM"""
        try:
            result = self.llm.summarize_email(email.subject, email.body)
            
            from src.models import SummarizationResult
            
            return SummarizationResult(
                summary=result.get("summary", ""),
                bullet_points=result.get("bullet_points", []),
                key_terms=result.get("key_terms", [])
            )
        except Exception as e:
            logger.warning(f"Summarization failed: {str(e)}")
            return SummarizationResult(
                summary=f"Email about: {email.subject}",
                bullet_points=[email.body[:100]],
                key_terms=[]
            )
    
    def _generate_response(
        self,
        email: PreprocessedEmail,
        extraction: ExtractionResult,
        compliance_docs: list,
        classification: ClassificationResult
    ) -> str:
        """Generate compliance-grounded response"""
        try:
            # If no documents found, use fallback
            if not compliance_docs:
                logger.warning("No compliance documents found for RAG")
                return "We are reviewing your request and will get back to you."
            
            response = self.llm.generate_response(
                email.subject,
                email.body,
                extraction.fields.customer_name,
                extraction.fields.dict(),
                compliance_docs,
                classification.query_type.value
            )
            
            return response
        except Exception as e:
            logger.warning(f"Response generation failed: {str(e)}")
            return "We are reviewing your request and will get back to you."
    
    def _validate_compliance(
        self,
        response: str,
        compliance_docs: list
    ) -> ComplianceCheckResult:
        """Validate response against compliance documents"""
        try:
            if not compliance_docs:
                logger.warning("No compliance docs to validate against")
                return ComplianceCheckResult(
                    passed=False,
                    confidence_score=0.0,
                    compliance_notes="No compliance context available"
                )
            
            result = self.llm.validate_against_compliance(response, compliance_docs)
            
            return ComplianceCheckResult(
                passed=result.get("passed", False),
                confidence_score=float(result.get("confidence_score", 0.0)),
                reference_docs_used=compliance_docs[:3],
                compliance_notes=result.get("notes"),
                risk_level=result.get("risk_level", "Medium"),
                violations=result.get("violations", [])
            )
        except Exception as e:
            logger.warning(f"Compliance validation failed: {str(e)}")
            return ComplianceCheckResult(
                passed=False,
                confidence_score=0.0,
                risk_level="High",
                compliance_notes=f"Validation error: {str(e)}"
            )
    
    def _make_decision(
        self,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        compliance: ComplianceCheckResult,
        email: PreprocessedEmail
    ) -> TriageDecision:
        """Make routing decision"""
        try:
            decision = self.decision_engine.make_decision(
                classification.query_type,
                classification.confidence_score,
                extraction.fields,
                compliance,
                email.subject,
                email.body
            )
            return decision
        except Exception as e:
            logger.error(f"Decision making failed: {str(e)}")
            from src.models import ActionEnum, UrgencyEnum
            return TriageDecision(
                action=ActionEnum.ESCALATE,
                assigned_team="Support Team",
                urgency=UrgencyEnum.MEDIUM,
                requires_human_review=True,
                reason=f"Error in decision engine: {str(e)}"
            )
    
    def _create_error_result(
        self,
        raw_email: RawEmail,
        error_msg: str,
        processing_time: float
    ) -> TriageResult:
        """Create error result"""
        from src.models import ActionEnum, ExtractedFields
        
        return TriageResult(
            email_id=raw_email.email_id,
            classification=QueryTypeEnum.UNKNOWN,
            classification_confidence=0.0,
            summary=f"Error processing email: {error_msg}",
            bullet_points=["Processing failed"],
            extracted_fields=ExtractedFields(),
            extraction_confidence=0.0,
            compliance_check_passed=False,
            reference_docs_used=[],
            compliance_confidence=0.0,
            compliance_notes=f"Error: {error_msg}",
            risk_level="High",
            suggested_response="We encountered an issue processing your request. Our team will manually review it.",
            action=ActionEnum.ESCALATE,
            assigned_team="Support Team",
            requires_human_review=True,
            decision_reason=f"Processing error: {error_msg}",
            processing_time_seconds=processing_time
        )


# Global orchestrator instance
triage_orchestrator = TriageOrchestrator()
