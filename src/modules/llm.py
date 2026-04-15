"""
LLM utilities for OpenAI API interactions
"""

from typing import Optional, Dict, Any, List
import json
from openai import OpenAI, RateLimitError
import time
from src.config import settings
from src.logger import get_logger

logger = get_logger("llm")


class LLMService:
    """Service for LLM interactions via OpenAI API"""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize OpenAI client"""
        key = api_key or settings.OPENAI_API_KEY
        if not key:
            raise ValueError("OPENAI_API_KEY not configured")
        
        self.client = OpenAI(api_key=key)
        self.max_retries = settings.MAX_RETRIES
    
    def _retry_with_backoff(self, func, *args, **kwargs):
        """Retry function with exponential backoff"""
        for attempt in range(self.max_retries):
            try:
                return func(*args, **kwargs)
            except RateLimitError as e:
                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) + 1
                    logger.warning(f"Rate limited. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    raise
    
    def classify_email(self, subject: str, body: str) -> Dict[str, Any]:
        """
        Classify email query type
        
        Returns:
            {
                "query_type": str,
                "confidence_score": float,
                "reasoning": str
            }
        """
        prompt = f"""Classify the following customer email into ONE of these categories:
1. Transaction Rejection
2. Bank Account Update
3. Capital Gain Statement
4. General Inquiry
5. Contact Request
6. Legal Heir Claim
7. Unknown

Email Subject: {subject}
Email Body: {body[:1500]}

Respond in JSON format:
{{
    "query_type": "one of the above categories",
    "confidence_score": 0.0-1.0,
    "reasoning": "brief explanation"
}}

Only return valid JSON."""
        
        try:
            response = self._retry_with_backoff(
                self.client.chat.completions.create,
                model=settings.CLASSIFICATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=200,
            )
            
            result_text = response.choices[0].message.content
            result = json.loads(result_text)
            logger.debug(f"Classified email as: {result['query_type']} ({result['confidence_score']})")
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse classification response: {str(e)}")
            return {
                "query_type": "Unknown",
                "confidence_score": 0.0,
                "reasoning": "Failed to classify"
            }
        except Exception as e:
            logger.error(f"Classification error: {str(e)}")
            raise
    
    def extract_fields(self, subject: str, body: str) -> Dict[str, Any]:
        """
        Extract structured fields from email
        
        Returns:
            {
                "customer_name": str,
                "folio_number": str,
                "transaction_id": str,
                "issue_summary": str,
                "urgency": "High/Medium/Low",
                "missing_information": [],
                "phone_number": str,
                "account_number": str
            }
        """
        prompt = f"""Extract structured information from this customer email:

Email Subject: {subject}
Email Body: {body[:2000]}

Extract these fields (return null if not found):
- customer_name: Full name of customer
- folio_number: Mutual fund folio/account number
- transaction_id: Transaction or reference ID
- issue_summary: 1-2 sentence summary of the issue
- urgency: High (legal/death), Medium (transaction issue), or Low (general inquiry)
- missing_information: List of info needed (e.g., ["folio_number", "transaction_id"])
- phone_number: Contact phone number
- account_number: Bank/account number if mentioned

Respond in JSON format only:
{{
    "customer_name": null or "name",
    "folio_number": null or "number",
    "transaction_id": null or "id",
    "issue_summary": "summary",
    "urgency": "High/Medium/Low",
    "missing_information": [],
    "phone_number": null or "number",
    "account_number": null or "account"
}}"""
        
        try:
            response = self._retry_with_backoff(
                self.client.chat.completions.create,
                model=settings.CLASSIFICATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=400,
            )
            
            result_text = response.choices[0].message.content
            try:
                result = json.loads(result_text)
            except json.JSONDecodeError:
                # Recover JSON if model wraps it with extra text/markdown.
                start = result_text.find("{")
                end = result_text.rfind("}")
                if start != -1 and end != -1 and end > start:
                    result = json.loads(result_text[start:end + 1])
                else:
                    raise
            logger.debug(f"Extracted fields: {result}")
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse extraction response: {str(e)}")
            return {
                "customer_name": None,
                "folio_number": None,
                "transaction_id": None,
                "issue_summary": "",
                "urgency": "Medium",
                "missing_information": ["all"],
                "phone_number": None,
                "account_number": None
            }
        except Exception as e:
            logger.error(f"Extraction error: {str(e)}")
            raise
    
    def summarize_email(self, subject: str, body: str) -> Dict[str, Any]:
        """
        Generate email summary
        
        Returns:
            {
                "summary": str,
                "bullet_points": [str, str, str],
                "key_terms": [str]
            }
        """
        prompt = f"""Summarize this customer email for the support team:

Email Subject: {subject}
Email Body: {body[:2000]}

Provide:
1. A brief 1-2 sentence summary
2. Up to 3 key bullet points
3. 3-5 key terms/entities

Respond in JSON:
{{
    "summary": "1-2 sentence summary",
    "bullet_points": ["point1", "point2", "point3"],
    "key_terms": ["term1", "term2", "term3", "term4", "term5"]
}}"""
        
        try:
            response = self._retry_with_backoff(
                self.client.chat.completions.create,
                model=settings.CLASSIFICATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=300,
            )
            
            result_text = response.choices[0].message.content
            result = json.loads(result_text)
            logger.debug(f"Generated summary with {len(result['bullet_points'])} points")
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse summary response: {str(e)}")
            return {
                "summary": f"Email about: {subject}",
                "bullet_points": [body[:100]],
                "key_terms": []
            }
        except Exception as e:
            logger.error(f"Summarization error: {str(e)}")
            raise
    
    def generate_response(
        self,
        email_subject: str,
        email_body: str,
        customer_name: Optional[str],
        extracted_fields: Dict[str, Any],
        compliance_docs: List[str],
        query_type: str
    ) -> str:
        """
        Generate compliance-aligned response
        
        Args:
            compliance_docs: Text content of retrieved compliance documents
        """
        context = "\n".join([f"Document:\n{doc[:500]}" for doc in compliance_docs[:3]])
        
        prompt = f"""You are an RTA (Registrar & Transfer Agent) customer support assistant. 
Generate a professional, formal response to this customer email based ONLY on the compliance documents provided.

COMPLIANCE CONTEXT:
{context}

CUSTOMER EMAIL:
Subject: {email_subject}
Body: {email_body[:1500]}
Query Type: {query_type}
Extracted Info: {json.dumps(extracted_fields, default=str)[:500]}

RULES:
1. Answer ONLY using information from the compliance documents
2. Never hallucinate or make up information
3. If answer is not in documents, respond with: "We are reviewing your request and will get back to you."
4. Keep response professional, formal, and concise
5. Use customer name ({customer_name or 'Valued Customer'}) when personalizing
6. Include reference to applicable regulations when relevant

Generate the response now:"""
        
        try:
            response = self._retry_with_backoff(
                self.client.chat.completions.create,
                model=settings.GENERATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,  # Low temp for consistency
                max_tokens=500,
            )
            
            result = response.choices[0].message.content
            logger.debug(f"Generated response ({len(result)} chars)")
            return result
            
        except Exception as e:
            logger.error(f"Response generation error: {str(e)}")
            # Fallback response
            return "We are reviewing your request and will get back to you shortly. Thank you for reaching out."
    
    def validate_against_compliance(
        self,
        response_text: str,
        compliance_docs: List[str]
    ) -> Dict[str, Any]:
        """
        Validate if response is grounded in compliance documents
        
        Returns:
            {
                "passed": bool,
                "confidence_score": 0-1,
                "risk_level": "Low/Medium/High",
                "violations": []
            }
        """
        context = "\n".join([f"Document:\n{doc[:300]}" for doc in compliance_docs[:3]])
        
        prompt = f"""Validate if this customer response follows compliance guidelines:

COMPLIANCE DOCUMENTS:
{context}

PROPOSED RESPONSE:
{response_text[:1000]}

Check:
1. Is response grounded in the compliance documents? (not hallucinated)
2. Does it contain any regulatory violations?
3. Does it make any unsupported claims?
4. Overall risk level?

Respond in JSON:
{{
    "passed": true/false,
    "confidence_score": 0.0-1.0,
    "risk_level": "Low/Medium/High",
    "violations": ["violation1", "violation2"],
    "notes": "brief explanation"
}}"""
        
        try:
            response = self._retry_with_backoff(
                self.client.chat.completions.create,
                model=settings.CLASSIFICATION_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=300,
            )
            
            result_text = response.choices[0].message.content
            result = json.loads(result_text)
            logger.debug(f"Compliance validation: {'PASSED' if result['passed'] else 'FAILED'}")
            return result
            
        except json.JSONDecodeError:
            logger.error("Failed to parse compliance validation response")
            return {
                "passed": False,
                "confidence_score": 0.0,
                "risk_level": "High",
                "violations": ["Unable to validate"]
            }
        except Exception as e:
            logger.error(f"Compliance validation error: {str(e)}")
            raise


# Global LLM service instance
llm_service = LLMService()
