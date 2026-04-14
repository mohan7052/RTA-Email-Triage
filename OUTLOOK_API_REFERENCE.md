# API Reference - Outlook Integration Endpoints

## Authentication Endpoints

### 1. Initiate Outlook OAuth Login

**Endpoint**: `GET /api/triage/auth/outlook/login`

**Purpose**: Generate OAuth authorization URL for user login

**Parameters**:
| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `redirect_uri` | string | No | `http://localhost:8000/auth/outlook/callback` | Where to redirect after user authorizes |
| `client_id` | string | No | Reads from `.env` | Azure AD Application ID |
| `client_secret` | string | No | Reads from `.env` | Azure AD Client Secret |

**Response** (200 OK):
```json
{
  "auth_url": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?client_id=...",
  "message": "Visit the URL to authorize RTA Email Triage System to access your Outlook mailbox"
}
```

**Example**:
```bash
curl -X GET "http://localhost:8000/api/triage/auth/outlook/login" \
  -H "Content-Type: application/json"
```

---

### 2. Handle OAuth Callback

**Endpoint**: `POST /api/triage/auth/outlook/callback`

**Purpose**: Exchange authorization code for access token

**Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `code` | string | Yes | Authorization code from OAuth redirect |

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Successfully authenticated with Outlook",
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "expires_in": 3600
}
```

**Error Response** (500):
```json
{
  "detail": "Token exchange failed: [error message]"
}
```

**Example**:
```bash
# After user authorizes, the browser redirects to:
# http://localhost:8000/auth/outlook/callback?code=M.R3_BAY...&state=...

# Extract the code and call:
curl -X POST "http://localhost:8000/api/triage/auth/outlook/callback?code=M.R3_BAY..." \
  -H "Content-Type: application/json"
```

---

## Email Fetching Endpoints

### 3. Fetch Emails from Outlook

**Endpoint**: `GET /api/triage/outlook/fetch-emails`

**Purpose**: Fetch emails directly from Outlook inbox

**Parameters**:
| Parameter | Type | Required | Default | Min-Max | Description |
|-----------|------|----------|---------|---------|-------------|
| `unread_only` | boolean | No | `true` | - | Only fetch unread emails |
| `limit` | integer | No | `20` | 1-100 | Maximum number of emails to fetch |

**Response** (200 OK):
```json
{
  "total_fetched": 5,
  "emails": [
    {
      "email_id": "AAMkADI5<unique_id>",
      "subject": "Why was my transaction rejected?",
      "sender": "customer@example.com",
      "received": "2024-04-14T10:30:00"
    },
    {
      "email_id": "AAMkADI5<another_id>",
      "subject": "Bank account update request",
      "sender": "customer2@example.com",
      "received": "2024-04-14T09:15:00"
    }
  ]
}
```

**Error Response** (500):
```json
{
  "detail": "Error fetching Outlook emails: [error]"
}
```

**Example**:
```bash
# Fetch 10 most recent unread emails
curl -X GET "http://localhost:8000/api/triage/outlook/fetch-emails?unread_only=true&limit=10" \
  -H "Content-Type: application/json"

# Fetch all emails (read and unread)
curl -X GET "http://localhost:8000/api/triage/outlook/fetch-emails?unread_only=false&limit=50" \
  -H "Content-Type: application/json"
```

---

### 4. Fetch and Process Emails

**Endpoint**: `POST /api/triage/outlook/fetch-and-process`

**Purpose**: Fetch emails from Outlook and process through full triage pipeline

**Parameters**:
| Parameter | Type | Required | Default | Min-Max | Description |
|-----------|------|----------|---------|---------|-------------|
| `unread_only` | boolean | No | `true` | - | Only process unread emails |
| `limit` | integer | No | `10` | 1-50 | Max emails to process |
| `auto_reply` | boolean | No | `false` | - | Auto-send replies for auto-response cases |
| `auto_mark_read` | boolean | No | `true` | - | Mark processed emails as read |

**Response** (200 OK):
```json
{
  "total_fetched": 10,
  "total_processed": 10,
  "results": [
    {
      "email_id": "AAMkADI5<id1>",
      "classification": "Transaction Rejection",
      "action": "Auto-Reply",
      "assigned_team": "Transactions Team",
      "requires_review": false
    },
    {
      "email_id": "AAMkADI5<id2>",
      "classification": "Legal Heir Claim",
      "action": "Escalate",
      "assigned_team": "Legal Team",
      "requires_review": true
    },
    {
      "email_id": "AAMkADI5<id3>",
      "classification": "Bank Account Update",
      "action": "Ask Info",
      "assigned_team": "KYC Team",
      "requires_review": false
    }
  ]
}
```

**Example**:
```bash
# Fetch and process 10 unread emails, enable auto-reply
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{
    "unread_only": true,
    "limit": 10,
    "auto_reply": false,
    "auto_mark_read": true
  }'

# Process all emails (50), enable auto-reply
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{
    "unread_only": false,
    "limit": 50,
    "auto_reply": true,
    "auto_mark_read": true
  }'
```

**Important Notes**:
- ⚠️ Start with `auto_reply=false` to test results
- Only auto-replies safe query types: General Inquiry, Contact Request, Capital Gains
- Escalates: Legal Heir Claim, Transaction Rejection, Bank Account Update
- Auto-marking as read helps prevent reprocessing

---

### 5. Start Background Polling

**Endpoint**: `POST /api/triage/outlook/polling/start`

**Purpose**: Start automatic polling of Outlook inbox

**Parameters**:
| Parameter | Type | Required | Default | Min-Max | Description |
|-----------|------|----------|---------|---------|-------------|
| `interval_minutes` | integer | No | `5` | 1-60 | Poll interval in minutes |

**Response** (200 OK):
```json
{
  "status": "polling_started",
  "interval_minutes": 5,
  "message": "Polling will check for new emails every 5 minutes",
  "note": "Implement background task scheduler (Celery/APScheduler) for production"
}
```

**Example**:
```bash
# Start polling every 5 minutes
curl -X POST "http://localhost:8000/api/triage/outlook/polling/start?interval_minutes=5"

# Poll every 2 minutes (more frequent)
curl -X POST "http://localhost:8000/api/triage/outlook/polling/start?interval_minutes=2"
```

**Production Note**:
This endpoint requires background task scheduling. For production:
- Use **Celery** with Redis
- Use **APScheduler** for lightweight deployments
- Use **Azure Timer Functions** for serverless

---

## Response Status Codes

| Code | Meaning | When It Happens |
|------|---------|-----------------|
| 200 | OK | Successful operation |
| 400 | Bad Request | Missing credentials or invalid parameters |
| 401 | Unauthorized | Token expired or invalid |
| 500 | Server Error | API error, network issue, or misconfiguration |

---

## Python Client Example

```python
import asyncio
import requests
from src.modules.outlook_client import OutlookGraphClient

class TriageAI:
    def __init__(self, client_id, client_secret):
        self.client = OutlookGraphClient(client_id, client_secret)
    
    async def authenticate(self, auth_code):
        """Exchange code for access token"""
        await self.client.get_access_token(auth_code, "http://localhost:8000/auth/outlook/callback")
    
    async def fetch_all_emails(self):
        """Fetch all unread emails"""
        emails = await self.client.fetch_emails(unread_only=True, limit=100)
        return emails
    
    async def fetch_emails_paginated(self):
        """Fetch with pagination"""
        all_emails = []
        async for batch in self.client.fetch_emails_paginated(limit_per_batch=50):
            all_emails.extend(batch)
            print(f"Fetched batch of {len(batch)} emails")
        return all_emails
    
    async def process_batch(self, emails):
        """Process multiple emails"""
        results = []
        for email in emails:
            # Send via API
            response = requests.post(
                "http://localhost:8000/api/triage/process-email",
                json=email.dict()
            )
            result = response.json()
            results.append(result)
        return results

# Usage
async def main():
    triage = TriageAI("client_id", "client_secret")
    
    # Get access token
    await triage.authenticate("auth_code_from_oauth")
    
    # Fetch and process
    emails = await triage.fetch_all_emails()
    results = await triage.process_batch(emails)
    
    for result in results:
        print(f"{result['classification']} -> {result['assigned_team']}")

asyncio.run(main())
```

---

## Rate Limiting

Microsoft Graph API enforces rate limits:

| Limit | Value |
|-------|-------|
| Per app | 2000 requests/minute |
| Per user | ~250 requests/minute |
| Batch size | 50 emails recommended |

System automatically handles backoff/retry.

---

## Workflow Examples

### Daily Digest

```bash
# Every morning, fetch and process all overnight emails
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{"unread_only": false, "limit": 100, "auto_reply": true}'
```

### Real-Time Processing with Auto-Reply

```bash
# Run every 5 minutes with auto-reply enabled
while true; do
  curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
    -H "Content-Type: application/json" \
    -d '{"unread_only": true, "limit": 20, "auto_reply": true}'
  
  sleep 300  # 5 minutes
done
```

### Manual Batch Processing

```bash
# Process specific set of emails
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{
    "unread_only": false,
    "limit": 50,
    "auto_reply": false,
    "auto_mark_read": false
  }'
```

---

## Error Handling

### Missing Credentials

**Error**:
```json
{
  "detail": "Azure AD credentials not provided. Set AZURE_CLIENT_ID and AZURE_CLIENT_SECRET in .env"
}
```

**Solution**: 
1. Check `.env` file exists
2. Verify `AZURE_CLIENT_ID` and `AZURE_CLIENT_SECRET` are set
3. Restart server

### Invalid Redirect URI

**Error**:
```json
{
  "detail": "Token exchange failed: AADSTS50011: The redirect URI ... is not registered"
}
```

**Solution**:
1. Go to Azure Portal
2. App registration → Authentication
3. Add/verify redirect URI: `http://localhost:8000/auth/outlook/callback`

### Insufficient Permissions

**Error**:
```json
{
  "detail": "Token exchange failed: AADSTS65001: User or admin has not consented"
}
```

**Solution**:
1. Go to API permissions
2. Grant admin consent for Mail.Read, Mail.ReadWrite
3. Click "Grant admin consent for [Organization]"

---

**Last Updated**: April 2024  
**API Version**: v1.0
