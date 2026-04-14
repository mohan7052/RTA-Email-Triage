"""
Sample test data and emails for testing the system
"""

from datetime import datetime
from src.models import RawEmail


# Sample compliance documents
COMPLIANCE_DOCS = [
    {
        "id": "sebi_001",
        "content": """SEBI GUIDELINES FOR MUTUAL FUND TRANSFERORS

1. INVESTOR KYC (Know Your Customer) REQUIREMENTS
   - All investors must complete KYC before opening a folio
   - KYC documents: Aadhaar, PAN, Passport
   - Bank account verification is mandatory for investments and redemptions

2. BANK ACCOUNT CHANGES
   - Any changes to registered bank account require updated cancelled cheque
   - Updated KYC Form with bank details
   - Processing time: 5-7 business days
   - No redemptions allowed on new bank account for first 30 days

3. TRANSACTION REJECTION REASONS
   - Insufficient funds in bank account
   - Invalid bank details
   - Duplicate transaction within 24 hours
   - PAN/Aadhaar mismatch
   - Folio inactive or blocked

4. CAPITAL GAINS STATEMENT
   - Available online through investor portal
   - Can be downloaded for tax preparation
   - Includes purchase price, sale price, holding period
   - For queries, contact our reporting team

5. LEGAL HEIR CLAIM
   - Requires death certificate of original folio holder
   - Succession documents (will or legal heir certificate)
   - Original KYC documents of legal heir
   - Supporting documents are reviewed by legal team
   - Processing time: 15-30 business days
   - NOT advisable for customer to send unsolicited claims

6. GRIEVANCE REDRESSAL
   - All grievances logged and tracked
   - Response timeline: 5 business days for Level 1 queries
   - Escalation: 15-30 days for complex matters
   - Investor must provide proof of identity and folio number
""",
        "type": "SEBI_Guideline",
        "version": "2.0"
    },
    {
        "id": "amfi_001",
        "content": """AMFI CODE OF CONDUCT FOR MUTUAL FUND REGISTRARS

1. COMMUNICATION STANDARDS
   - All communications must be clear, accurate, and compliant
   - No false or misleading statements about products or services
   - Response to investor queries within 48 hours
   - Maintain investor confidentiality

2. REDEMPTION POLICIES
   - Redemption requests must be processed within 3 business days
   - Bank account details must match registered account
   - Capital gains should be clearly communicated
   - TDS (Tax Deducted at Source) to be correctly calculated

3. INVESTOR PROTECTION
   - All transactions must have proper authorization
   - Investor records must be maintained confidentially
   - Grievances to be tracked and reported
   - Fair treatment for all investors regardless of investment size

4. DOCUMENTATION REQUIREMENTS
   - Original documents must be verified before account opening
   - Forms to be filled completely and signed
   - Amendments to account require proper documentation
   - Supporting evidence must be maintained for regulatory audit

5. FRAUD PREVENTION
   - Verify all requests before processing
   - Suspicious transactions must be reported
   - Account access controls must be implemented
   - Regular audit of all transactions
""",
        "type": "AMFI_Regulation",
        "version": "1.5"
    },
    {
        "id": "internal_sop_001",
        "content": """INTERNAL STANDARD OPERATING PROCEDURES - RTA OPERATIONS

1. CUSTOMER SUPPORT RESPONSE TEMPLATES

   A. Bank Account Update Request:
      Response: "To update your bank account, please submit:
      1. New cancelled cheque
      2. Updated KYC form
      3. Letter from bank on letterhead confirming account details
      Processing: 5-7 business days"

   B. Transaction Rejection Follow-up:
      Response: "Your transaction was rejected due to [REASON].
      Please verify [MISSING_INFO] and resubmit.
      Reference: [TRANSACTION_ID]"

   C. General Inquiry:
      Response: "Thank you for reaching out. Your query has been
      forwarded to our [TEAM_NAME]. We will respond within 48 hours."

   D. Legal Heir Claim:
      Response: "Your legal heir claim is being processed.
      Please submit required documents through our portal.
      Contact: legal@rta.com"

2. ESCALATION CRITERIA
   - Folio number missing → Escalate to support team
   - Legal or succession matters → Escalate to legal team
   - Bank account issues → Escalate to KYC team
   - Unclear communication → Escalate to supervisor

3. COMPLIANCE CHECKS
   - All responses must reference original documents
   - No guarantees on market-related information
   - All tax matters to refer to professional tax advisor
   - No advice on investment decisions

4. TURNAROUND TIME
   - Routine queries: 24 hours
   - Complex matters: 5 business days
   - Legal matters: 15-30 business days
   - Urgent (escalated): 4 business hours
""",
        "type": "Internal_SOP",
        "version": "3.0"
    }
]


# Sample test emails
SAMPLE_EMAILS = [
    {
        "name": "Transaction Rejection Query",
        "email": RawEmail(
            email_id="email_001",
            subject="Why was my SIP transaction rejected?",
            body_text="""
Dear Support Team,

My SIP transaction for Rs. 10,000 was rejected on 15th April.
My folio number is ABCD123456789.
Transaction ID: TXN_20240415_001

The reason is not clear. Please explain why this happened and how to resolve it.

Regards,
Rajesh Kumar
9876543210
""",
            sender_email="rajesh@example.com",
            sender_name="Rajesh Kumar",
            received_date=datetime.now(),
            is_unread=True
        ),
        "expected_classification": "Transaction Rejection",
        "expected_team": "Transactions Team"
    },
    {
        "name": "Bank Account Update Request",
        "email": RawEmail(
            email_id="email_002",
            subject="Update my bank account details",
            body_text="""
Hello,

I would like to update my registered bank account.
My current folio: XYZ987654321
New bank: ICICI Bank, Account: 1234567890123

I have attached a cancelled cheque. Please process this urgently.

Thank You,
Priya Sharma
""",
            sender_email="priya@example.com",
            sender_name="Priya Sharma",
            received_date=datetime.now(),
            is_unread=True,
            has_attachments=True,
            attachment_names=["cancelled_cheque.pdf"]
        ),
        "expected_classification": "Bank Account Update",
        "expected_team": "KYC Team"
    },
    {
        "name": "Legal Heir Claim",
        "email": RawEmail(
            email_id="email_003",
            subject="Legal succession request for folio ABC123",
            body_text="""
Dear Sir/Madam,

My father passed away on 1st March 2024. He had a mutual fund folio: ABC123456.
I am the legal heir and want to claim his investments.

I have attached:
- Death certificate
- Will document
- My KYC

Please guide me on the next steps.

Regards,
Anil Kumar
Contact: anil.kumar@example.com
""",
            sender_email="anil.kumar@example.com",
            sender_name="Anil Kumar",
            received_date=datetime.now(),
            is_unread=True,
            has_attachments=True,
            attachment_names=["death_cert.pdf", "will.pdf", "kyc.pdf"]
        ),
        "expected_classification": "Legal Heir Claim",
        "expected_team": "Legal Team",
        "expected_urgency": "High"
    },
    {
        "name": "Capital Gains Statement Request",
        "email": RawEmail(
            email_id="email_004",
            subject="Capital Gains Statement - Tax Planning",
            body_text="""
Hi,

I need my capital gains statement for the financial year 2023-24 for tax filing.
Folio: FUND001234

Can you please send it via email?

Thanks,
Neha Gupta
Folio: FUND001234
""",
            sender_email="neha.gupta@example.com",
            sender_name="Neha Gupta",
            received_date=datetime.now(),
            is_unread=True
        ),
        "expected_classification": "Capital Gain Statement",
        "expected_team": "Reporting Team"
    },
    {
        "name": "General Inquiry - Missing Folio",
        "email": RawEmail(
            email_id="email_005",
            subject="How to invest in mutual funds?",
            body_text="""
Hello,

I am interested in starting my investment journey in mutual funds.
What are the steps to open an account?
What documents do I need?
What is the minimum investment?

Please provide detailed information.

Regards,
New Investor
Contact: newinvestor@example.com
""",
            sender_email="newinvestor@example.com",
            sender_name="New Investor",
            received_date=datetime.now(),
            is_unread=True
        ),
        "expected_classification": "General Inquiry",
        "expected_team": "Support Team"
    },
    {
        "name": "Unknown Query Type",
        "email": RawEmail(
            email_id="email_006",
            subject="xyz abc def",
            body_text="""
Random text that doesn't match any category.
Just some junk query.
""",
            sender_email="random@example.com",
            sender_name="Random User",
            received_date=datetime.now(),
            is_unread=True
        ),
        "expected_classification": "Unknown",
        "expected_team": "Support Team"
    }
]


def get_compliance_documents():
    """Return sample compliance documents"""
    return COMPLIANCE_DOCS


def get_sample_emails():
    """Return sample test emails"""
    return [item["email"] for item in SAMPLE_EMAILS]


def get_test_cases():
    """Return detailed test cases with expectations"""
    return SAMPLE_EMAILS
