# Outlook Integration Troubleshooting Guide

## Common Issues and Solutions

---

## 🔴 Issue 1: "Token exchange failed: AADSTS50011 - Redirect URI not registered"

### Symptoms
```
Error: Token exchange failed: AADSTS50011: The redirect URI 
'http://localhost:8000/auth/outlook/callback' is not registered 
for the application
```

### Root Cause
The redirect URI specified when calling `/auth/outlook/login` doesn't match the URIs registered in Azure AD.

### Solution

**Step 1**: Go to [Azure Portal](https://portal.azure.com)

**Step 2**: Navigate to Azure AD → App Registrations → Your RTA App

**Step 3**: Click **Authentication** from left sidebar

**Step 4**: Under "Redirect URIs", you should see registered URIs:
```
http://localhost:8000/auth/outlook/callback
https://yourdomain.com/auth/outlook/callback  (if using production)
```

**Step 5**: If missing, click **"Add a Redirect URI"**:
- Platform: Web
- Redirect URI: `http://localhost:8000/auth/outlook/callback`
- Click **Configure**

**Step 6**: Restart your application:
```bash
python main.py
```

**Step 7**: Try login again

---

## 🔴 Issue 2: "AADSTS65001 - User or admin has not consented"

### Symptoms
```
Error: Token exchange failed: AADSTS65001: 
User or admin has not consented to use the application with ID
```

### Root Cause
Your Azure AD app doesn't have the required permissions, or admin hasn't granted consent.

### Solution

**For Development (User Consent)**:

**Step 1**: Go to Azure Portal → App Registrations → Your RTA App

**Step 2**: Click **API Permissions** from left sidebar

**Step 3**: Click **"Add a permission"**

**Step 4**: Select **Microsoft Graph**

**Step 5**: Choose **Delegated permissions** and add:
- ✅ Mail.Read
- ✅ Mail.ReadWrite
- ✅ Mail.Send

**Step 6**: Click **"Add permissions"**

**Step 7**: Click **"Grant admin consent for [Organization]"** (requires admin account)

**For Production (Admin Consent)**:

If you're not an admin, ask your Azure AD administrator to:
1. Go to Azure Portal
2. Navigate to App Registrations → Your RTA App
3. Click API Permissions
4. Click "Grant admin consent for [Organization]"
5. Confirm

**Step 8**: Restart your application and try again

---

## 🔴 Issue 3: "AADSTS700016 - Application not found in directory"

### Symptoms
```
Error: Token exchange failed: AADSTS700016: 
Application with identifier 'xxxxxxxx-xxxx...' was not found in the directory
```

### Root Cause
The `AZURE_CLIENT_ID` in your `.env` doesn't match any app in Azure AD.

### Solution

**Step 1**: Verify `.env` file:
```bash
cat .env  # or edit .env
```

**Step 2**: Check the `AZURE_CLIENT_ID` value - it should look like:
```
AZURE_CLIENT_ID=12345678-1234-1234-1234-123456789abc
```

**Step 3**: Get the correct ID from Azure Portal:
- Go to Azure AD → App Registrations → Your RTA App
- Copy the **Application (client) ID** field

**Step 4**: Update `.env`:
```
AZURE_CLIENT_ID=<paste_correct_id_here>
```

**Step 5**: Restart:
```bash
python main.py
```

---

## 🟡 Issue 4: "Connection refused: http://localhost:8000"

### Symptoms
```
Connection refused or No module named 'src'
```

### Root Cause
Either the server isn't running, or you're calling the API from the wrong location.

### Solution

**Check if server is running**:
```bash
# Terminal 1: Start server
cd "d:\Mohan\New folder\RTA-Email-Triage"
python main.py
```

**Expected output**:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete
```

**From another terminal, test**:
```bash
# Terminal 2: Test API
curl http://localhost:8000/api/triage/health
```

**Expected response**:
```json
{"status": "healthy"}
```

---

## 🟡 Issue 5: "No such file or directory: .env"

### Symptoms
```
FileNotFoundError: [Errno 2] No such file or directory: '.env'
```

### Root Cause
The `.env` file doesn't exist or is in the wrong location.

### Solution

**Step 1**: Create `.env` from template:
```bash
# Copy template
cp .env.example .env

# Or on Windows:
copy .env.example .env
```

**Step 2**: Edit `.env` and fill in credentials:
```
OPENAI_API_KEY=sk-...
AZURE_CLIENT_ID=12345678-...
AZURE_CLIENT_SECRET=your_secret...
AZURE_TENANT_ID=your_tenant...
```

**Step 3**: Save and restart:
```bash
python main.py
```

---

## 🟡 Issue 6: "Invalid client secret"

### Symptoms
```
Error: Token exchange failed: AADSTS7000215: 
Invalid client secret provided
```

### Root Cause
The `AZURE_CLIENT_SECRET` in `.env` is incorrect or expired.

### Solution

**Step 1**: Go to Azure Portal → App Registrations → Your RTA App

**Step 2**: Click **Certificates & secrets** from left sidebar

**Step 3**: Under "Client secrets", check if there's an active secret

**Step 4**: If expired/missing, click **"New client secret"**:
- Description: "RTA Email Triage System"
- Expires: 24 months
- Click **Add**

**Step 5**: Copy the **Value** (not ID) - you have only 1 chance!

**Step 6**: Update `.env`:
```
AZURE_CLIENT_SECRET=<paste_value_here>
```

**Step 7**: Restart:
```bash
python main.py
```

---

## 🟡 Issue 7: "Scope .default not found"

### Symptoms
```
Error: Token exchange failed: AADSTS65001: 
The user or administrator has not consented to use the application
```

### Root Cause
Usually same as Issue 2 - permissions not granted.

### Solution
Follow **Issue 2** solution above.

---

## 🟢 Issue 8: Emails fetched but not processing (401 Unauthorized)

### Symptoms
```
POST /outlook/fetch-and-process returns 401 Unauthorized
```

### Root Cause
Your access token has expired or wasn't stored correctly.

### Solution

**Step 1**: Check token expiration:
```python
# In src/modules/outlook_client.py
# Tokens expire after 60 minutes
```

**Step 2**: Re-authenticate:
```bash
# Call login endpoint again
curl "http://localhost:8000/api/triage/auth/outlook/login"

# Visit the provided URL and authorize
# You'll be redirected to callback with code
# Then call:
curl -X POST "http://localhost:8000/api/triage/auth/outlook/callback?code=M.R3_BAY..."
```

**Step 3**: Try `/fetch-and-process` again

---

## 🟢 Issue 9: Very slow email fetching

### Symptoms
- Fetching 50 emails takes > 30 seconds
- API times out

### Root Cause
- Too many emails being fetched at once
- Network latency to Microsoft servers
- Large email sizes

### Solution

**Option 1**: Reduce batch size:
```bash
# Instead of 100 emails, fetch 20
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process?limit=20"
```

**Option 2**: Enable pagination in code:
```python
# In your script
async for batch in client.fetch_emails_paginated(limit_per_batch=20):
    # Process 20 at a time
    for email in batch:
        process_email(email)
```

**Option 3**: Increase timeout in `config.py`:
```python
OUTLOOK_REQUEST_TIMEOUT = 60  # Up from 30
```

**Option 4**: Use `unread_only=true`:
```bash
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process?unread_only=true"
```

---

## 🟢 Issue 10: Auto-reply not sending

### Symptoms
- `auto_reply=true` but no replies sent
- No error message

### Root Cause
- Email classified as high-risk (escalate/ask-info), not auto-reply
- Missing `Mail.Send` permission

### Solution

**Check classification**:
```bash
curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process" \
  -H "Content-Type: application/json" \
  -d '{"auto_reply": false}' | grep "action"
```

Only these actions auto-reply:
- ✅ Auto-Reply: General Inquiry, Contact Request, Capital Gains
- ❌ Escalate: Legal Heir, Transaction Rejection, Bank Update
- ❌ Ask Info: Missing critical fields

**Check permissions**:
Go to Azure Portal → App Registrations → API Permissions → ensure `Mail.Send` is granted

**Enable debug logging**:
```python
# In main.py
import logging
logging.basicConfig(level=logging.DEBUG)
```

---

## 🔧 Debugging Checklist

Use this checklist when something goes wrong:

- [ ] Is `.env` created and filled with correct values?
- [ ] Are credentials for AZURE_CLIENT_ID and AZURE_CLIENT_SECRET correct?
- [ ] Is redirect URI registered in Azure Portal?
- [ ] Are API permissions (Mail.Read, Mail.ReadWrite, Mail.Send) granted?
- [ ] Has admin given consent for these permissions?
- [ ] Is the main application running (`python main.py`)?
- [ ] Is the access token still valid (< 60 min old)?
- [ ] Are you using correct email classification for auto-reply?
- [ ] Is the internet connection working?
- [ ] Did you check the application logs?

---

## 📋 Health Check

Run this to verify everything is working:

```bash
#!/bin/bash
echo "🔍 RTA Email Triage System Health Check"
echo ""

# Check 1: Python environment
echo "✓ Check 1: Python version"
python --version

# Check 2: Dependencies
echo "✓ Check 2: Required packages"
pip list | grep -E "fastapi|msgraph|azure-identity"

# Check 3: .env file
echo "✓ Check 3: .env file"
if [ -f ".env" ]; then
    echo "  ✅ .env exists"
    if grep -q "AZURE_CLIENT_ID" .env; then
        echo "  ✅ AZURE_CLIENT_ID set"
    else
        echo "  ❌ AZURE_CLIENT_ID missing"
    fi
else
    echo "  ❌ .env NOT found"
fi

# Check 4: Server health
echo "✓ Check 4: Server status"
curl -s http://localhost:8000/api/triage/health | grep -q "healthy"
if [ $? -eq 0 ]; then
    echo "  ✅ Server running"
else
    echo "  ❌ Server not responding (start with: python main.py)"
fi

# Check 5: Outlook connectivity
echo "✓ Check 5: Outlook setup"
curl -s http://localhost:8000/api/triage/auth/outlook/login | grep -q "auth_url"
if [ $? -eq 0 ]; then
    echo "  ✅ Can generate auth URL"
else
    echo "  ❌ Cannot generate auth URL - check credentials"
fi

echo ""
echo "✅ Health check complete!"
```

Save as `health_check.sh` and run:
```bash
chmod +x health_check.sh
./health_check.sh
```

---

## 💡 Pro Tips

1. **Test without auto-reply first**:
   ```bash
   curl -X POST "http://localhost:8000/api/triage/outlook/fetch-and-process?auto_reply=false"
   ```

2. **Check logs**:
   ```bash
   tail -f logs/triage_system.log
   ```

3. **Monitor token expiration**:
   ```python
   # In outlook_client.py: tokens refresh automatically
   # Max expiry: 60 minutes
   ```

4. **Rate limits**:
   - 2000 requests/minute per app
   - 250 requests/minute per user
   - Use pagination: `limit=20` per API call

5. **Production security**:
   - Use Azure Key Vault for credentials
   - Enable HTTPS (not HTTP)
   - Restrict API access with authentication

---

## 🆘 Still Having Issues?

**Collect diagnostic info**:
```bash
# 1. Server logs
cat logs/triage_system.log

# 2. Your .env values (mask secrets!)
cat .env | grep -v SECRET

# 3. Python version
python --version

# 4. Installed packages
pip list

# 5. Network test
curl -v http://localhost:8000/api/triage/health
```

**Share in your request**:
1. Exact error message
2. Steps you took before error
3. Diagnostic info from above
4. Output of health check script

---

**Last Updated**: April 2024  
**For**: RTA Email Triage System with Outlook Integration
