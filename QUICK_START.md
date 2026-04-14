# 🚀 QUICK START - RTA Email Triage System

Get up and running in **5 minutes**!

---

## Prerequisites

- Python 3.10+
- OpenAI API Key (get it from https://platform.openai.com)
- ~200MB disk space

---

## Step 1: Install (1 minute)

```bash
# Navigate to project
cd RTA-Email-Triage

# Create environment
python -m venv venv

# Activate
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install packages
pip install -r requirements.txt
```

---

## Step 2: Configure (1 minute)

```bash
# Copy config template
cp .env.example .env

# Edit .env and add your OpenAI API key
# Windows:
notepad .env
# macOS/Linux:
nano .env

# Add line:
# OPENAI_API_KEY=sk-your-actual-key-here
```

---

## Step 3: Validate Setup (1 minute)

```bash
# Run validation
python setup.py

# You should see:
# ✓ All dependencies installed!
# ✓ Configuration looks good!
# ✓ All directories exist!
# ✓ All modules imported successfully!
```

---

## Step 4: Load Sample Data & Test (1 minute)

```bash
# Run test suite with sample emails
python tests/test_triage_system.py

# Output will show:
# ✓ Loaded 3 compliance documents
# ✓ 6 sample emails tested
# ✓ All tests COMPLETED SUCCESSFULLY
```

---

## Step 5: Start API Server (1 minute)

```bash
# Start server
python main.py

# You should see:
# INFO: Uvicorn running on http://0.0.0.0:8000
# INFO: RTA Email Triage System Starting
```

---

## Now Use the System

### Option A: Web UI (Easiest)

1. Open browser: `http://localhost:8000/docs`
2. Click on `/api/triage/process-email`
3. Click "Try it out"
4. Paste sample email JSON (see below)
5. Click Execute

### Option B: cURL Command

```bash
curl -X POST http://localhost:8000/api/triage/process-email \
  -H "Content-Type: application/json" \
  -d '{
    "email_id": "test_001",
    "subject": "Why was my transaction rejected?",
    "body_text": "My transaction for Rs. 10,000 was rejected. Folio: ABC123. Please explain.",
    "sender_email": "user@example.com",
    "sender_name": "User",
    "received_date": "2024-04-14T10:00:00",
    "is_unread": true
  }'
```

### Option C: Python Script

```python
import requests

email = {
    "email_id": "test_001",
    "subject": "Why was my transaction rejected?",
    "body_text": "My transaction was rejected...",
    "sender_email": "user@example.com",
    "sender_name": "User",
    "received_date": "2024-04-14T10:00:00",
    "is_unread": True
}

response = requests.post(
    "http://localhost:8000/api/triage/process-email",
    json=email
)

result = response.json()
print(f"Classification: {result['classification']}")
print(f"Team: {result['assigned_team']}")
print(f"Action: {result['action']}")
```

---

## Sample Email JSON

```json
{
  "email_id": "sample_001",
  "subject": "Bank account update request",
  "body_text": "Hello, I want to update my registered bank account. Folio: XYZ123456. New bank: HDFC. Attached: cancelled cheque.",
  "sender_email": "customer@example.com",
  "sender_name": "John Doe",
  "received_date": "2024-04-14T14:30:00",
  "is_unread": true,
  "has_attachments": false
}
```

---

## Expected Output

```json
{
  "email_id": "sample_001",
  "classification": "Bank Account Update",
  "classification_confidence": 0.95,
  "summary": "Customer requesting bank account update with folio number",
  "bullet_points": [
    "Customer: John Doe",
    "Folio: XYZ123456",
    "Action: Bank account update"
  ],
  "extracted_fields": {
    "customer_name": "John Doe",
    "folio_number": "XYZ123456",
    "urgency": "Low",
    "missing_information": []
  },
  "compliance_check_passed": true,
  "suggested_response": "To update your bank account, please submit a request along with a cancelled cheque and valid KYC documents.",
  "action": "Auto-Reply",
  "assigned_team": "KYC Team",
  "requires_human_review": false,
  "processing_time_seconds": 2.34
}
```

---

## API Endpoints Cheat Sheet

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/docs` | GET | Interactive API documentation |
| `/api/triage/process-email` | POST | Process single email |
| `/api/triage/batch-process` | POST | Process multiple emails |
| `/api/triage/result/{email_id}` | GET | Get previous result |
| `/api/triage/upload-compliance-document` | POST | Upload PDF/DOCX documents |
| `/api/triage/health` | GET | Check system health |
| `/api/triage/stats` | GET | Get statistics |

---

## What Gets Processed?

✅ **Classification** - Which category (7 types)  
✅ **Extraction** - Customer name, folio, transaction ID  
✅ **Summary** - 2-3 bullet points for ops team  
✅ **Compliance** - Validated against SEBI/AMFI guidelines  
✅ **Response** - Auto-generated safe reply  
✅ **Routing** - Assigned to correct team  
✅ **Risk** - High/Medium/Low flagged

---

## Common Query Types

| Type | Route | Auto-Reply? |
|------|-------|-------------|
| Transaction Rejection | Transactions Team | Ask Info |
| Bank Account Update | KYC Team | Ask Info |
| General Inquiry | Support Team | ✓ Yes |
| Legal Heir Claim | Legal Team | Escalate |
| Capital Gains | Reporting Team | ✓ Yes |

---

## Next Steps

1. **Upload Compliance Docs**
   ```bash
   curl -X POST http://localhost:8000/api/triage/upload-compliance-document \
     -F "file=@path/to/sebi_guidelines.pdf" \
     -F "doc_type=SEBI_Guideline" \
     -F "version=2.0"
   ```

2. **Test with Real Emails** (modify sample emails with your data)

3. **Deploy to Production** (see DEPLOYMENT.md)

4. **Integrate with Outlook** (Phase 2 - Graph API)

---

## Troubleshooting

**Error: "OPENAI_API_KEY not configured"**
→ Edit `.env` and add your key

**Error: "Connection refused"**
→ Make sure server is running: `python main.py`

**Error: "No module named 'src'"**
→ Run from project root: `cd RTA-Email-Triage`

**Slow responses**
→ First time loading LLM models takes longer (~30s)

---

## Get Help

- 📚 Full Documentation: `README.md`
- 🚀 Deployment Guide: `DEPLOYMENT.md`
- 🧪 Test Suite: `python tests/test_triage_system.py`
- 📝 API Examples: `API_EXAMPLES.py`

---

**Done!** Your RTA Email Triage System is ready! 🎉

Start by visiting: `http://localhost:8000/docs`
