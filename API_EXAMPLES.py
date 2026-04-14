"""
Sample API requests for RTA Email Triage System
Use with curl, Postman, or Python requests library
"""

# ============================================================================
# 1. PROCESS SINGLE EMAIL - Transaction Rejection Query
# ============================================================================

POST_PROCESS_EMAIL_1 = {
    "email_id": "email_tx_001",
    "subject": "Why was my SIP transaction rejected?",
    "body_text": """Dear Support Team,

My SIP transaction for Rs. 10,000 was rejected on 15th April.
My folio number is ABCD123456789.
Transaction ID: TXN_20240415_001

The reason is not clear. Please explain why this happened and how to resolve it.

I urgently need this resolved as I want to continue my investments.

Best regards,
Rajesh Kumar
Contact: 9876543210
Email: rajesh@example.com""",
    "sender_email": "rajesh@example.com",
    "sender_name": "Rajesh Kumar",
    "received_date": "2024-04-15T10:30:00",
    "is_unread": True,
    "has_attachments": False
}


# ============================================================================
# 2. PROCESS SINGLE EMAIL - Bank Account Update
# ============================================================================

POST_PROCESS_EMAIL_2 = {
    "email_id": "email_bank_001",
    "subject": "Update my bank account details",
    "body_text": """Hello Support,

I want to update my registered bank account.
My folio: XYZ987654321
New bank: ICICI Bank
New account: 1234567890123

I have attached a cancelled cheque. Please process urgently.

Thank you,
Priya Sharma
Priya.sharma@example.com""",
    "sender_email": "priya.sharma@example.com",
    "sender_name": "Priya Sharma",
    "received_date": "2024-04-14T14:45:00",
    "is_unread": True,
    "has_attachments": True,
    "attachment_names": ["cancelled_cheque.pdf"]
}


# ============================================================================
# 3. PROCESS SINGLE EMAIL - Legal Heir Claim
# ============================================================================

POST_PROCESS_EMAIL_3 = {
    "email_id": "email_legal_001",
    "subject": "Legal succession request for folio ABC123",
    "body_text": """Dear Sir/Madam,

My father, Sanjay Kumar, passed away on 1st March 2024.
He had a mutual fund folio with your organization: ABC123456.

I am the legal heir and want to claim his investments.

I have prepared the following documents:
- Death certificate (attaching)
- Will document (attaching)
- My KYC documents (attaching)

Please advise me on the next steps and processing timeline.

Regards,
Anil Kumar (Son)
Anil.kumar@example.com
Mobile: 9876543211""",
    "sender_email": "anil.kumar@example.com",
    "sender_name": "Anil Kumar",
    "received_date": "2024-04-12T09:00:00",
    "is_unread": True,
    "has_attachments": True,
    "attachment_names": ["death_certificate.pdf", "will_document.pdf", "kyc.pdf"]
}


# ============================================================================
# 4. PROCESS SINGLE EMAIL - General Inquiry
# ============================================================================

POST_PROCESS_EMAIL_4 = {
    "email_id": "email_general_001",
    "subject": "How to invest in mutual funds?",
    "body_text": """Hello,

I am interested in starting my investment journey in mutual funds.
I have a few questions:

1. What are the steps to open an account with your RTA?
2. What documents do I need? (KYC, etc.)
3. What is the minimum investment amount?
4. Can I invest through different channels (online, offline, bank)?
5. How long does account opening take?

Please provide detailed information so I can get started.

Thank you,
New Investor
newinvestor@example.com""",
    "sender_email": "newinvestor@example.com",
    "sender_name": "New Investor",
    "received_date": "2024-04-14T11:20:00",
    "is_unread": True,
    "has_attachments": False
}


# ============================================================================
# 5. BATCH PROCESS MULTIPLE EMAILS
# ============================================================================

POST_BATCH_PROCESS = [
    POST_PROCESS_EMAIL_1,
    POST_PROCESS_EMAIL_2,
    POST_PROCESS_EMAIL_3,
    POST_PROCESS_EMAIL_4
]


# ============================================================================
# CURL COMMANDS
# ============================================================================

CURL_HEALTH_CHECK = """
curl -X GET http://localhost:8000/api/triage/health \\
  -H "Content-Type: application/json"
"""

CURL_PROCESS_EMAIL = """
curl -X POST http://localhost:8000/api/triage/process-email \\
  -H "Content-Type: application/json" \\
  -d '{
    "email_id": "email_001",
    "subject": "Why was my transaction rejected?",
    "body_text": "...",
    "sender_email": "user@example.com",
    "sender_name": "User Name",
    "received_date": "2024-04-14T10:00:00",
    "is_unread": true
  }'
"""

CURL_UPLOAD_COMPLIANCE = """
curl -X POST http://localhost:8000/api/triage/upload-compliance-document \\
  -F "file=@sebi_guidelines.pdf" \\
  -F "doc_type=SEBI_Guideline" \\
  -F "version=2.0"
"""

CURL_GET_RESULT = """
curl -X GET http://localhost:8000/api/triage/result/email_001 \\
  -H "Content-Type: application/json"
"""

CURL_BATCH_PROCESS = """
curl -X POST http://localhost:8000/api/triage/batch-process \\
  -H "Content-Type: application/json" \\
  -d '[
    {...email1...},
    {...email2...}
  ]'
"""

CURL_STATS = """
curl -X GET http://localhost:8000/api/triage/stats \\
  -H "Content-Type: application/json"
"""


# ============================================================================
# PYTHON REQUESTS EXAMPLES
# ============================================================================

PYTHON_EXAMPLE = """
import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8000/api/triage"

# 1. Health Check
def health_check():
    response = requests.get(f"{BASE_URL}/health")
    print(response.json())

# 2. Process Single Email
def process_email():
    email = {
        "email_id": "email_001",
        "subject": "Transaction rejected",
        "body_text": "...",
        "sender_email": "user@example.com",
        "sender_name": "User",
        "received_date": datetime.now().isoformat(),
        "is_unread": True
    }
    
    response = requests.post(f"{BASE_URL}/process-email", json=email)
    result = response.json()
    
    print(f"Classification: {result['classification']}")
    print(f"Team: {result['assigned_team']}")
    print(f"Action: {result['action']}")
    print(f"Confidence: {result['classification_confidence']:.2f}")
    
    return result

# 3. Batch Process
def batch_process(emails):
    response = requests.post(f"{BASE_URL}/batch-process", json=emails)
    results = response.json()
    
    for result in results:
        print(f"Email {result['email_id']}: {result['action']}")
    
    return results

# 4. Get Result
def get_result(email_id):
    response = requests.get(f"{BASE_URL}/result/{email_id}")
    result = response.json()
    
    print(json.dumps(result, indent=2))
    return result

# 5. Upload Compliance Document
def upload_document(file_path, doc_type="SEBI_Guideline"):
    files = {"file": open(file_path, "rb")}
    data = {"doc_type": doc_type, "version": "1.0"}
    
    response = requests.post(
        f"{BASE_URL}/upload-compliance-document",
        files=files,
        data=data
    )
    
    result = response.json()
    print(f"Uploaded: {result['doc_id']}")
    return result

# 6. Stats
def get_stats():
    response = requests.get(f"{BASE_URL}/stats")
    stats = response.json()
    
    print(f"Emails Processed: {stats['total_emails_processed']}")
    print(f"Vector DB Size: {stats['vector_db_size']}")
    
    return stats

# Run examples
if __name__ == "__main__":
    health_check()
    result = process_email()
    stats = get_stats()
"""


# ============================================================================
# EXPECTED RESPONSES
# ============================================================================

EXPECTED_RESPONSE_TRANSACTION = {
    "email_id": "email_tx_001",
    "classification": "Transaction Rejection",
    "classification_confidence": 0.92,
    "summary": "Customer's SIP transaction was rejected; needs explanation of reason",
    "bullet_points": [
        "SIP transaction Rs. 10,000 rejected on Apr 15",
        "Folio: ABCD123456789, Transaction ID: TXN_20240415_001",
        "Customer needs troubleshooting and resubmission guidance"
    ],
    "extracted_fields": {
        "customer_name": "Rajesh Kumar",
        "folio_number": "ABCD123456789",
        "transaction_id": "TXN_20240415_001",
        "issue_summary": "SIP transaction rejected without explanation",
        "urgency": "Medium",
        "missing_information": [],
        "phone_number": "9876543210",
        "requires_human_intervention": False
    },
    "extraction_confidence": 0.85,
    "compliance_check_passed": True,
    "reference_docs_used": ["sebi_001", "internal_sop_001"],
    "compliance_confidence": 0.88,
    "risk_level": "Low",
    "suggested_response": "Your transaction was rejected. Please verify your bank account has sufficient funds and that your KYC and bank details match our records. Please resubmit your SIP request. If the problem persists, contact our transactions team.",
    "action": "Auto-Reply",
    "assigned_team": "Transactions Team",
    "requires_human_review": False,
    "decision_reason": "Routine query with sufficient compliance context",
    "processing_time_seconds": 2.34,
    "model_version": "1.0"
}


EXPECTED_RESPONSE_LEGAL_HEIR = {
    "email_id": "email_legal_001",
    "classification": "Legal Heir Claim",
    "classification_confidence": 0.98,
    "summary": "Legal heir is claiming deceased's folio and has provided death certificate and will",
    "bullet_points": [
        "Death of folio holder: Sanjay Kumar (died 1-Mar-2024)",
        "Legal heir: Anil Kumar (son) requesting claim on folio ABC123456",
        "Supporting documents provided: Death certificate + will + KYC"
    ],
    "extracted_fields": {
        "customer_name": "Anil Kumar",
        "folio_number": "ABC123456",
        "issue_summary": "Legal heir claim for deceased's folio",
        "urgency": "High",
        "missing_information": [],
        "phone_number": "9876543211",
        "requires_human_intervention": True
    },
    "extraction_confidence": 0.92,
    "compliance_check_passed": False,
    "reference_docs_used": ["sebi_001"],
    "compliance_confidence": 0.0,
    "compliance_notes": "Legal matters require human judgment and verification",
    "risk_level": "High",
    "suggested_response": "Your legal heir claim has been received. Our legal team will review your documents and contact you within 24 hours with next steps. Thank you for your patience.",
    "action": "Escalate",
    "assigned_team": "Legal Team",
    "requires_human_review": True,
    "decision_reason": "Legal heir claim requires human handling",
    "processing_time_seconds": 1.89,
    "model_version": "1.0"
}


if __name__ == "__main__":
    print("Sample API requests for RTA Email Triage System")
    print("=" * 60)
    print("\n1. Health Check:")
    print(CURL_HEALTH_CHECK)
    print("\n2. Process Single Email:")
    print(CURL_PROCESS_EMAIL)
    print("\n3. Upload Compliance Document:")
    print(CURL_UPLOAD_COMPLIANCE)
    print("\n4. Python Example:")
    print(PYTHON_EXAMPLE)
