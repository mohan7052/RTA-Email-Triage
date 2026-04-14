"""
Email preprocessing module
Handles HTML to text conversion, cleaning, normalization
"""

import re
import html
from typing import Tuple
from bs4 import BeautifulSoup
import html2text
from src.models import RawEmail, PreprocessedEmail
from src.logger import get_logger

logger = get_logger("preprocessing")


class EmailPreprocessor:
    """Handles email cleaning and preprocessing"""
    
    # Common signature patterns
    SIGNATURE_PATTERNS = [
        r"--\s*\n.*",  # Starts with --
        r"Best regards.*",
        r"Regards.*",
        r"Thanks.*",
        r"Kind Regards.*",
        r"Sincerely.*",
        r"--\s?Original Message.*",
        r"On.*wrote:.*",
    ]
    
    # Common disclaimers
    DISCLAIMER_PATTERNS = [
        r"Disclaimer:.*",
        r"CONFIDENTIALITY.*",
        r"This message.*intended.*",
        r"The information.*confidential.*",
    ]
    
    # Forwarded email patterns
    FORWARD_PATTERNS = [
        r"------\s?Forwarded message.*",
        r"Begin forwarded message:.*",
        r"Fwd:.*",
    ]
    
    def __init__(self):
        """Initialize preprocessor"""
        self.compiled_patterns = {
            'signatures': [re.compile(p, re.IGNORECASE | re.DOTALL) for p in self.SIGNATURE_PATTERNS],
            'disclaimers': [re.compile(p, re.IGNORECASE | re.DOTALL) for p in self.DISCLAIMER_PATTERNS],
            'forwards': [re.compile(p, re.IGNORECASE | re.DOTALL) for p in self.FORWARD_PATTERNS],
        }
    
    def html_to_text(self, html_content: str) -> str:
        """Convert HTML to plain text"""
        try:
            # Decode HTML entities
            html_content = html.unescape(html_content)
            
            # Parse with BeautifulSoup first to handle complex structures
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(['script', 'style']):
                script.decompose()
            
            # Get text
            text = soup.get_text()
            
            # Use html2text for better formatting if needed
            h = html2text.HTML2Text()
            h.ignore_links = False
            h.ignore_images = True
            h.ignore_emphasis = False
            
            return text
        except Exception as e:
            logger.warning(f"Error converting HTML to text: {str(e)}")
            return html_content
    
    def remove_signatures(self, text: str) -> str:
        """Remove email signatures"""
        for pattern in self.compiled_patterns['signatures']:
            text = pattern.sub('', text)
        return text
    
    def remove_disclaimers(self, text: str) -> str:
        """Remove standard disclaimers"""
        for pattern in self.compiled_patterns['disclaimers']:
            text = pattern.sub('', text)
        return text
    
    def remove_forwarded_chains(self, text: str) -> str:
        """Remove forwarded email chains"""
        for pattern in self.compiled_patterns['forwards']:
            text = pattern.sub('', text)
        return text
    
    def normalize_text(self, text: str) -> str:
        """Normalize whitespace and special characters"""
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Fix common encoding issues
        text = text.replace('\xa0', ' ')  # Non-breaking space
        text = text.replace('\u200b', '')  # Zero-width space
        
        # Remove control characters except newline and tab
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        
        return text.strip()
    
    def clean_body(self, text: str) -> str:
        """Complete body cleaning pipeline"""
        text = self.normalize_text(text)
        text = self.remove_forwarded_chains(text)
        text = self.remove_signatures(text)
        text = self.remove_disclaimers(text)
        text = self.normalize_text(text)  # Normalize again after removal
        
        return text
    
    def preprocess(self, email: RawEmail) -> PreprocessedEmail:
        """
        Preprocess raw email
        
        Args:
            email: RawEmail object
            
        Returns:
            PreprocessedEmail with cleaned content
        """
        try:
            # Convert HTML to text if available
            if email.body_html:
                body_text = self.html_to_text(email.body_html)
            else:
                body_text = email.body_text or ""
            
            # Clean body
            clean_body = self.clean_body(body_text)
            
            # Truncate if too long
            from src.config import settings
            if len(clean_body) > settings.MAX_EMAIL_BODY_LENGTH:
                clean_body = clean_body[:settings.MAX_EMAIL_BODY_LENGTH] + "... [truncated]"
            
            # Detect language (basic implementation - always English for now)
            language = "en"
            
            preprocessed = PreprocessedEmail(
                email_id=email.email_id,
                subject=email.subject.strip(),
                body=clean_body,
                sender_email=email.sender_email,
                sender_name=email.sender_name,
                received_date=email.received_date,
                language=language
            )
            
            logger.debug(f"Preprocessed email {email.email_id}: {len(clean_body)} chars")
            return preprocessed
            
        except Exception as e:
            logger.error(f"Error preprocessing email {email.email_id}: {str(e)}")
            raise
    
    def extract_contact_info(self, text: str) -> dict:
        """
        Extract common contact information from email
        
        Returns:
            Dictionary with phone, email, account numbers
        """
        info = {}
        
        # Phone patterns (Indian format examples)
        phone_patterns = [
            r'\+?91\s*[-\s]?\d{10}',  # +91 or 91
            r'\b\d{10}\b',  # 10 digit number
            r'\b\d{3}[-\s]\d{3}[-\s]\d{4}\b',  # XXX-XXX-XXXX
        ]
        
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            if matches:
                info['phone_number'] = matches[0]
                break
        
        # Folio pattern (common in Indian RTA)
        folio_match = re.search(r'(?:Folio|folio|FOLIO)\s*(?:No\.?|Number)?\s*:?\s*([A-Za-z0-9]+)', text)
        if folio_match:
            info['folio_number'] = folio_match.group(1)
        
        # Transaction ID (common patterns)
        tx_match = re.search(r'(?:Transaction|Ref)\s*(?:ID|No\.?|Number)?\s*:?\s*([A-Za-z0-9\-]+)', text)
        if tx_match:
            info['transaction_id'] = tx_match.group(1)
        
        return info


# Global preprocessor instance
preprocessor = EmailPreprocessor()
