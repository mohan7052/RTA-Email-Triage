# 📧 Outlook Integration Guide

## Overview

The RTA Email Triage System now includes **complete Microsoft Outlook/Graph API integration** to automatically fetch and process emails directly from Outlook.

---

## Prerequisites

1. **Microsoft Office 365 / Outlook Account**
2. **Azure AD Tenant** (Get free at https://azure.microsoft.com)
3. **Azure Client ID & Secret** (Register app in Azure Portal)

---

## Setup Steps

### Step 1: Register Application in Azure AD

1. Go to **Azure Portal** → https://portal.azure.com
2. Search for **"Azure Active Directory"**
3. Click **"App registrations"** → **"New registration"**

Fill in:
- **Name**: `RTA Email Triage System`
- **Supported account types**: `Accounts in any organizational directory and personal accounts`
- **Redirect URI**: `http://localhost:8000/auth/outlook/callback`

Click **Register**

### Step 2: Create Client Secret

1. In your app registration, go to **"Certificates & secrets"**
2. Click **"New client secret"**
3. Set expiry: `24 months`
4. Click **Add**
5. **Copy the Value** (not ID) → Save securely

### Step 3: Add API Permissions

1. Go to **"API permissions"**
2. Click **"Add a permission"**
3. Select **"Microsoft Graph"** → **"Delegated permissions"**
4. Search and add:
   - `Mail.Read`
   - `Mail.ReadWrite`
   - `MailboxSettings.Read`
5. Click **"Grant admin consent"**

### Step 4: Get Your Client ID

1. Go to **"Overview"**
2. Copy **Application (client) ID**
3. Copy **Directory (tenant) ID** (or use `common`)

### Step 5: Configure Application

Update `.env` file:

```env
AZURE_CLIENT_ID=your-client-id-here
AZURE_CLIENT_SECRET=your-client-secret-here
AZURE_TENANT_ID=your-tenant-id-or-common
ENABLE_GRAPH_API=true
```

---

## Usage

### Option 1: Web Browser Flow (Easiest)

```bash
# 1. Start the API server
python main.py

# 2. Visit in browser
http://localhost:8000/docs

# 3. Scroll to Outlook section
# 4. Click "Try it out" on "/auth/outlook/login"
# 5. Click Execute
# 6. Follow link to authorize
# 7. Accept permissions
# 8. Redirected back with token
```

### Option 2: cURL Commands

**Step 1: Get Authorization URL**
```bash
curl "http://localhost:8000/api/triage/auth/outlook/login" \
  -H "Content-Type: application/json"

# Returns: { "auth_url": "https://login.microsoftonline.com/..." }
```

**Step 2: Visit URL and authorize**
```
Visit the URL from Step 1 in your browser
Click "Accept" permissions
You'll be redirected to: http://localhost:8000/auth/outlook/callback?code=...
```

**Step 3: Exchange code for token**
```bash
curl -X POST "http://localhost:8000/api/triage/auth/outlook/callback?code=YOUR_AUTH_CODE"
```

### Option 3: Python Script

```python
import asyncio
import aiohttp
from src.modules.outlook_client import OutlookGraphClient

async def test_outlook():
    # Initialize client
    client = OutlookGraphClient(
        client_id="your-client-id",
        client_secret="your-client-secret"
    )
    
    # Get auth URL
    auth_url = client.get_auth_url("http://localhost:8000/auth/outlook/callback")
    print(f"Visit: {auth_url}")
    
    # After user authorizes, exchange code for token
    auth_code = input("Enter auth code: ")
    await client.get_access_token(auth_code, "http://localhost:8000/auth/outlook/callback")
    
    # Fetch and process emails
    emails = await client.fetch_emails(unread_only=True, limit=10)
    print(f"Fetched {len(emails)} emails")
    
    for email in emails:
        print(f"\nFrom: {email.sender_email}")
        print(f"Subject: {email.subject}")
        print(f"Body: {email.body_text[:100]}...")

# Run
asyncio.run(test_outlook())
```

---

## API Endpoints

### Authentication

**1. Initiate OAuth Login**
```
GET /api/triage/auth/outlook/login

Query Parameters:
- redirect_uri (optional): Where to redirect after login
- client_id (optional): Azure app ID (uses .env if not provided)
- client_secret (optional): Azure secret (uses .env if not provided)

Response:
{
  "auth_url": "https://login.microsoftonline.com/...",
  "message": "Visit the URL to authorize..."
}
```

**2. Handle OAuth Callback**
```
GET /api/triage/auth/outlook/callback?code=AUTH_CODE

Response:
{
  "success": true,
  "message": "Successfully authenticated with Outlook",
  "access_token": "eyJ0eXAi...",
  "expires_in": 3600
}
```

### Email Operations

**3. Fetch Emails**
```
GET /api/triage/outlook/fetch-emails

Query Parameters:
- unread_only (bool, default=true): Only fetch unread emails
- limit (int, default=20): Maximum emails to fetch (1-100)

Response:
{
  "total_fetched": 5,
  "emails": [
    {
      "email_id": "AAMkADI5...",
      "subject": "Why was my transaction rejected?",
      "sender": "user@example.com",
      "received": "2024-04-14T10:30:00"
    },
    ...
  ]
}
```

**4. Fetch and Process (Main Operation)**
```
POST /api/triage/outlook/fetch-and-process

Query Parameters:
- unread_only (bool, default=true): Only process unread
- limit (int, default=10): Max emails to process (1-50)
- auto_reply (bool, default=false): Auto-send replies for auto-response cases
- auto_mark_read (bool, default=true): Mark processed as read

Response:
{
  "total_fetched": 10,
  "total_processed": 10,
  "results": [
    {
      "email_id": "AAMkADI5...",
      "classification": "Transaction Rejection",
      "action": "Auto-Reply",
      "assigned_team": "Transactions Team",
      "requires_review": false
    },
    ...
  ]
}
```

**5. Polling (Start Background Fetch)**
```
POST /api/triage/outlook/polling/start

Query Parameters:
- interval_minutes (int, default=5): Check every N minutes (1-60)

Response:
{
  "status": "polling_started",
  "interval_minutes": 5,
  "message": "Polling will check for new emails every 5 minutes"
}

Note: Requires background task scheduler (Celery/APScheduler) for production
```

---

## Complete Workflow Example

```bash
# 1. Start server
python main.py

# 2. Authenticate with Outlook
curl -X POST "http://localhost:8000/api/triage/auth/outlook/login" \
  > auth_response.json

# Get the auth_url from response and open in browser
# After user authorizes, use the code:

curl -X POST "http://localhost:8000/api/triage/auth/outlook/callback?code=M.R3_BAY..."

# 3. Fetch and process emails
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{"unread_only": true, "limit": 10, "auto_reply": true}'

# 4. View results
curl -X GET "http://localhost:8000/api/triage/stats"
```

---

## Auto-Reply Feature

When `auto_reply=true`, the system:
1. Fetches emails from Outlook
2. Processes through triage pipeline
3. **Only for action="Auto-Reply"** cases:
   - Generates compliant response
   - Sends reply directly via Outlook
   - Marks as read

### Safe Auto-Reply Cases
✅ General Inquiry  
✅ Contact Request (simple)  
✅ Capital Gains Statement

### NOT Auto-Replied (Manual Review)
❌ Legal Heir Claim  
❌ Transaction Rejection (needs investigation)  
❌ Bank Account Update (needs verification)  
❌ Unknown queries  

---

## Advanced: Background Polling

For production, use **APScheduler** or **Celery**:

```python
# scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler
from src.modules.outlook_client import get_outlook_client
from src.modules.orchestrator import triage_orchestrator
import asyncio

scheduler = BackgroundScheduler()

async def poll_and_process():
    try:
        outlook = get_outlook_client()
        emails = await outlook.fetch_emails(unread_only=True, limit=20)
        
        for email in emails:
            result = triage_orchestrator.process_email(email)
            # Handle result...
            
    except Exception as e:
        logger.error(f"Polling error: {str(e)}")

def start_polling():
    # Run every 5 minutes
    scheduler.add_job(
        func=lambda: asyncio.run(poll_and_process()),
        trigger="interval",
        minutes=5,
        id="outlook_polling",
        name="Fetch and process Outlook emails"
    )
    scheduler.start()

# In main.py or app startup
start_polling()
```

---

## Troubleshooting

### Error: "Azure AD credentials not provided"

**Solution**: Check `.env` file
```bash
# Make sure these are set:
grep AZURE .env

# Should output:
AZURE_CLIENT_ID=...
AZURE_CLIENT_SECRET=...
```

### Error: "Invalid redirect_uri"

**Solution**: The redirect URI must match exactly in Azure Portal
- App Registration → Authentication
- Redirect URIs must include: `http://localhost:8000/auth/outlook/callback`

### Error: "Insufficient privileges to complete the operation"

**Solution**: Grant admin consent in Azure Portal
1. API permissions → "Grant admin consent for [Organization]"
2. Need Mail.Read + Mail.ReadWrite scopes

### Emails not fetching

**Solution**: Check
1. Token is valid (expires_in > 0)
2. Outlookbox has unread emails
3. Try: `unread_only=false`

---

## Security Considerations

⚠️ **Important**: Never commit `.env` with real credentials to git

```bash
# Add to .gitignore
echo ".env" >> .gitignore

# Store secrets securely:
# - Azure Key Vault
# - Environment variables
# - SecretManager
```

---

## Rate Limits

Microsoft Graph API Rate Limiting:
- **Per app**: 2000 requests/minute
- **Per mailbox**: Variable based on subscription
- **Batch size**: Max 20-50 emails recommended

System configures automatically with backoff/retry

---

## Production Deployment

### Docker

```dockerfile
# In Dockerfile, update to include Graph SDK
RUN pip install -r requirements.txt

# Set environment variables
ENV ENABLE_GRAPH_API=true
ENV AZURE_CLIENT_ID=${AZURE_CLIENT_ID}
ENV AZURE_CLIENT_SECRET=${AZURE_CLIENT_SECRET}
```

### Kubernetes

```yaml
env:
- name: AZURE_CLIENT_ID
  valueFrom:
    secretKeyRef:
      name: azure-secrets
      key: client-id
- name: AZURE_CLIENT_SECRET
  valueFrom:
    secretKeyRef:
      name: azure-secrets
      key: client-secret
```

---

## Next Steps

1. ✅ Set up Azure AD app registration
2. ✅ Configure `.env` with credentials
3. ✅ Test authentication flow
4. ✅ Start fetching emails
5. ✅ Enable auto-reply (carefully!)
6. ✅ Deploy to production

---

## Example: Automated Daily Digest

```python
# Daily report of processed emails
async def daily_report():
    outlook = get_outlook_client()
    
    # Fetch all unread emails
    async for batch in outlook.fetch_emails_paginated(limit_per_batch=50):
        for email in batch:
            result = triage_orchestrator.process_email(email)
            # Log to database
            save_to_audit_log(result)
    
    # Generate report
    stats = {
        "total_emails": 150,
        "auto_replied": 45,
        "escalated": 20,
        "avg_processing_time": 2.3
    }
    
    # Send report to manager
    send_email_report(stats)
```

---

**Outlook Integration Ready!** 🎉
