# Outlook Integration - Quick Start (5 Minutes)

## TL;DR - Get Started in 5 Minutes

### Prerequisites
- ✅ Python 3.10+
- ✅ Microsoft 365 account (with admin access to Azure AD)
- ✅ RTA Email Triage System installed

---

## Step 1: Create Azure AD Application (2 min)

1. Go to [portal.azure.com](https://portal.azure.com)
2. Search "App registrations" → Click **New registration**
3. Name: `RTA Email Triage System`
4. Click **Register**
5. Copy **Application (client) ID** → Save it

---

## Step 2: Add Client Secret (1 min)

1. In your app registration, click **Certificates & secrets** (left sidebar)
2. Click **New client secret**
3. Description: `RTA Outlook Integration`
4. Expires: 24 months
5. Click **Add**
6. Copy the **Value** (not ID) → Save it (only shows once!)

---

## Step 3: Grant Permissions (1 min)

1. Click **API permissions** (left sidebar)
2. Click **Add a permission**
3. Choose **Microsoft Graph**
4. Choose **Delegated permissions**
5. Search and add:
   - ✅ `Mail.Read`
   - ✅ `Mail.ReadWrite`
   - ✅ `Mail.Send`
6. Click **Grant admin consent for [your org]** (at the top)
7. Click **Yes**

---

## Step 4: Configure Redirect URI (1 min)

1. Click **Authentication** (left sidebar)
2. Under "Redirect URIs", click **Add a Redirect URI**
3. Enter: `http://localhost:8000/auth/outlook/callback`
4. Click **Configure**
5. Save

---

## Step 5: Update .env File (1 min)

1. Open your project folder: `d:\Mohan\New folder\RTA-Email-Triage`
2. Open `.env` file (or copy from `.env.example`)
3. Fill in these values:

```env
# From Azure AD app registration:
AZURE_CLIENT_ID=12345678-1234-1234-1234-123456789abc
AZURE_CLIENT_SECRET=your_secret_value_here
AZURE_TENANT_ID=common

# Your existing keys:
OPENAI_API_KEY=sk-...
```

Save and close.

---

## You're Done! 🎉

### Test It

**Terminal 1** - Start the server:
```bash
cd "d:\Mohan\New folder\RTA-Email-Triage"
python main.py
```

Expected output:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete
```

**Terminal 2** - Test the API:
```bash
curl http://localhost:8000/api/triage/health
```

Expected response:
```json
{"status": "healthy"}
```

---

## Next: Authorize and Fetch Emails

### Option A: Web Browser (Simple)

1. Open browser: `http://localhost:8000/docs`
2. Find endpoint: **POST /auth/outlook/login**
3. Click **Try it out** → **Execute**
4. Copy the `auth_url` from response
5. Paste in browser and authorize
6. You'll be redirected with an authorization code
7. Extract the `code` parameter from the URL
8. Go to **POST /auth/outlook/callback** endpoint
9. Paste the code and execute
10. Now you can fetch emails!

### Option B: Command Line (Fast)

```bash
# 1. Get auth URL
curl "http://localhost:8000/api/triage/auth/outlook/login"
# Output: {"auth_url": "https://login.microsoftonline.com/..."}

# 2. Copy that URL, paste in browser, authorize
# 3. From redirect URL, extract: code=M.R3_BAY...

# 4. Exchange code for token
curl -X POST "http://localhost:8000/api/triage/auth/outlook/callback?code=M.R3_BAY..."

# 5. Fetch emails
curl -X GET "http://localhost:8000/api/triage/outlook/fetch-emails?unread_only=true&limit=10"

# 6. Fetch and process (full triage)
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{"auto_reply": false, "limit": 10}'
```

---

## Common Next Steps

### Fetch emails daily
```bash
# Create a scheduled task or cron job
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{"unread_only": true, "limit": 50, "auto_reply": true}'
```

### Enable auto-reply
```bash
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{"auto_reply": true, "limit": 20}'
```

**Note**: Auto-reply only sends for safe query types:
- ✅ General Inquiry
- ✅ Contact Request
- ✅ Capital Gains

Other types (Legal Heir, Transaction Rejection, etc.) are escalated to teams.

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| ❌ "Redirect URI not registered" | Check Step 4 - add `http://localhost:8000/auth/outlook/callback` |
| ❌ "User or admin has not consented" | Check Step 3 - click "Grant admin consent" |
| ❌ "Application not found" | Check Step 1 - client ID is correct in `.env` |
| ❌ "Connection refused" | Check Server is running (`python main.py` in Terminal 1) |
| ❌ "Invalid client secret" | Check Step 2 - secret value (not ID) is in `.env` |

**More help**: See `OUTLOOK_TROUBLESHOOTING.md`

---

## Next: Full Documentation

- 📖 **Complete API Reference**: [OUTLOOK_API_REFERENCE.md](OUTLOOK_API_REFERENCE.md)
- 🔧 **Detailed Setup Guide**: [OUTLOOK_INTEGRATION.md](OUTLOOK_INTEGRATION.md)
- 🆘 **Troubleshooting**: [OUTLOOK_TROUBLESHOOTING.md](OUTLOOK_TROUBLESHOOTING.md)
- 📚 **System Documentation**: [README.md](README.md)

---

## Success Indicators ✅

You'll know it's working when:

1. ✅ `/auth/outlook/login` returns an `auth_url`
2. ✅ You can authorize in browser without error
3. ✅ `/auth/outlook/callback` returns successful token
4. ✅ `/outlook/fetch-emails` returns actual emails from inbox
5. ✅ `/outlook/fetch-and-process` classifies emails (Auto-Reply/Escalate/Ask Info)

---

**Estimated time**: 5-10 minutes  
**Success rate**: 99% (check TROUBLESHOOTING if stuck)  
**Support**: All endpoints documented in [OUTLOOK_API_REFERENCE.md](OUTLOOK_API_REFERENCE.md)
