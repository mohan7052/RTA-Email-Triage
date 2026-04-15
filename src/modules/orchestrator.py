"""
Main triage orchestrator - coordinates all modules
"""

import time
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from src.models import (
    RawEmail, PreprocessedEmail, TriageResult, QueryTypeEnum,
    ClassificationResult, ExtractionResult, SummarizationResult,
    ComplianceCheckResult, GeneratedResponse, TriageDecision, UrgencyEnum,
    ExtractedFields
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

    def process_email_with_trace(self, raw_email: RawEmail) -> Dict[str, Any]:
        """
        Process email and return detailed stage outputs for UI/demo tracing.

        Args:
            raw_email: Raw email from source (Outlook)

        Returns:
            Dict with stage-by-stage outputs and final triage result
        """
        start_time = time.time()
        logger.info(f"Starting traced triage for email {raw_email.email_id}")

        trace: Dict[str, Any] = {
            "email_id": raw_email.email_id,
            "started_at": datetime.utcnow().isoformat(),
            "stages": {}
        }

        try:
            preprocessed = self.preprocessor.preprocess(raw_email)
            trace["stages"]["preprocessing"] = {
                "subject": preprocessed.subject,
                "body_length": len(preprocessed.body),
                "language": preprocessed.language,
                "clean_body_preview": preprocessed.body[:500]
            }

            classification_result = self._classify_email(preprocessed)
            trace["stages"]["classification"] = {
                "query_type": classification_result.query_type.value,
                "confidence_score": classification_result.confidence_score
            }

            extraction_result = self._extract_fields(preprocessed, classification_result)
            trace["stages"]["extraction"] = {
                "fields": extraction_result.fields.dict(),
                "extraction_confidence": extraction_result.extraction_confidence
            }

            summary_result = self._summarize_email(preprocessed)
            business_breakdown = self._build_business_breakdown(
                preprocessed,
                classification_result,
                extraction_result,
                summary_result,
            )
            trace["stages"]["summarization"] = {
                "summary": summary_result.summary,
                "bullet_points": summary_result.bullet_points,
                "key_terms": summary_result.key_terms,
                "breakdown": business_breakdown,
            }

            compliance_docs = self.rag.retrieve_context(preprocessed.body)
            trace["stages"]["rag_retrieval"] = {
                "retrieved_count": len(compliance_docs),
                "top_chunks": [doc[:400] for doc in compliance_docs[:3]]
            }

            suggested_response = self._generate_response(
                preprocessed,
                extraction_result,
                compliance_docs,
                classification_result
            )
            trace["stages"]["response_generation"] = {
                "draft_response": suggested_response
            }

            compliance_check = self._validate_compliance(suggested_response, compliance_docs)
            trace["stages"]["compliance_validation"] = {
                "passed": compliance_check.passed,
                "confidence_score": compliance_check.confidence_score,
                "risk_level": compliance_check.risk_level,
                "violations": compliance_check.violations,
                "notes": compliance_check.compliance_notes,
                "reference_docs_used": compliance_check.reference_docs_used
            }

            decision = self._make_decision(
                classification_result,
                extraction_result,
                compliance_check,
                preprocessed
            )
            trace["stages"]["decision_engine"] = {
                "action": decision.action.value,
                "assigned_team": decision.assigned_team,
                "requires_human_review": decision.requires_human_review,
                "reason": decision.reason,
                "escalation_reason": decision.escalation_reason
            }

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

            trace["processing_time_seconds"] = processing_time
            trace["result"] = result.dict()
            return trace

        except Exception as e:
            logger.error(f"Error in traced processing for {raw_email.email_id}: {str(e)}", exc_info=True)
            processing_time = time.time() - start_time
            error_result = self._create_error_result(raw_email, str(e), processing_time)
            trace["processing_time_seconds"] = processing_time
            trace["error"] = str(e)
            trace["result"] = error_result.dict()
            return trace
    
    def _classify_email(self, email: PreprocessedEmail) -> ClassificationResult:
        """Classify email using LLM"""
        try:
            result = self.llm.classify_email(email.subject, email.body)

            raw_type = result.get("query_type", "Unknown")
            confidence = float(result.get("confidence_score", 0.0))

            try:
                query_type = QueryTypeEnum(raw_type)
            except Exception:
                query_type = QueryTypeEnum.UNKNOWN

            llm_result = ClassificationResult(
                query_type=query_type,
                confidence_score=min(max(confidence, 0.0), 1.0)
            )

            # If model output is weak/unknown, use deterministic fallback for demo stability.
            rule_result = self._rule_based_classification(email.subject, email.body)
            if llm_result.query_type == QueryTypeEnum.UNKNOWN or llm_result.confidence_score < 0.45:
                if rule_result.confidence_score >= llm_result.confidence_score:
                    return rule_result

            return llm_result
        except Exception as e:
            logger.warning(f"Classification failed: {str(e)}")
            return self._rule_based_classification(email.subject, email.body)
    
    def _extract_fields(
        self,
        email: PreprocessedEmail,
        classification: ClassificationResult
    ) -> ExtractionResult:
        """Extract fields using LLM"""
        try:
            result = self.llm.extract_fields(email.subject, email.body)

            missing_info = result.get("missing_information", [])
            if isinstance(missing_info, str):
                missing_info = [missing_info]
            elif not isinstance(missing_info, list):
                missing_info = []
            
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
                missing_information=missing_info,
                phone_number=result.get("phone_number"),
                account_number=result.get("account_number")
            )

            extracted = self._enrich_extracted_fields(extracted, email, classification)
            
            # Check for critical missing fields
            critical_fields = decision_engine.CRITICAL_FIELDS.get(classification.query_type, [])
            missing_critical = [
                field for field in critical_fields
                if not getattr(extracted, field.replace('-', '_'), None)
            ]
            
            if missing_critical:
                existing = set(extracted.missing_information or [])
                extracted.missing_information.extend([f for f in missing_critical if f not in existing])
                extracted.requires_human_intervention = True
            
            return ExtractionResult(
                fields=extracted,
                extraction_confidence=0.8  # LLM extraction confidence
            )
        except Exception as e:
            logger.warning(f"Field extraction failed: {str(e)}")
            contact_info = self.preprocessor.extract_contact_info(email.body)
            fallback_missing = []
            critical_fields = decision_engine.CRITICAL_FIELDS.get(classification.query_type, [])
            for field in critical_fields:
                if not contact_info.get(field):
                    fallback_missing.append(field)

            fallback_urgency = UrgencyEnum.HIGH if classification.query_type == QueryTypeEnum.LEGAL_HEIR_CLAIM else UrgencyEnum.MEDIUM
            fallback_fields = ExtractedFields(
                    customer_name=email.sender_name,
                    folio_number=contact_info.get("folio_number"),
                    transaction_id=contact_info.get("transaction_id"),
                    query_type=classification.query_type.value,
                    issue_summary=f"Customer query related to {classification.query_type.value}",
                    urgency=fallback_urgency,
                    missing_information=fallback_missing,
                    phone_number=contact_info.get("phone_number"),
                    requires_human_intervention=bool(fallback_missing)
                )

            fallback_fields = self._enrich_extracted_fields(fallback_fields, email, classification)

            return ExtractionResult(
                fields=fallback_fields,
                extraction_confidence=0.55
            )
    
    def _summarize_email(self, email: PreprocessedEmail) -> SummarizationResult:
        """Summarize email using LLM"""
        try:
            result = self.llm.summarize_email(email.subject, email.body)
            
            from src.models import SummarizationResult

            summary_text = (result.get("summary") or "").strip()
            bullet_points = [
                str(p).strip() for p in (result.get("bullet_points") or [])
                if str(p).strip()
            ]
            key_terms = [
                str(k).strip() for k in (result.get("key_terms") or [])
                if str(k).strip()
            ]

            # Guardrail: if model output is sparse, auto-build deterministic summary.
            if not summary_text:
                summary_text = self._fallback_summary_text(email)
            if not bullet_points:
                bullet_points = self._fallback_bullets(email)
            if not key_terms:
                key_terms = self._extract_key_terms(email)
            
            return SummarizationResult(
                summary=summary_text,
                bullet_points=bullet_points[:3],
                key_terms=key_terms[:5],
            )
        except Exception as e:
            logger.warning(f"Summarization failed: {str(e)}")
            return SummarizationResult(
                summary=self._fallback_summary_text(email),
                bullet_points=self._fallback_bullets(email),
                key_terms=self._extract_key_terms(email),
            )

    def _fallback_summary_text(self, email: PreprocessedEmail) -> str:
        """Deterministic summary when LLM output is missing/weak."""
        body = (email.body or "").strip()
        preview = re.sub(r"\s+", " ", body)[:240]
        if not preview:
            preview = "Customer message body is empty or unreadable."
        return f"Customer wrote regarding '{email.subject}'. Core request appears to be: {preview}"

    def _fallback_bullets(self, email: PreprocessedEmail) -> List[str]:
        body = re.sub(r"\s+", " ", email.body or "")
        return [
            f"Subject context: {email.subject or 'No subject'}",
            f"Primary issue snippet: {body[:180] or 'No issue text extracted'}",
            "Action required: review details and respond with compliant next steps",
        ]

    def _extract_key_terms(self, email: PreprocessedEmail) -> List[str]:
        text = f"{email.subject} {email.body}".lower()
        candidates = [
            "folio", "transaction", "bank account", "kyc", "capital gain",
            "statement", "legal heir", "refund", "update", "rejection", "sip",
        ]
        return [term for term in candidates if term in text][:5]

    def _build_business_breakdown(
        self,
        email: PreprocessedEmail,
        classification: ClassificationResult,
        extraction: ExtractionResult,
        summary: SummarizationResult,
    ) -> Dict[str, Any]:
        """Structured breakdown for business tab: robust to noisy emails."""
        body = re.sub(r"\s+", " ", email.body or "")
        asks: List[str] = []
        ask_patterns = [
            r"\bplease\s+([^\.;]{5,120})",
            r"\bkindly\s+([^\.;]{5,120})",
            r"\bi\s+want\s+to\s+([^\.;]{5,120})",
            r"\brequest\s+for\s+([^\.;]{5,120})",
        ]
        for pat in ask_patterns:
            for m in re.findall(pat, body, flags=re.IGNORECASE):
                txt = " ".join(m.strip().split())
                if txt and txt.lower() not in [a.lower() for a in asks]:
                    asks.append(txt)
                if len(asks) >= 3:
                    break
            if len(asks) >= 3:
                break

        fields = extraction.fields
        identifiers = {
            "folio_number": fields.folio_number,
            "transaction_id": fields.transaction_id,
            "account_number": fields.account_number,
            "phone_number": fields.phone_number,
        }

        return {
            "customer_intent": summary.summary,
            "query_category": classification.query_type.value,
            "customer_asks": asks,
            "identified_entities": {k: v for k, v in identifiers.items() if v},
            "missing_information": fields.missing_information or [],
        }
    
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
                return self.decision_engine.get_suggested_response_template(
                    decision_engine.make_decision(
                        classification.query_type,
                        classification.confidence_score,
                        extraction.fields,
                        ComplianceCheckResult(passed=False, confidence_score=0.0),
                        email.subject,
                        email.body
                    ).action,
                    classification.query_type
                )
            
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
            return self.decision_engine.get_suggested_response_template(
                decision_engine.make_decision(
                    classification.query_type,
                    classification.confidence_score,
                    extraction.fields,
                    ComplianceCheckResult(passed=False, confidence_score=0.0),
                    email.subject,
                    email.body
                ).action,
                classification.query_type
            )
    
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

    def _rule_based_classification(self, subject: str, body: str) -> ClassificationResult:
        """Fallback keyword-based classification for demo resilience."""
        text = f"{subject} {body}".lower()

        rules: List[tuple] = [
            (QueryTypeEnum.LEGAL_HEIR_CLAIM, ["legal heir", "succession", "death certificate", "passed away"]),
            (QueryTypeEnum.BANK_ACCOUNT_UPDATE, ["bank account", "cancelled cheque", "update bank", "ifsc"]),
            (QueryTypeEnum.TRANSACTION_REJECTION, ["transaction rejected", "sip rejected", "rejected", "failed transaction"]),
            (QueryTypeEnum.CAPITAL_GAIN_STATEMENT, ["capital gain", "tax", "statement", "financial year"]),
            (QueryTypeEnum.CONTACT_REQUEST, ["call me", "contact me", "phone", "reach me"]),
            (QueryTypeEnum.GENERAL_INQUIRY, ["how to", "what is", "help", "inquiry", "enquiry"]),
        ]

        for query_type, keywords in rules:
            if any(keyword in text for keyword in keywords):
                return ClassificationResult(query_type=query_type, confidence_score=0.65)

        return ClassificationResult(query_type=QueryTypeEnum.UNKNOWN, confidence_score=0.4)

    def _enrich_extracted_fields(
        self,
        extracted,
        email: PreprocessedEmail,
        classification: ClassificationResult,
    ):
        """Backfill key fields from deterministic parsers when LLM output is sparse."""
        contact_info = self.preprocessor.extract_contact_info(email.body)

        if not extracted.customer_name and email.sender_name:
            extracted.customer_name = email.sender_name
        if not extracted.customer_name:
            extracted.customer_name = contact_info.get("customer_name")
        if not extracted.folio_number:
            extracted.folio_number = contact_info.get("folio_number")
        if not extracted.transaction_id:
            extracted.transaction_id = contact_info.get("transaction_id")
        if not extracted.phone_number:
            extracted.phone_number = contact_info.get("phone_number")
        if not extracted.account_number:
            extracted.account_number = contact_info.get("account_number")

        if not extracted.issue_summary:
            extracted.issue_summary = f"Customer query related to {classification.query_type.value}"

        if classification.query_type == QueryTypeEnum.LEGAL_HEIR_CLAIM:
            extracted.urgency = UrgencyEnum.HIGH

        # Fallback to sender local-part if no explicit name was found.
        if not extracted.customer_name and email.sender_email:
            local_part = email.sender_email.split("@", 1)[0]
            extracted.customer_name = local_part.replace(".", " ").replace("_", " ").strip().title()

        return extracted
    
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
