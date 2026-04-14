"""
Outlook Integration Setup Guide
Quick terminal walkthrough for Azure AD app registration
"""

def print_setup_guide():
    guide = """
╔════════════════════════════════════════════════════════════════════════════╗
║                   OUTLOOK INTEGRATION SETUP GUIDE                           ║
║         RTA Email Triage System - Microsoft Graph API Integration          ║
╚════════════════════════════════════════════════════════════════════════════╝

📋 PREREQUISITES:
   ✓ Azure Subscription (free tier available)
   ✓ Microsoft 365 / Office 365 account
   ✓ Admin access to Azure Portal

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 1️⃣  REGISTER APPLICATION IN AZURE AD
────────────────────────────────────────────

1. Go to: https://portal.azure.com
2. Search for "Azure Active Directory"
3. Click "App registrations" → "New registration"
4. Fill in form:
   Name:                    RTA Email Triage System
   Supported account types: Accounts in any org directory...
   Redirect URI:            http://localhost:8000/auth/outlook/callback
5. Click "Register"

✅ SAVE THIS: Application (client) ID → Copy to notepad

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 2️⃣  CREATE CLIENT SECRET
─────────────────────────────

1. In your app registration → "Certificates & secrets"
2. Click "New client secret"
3. Description: RTA Triage System
4. Expires: 24 months
5. Click "Add"
6. 🔐 COPY THE VALUE (Secret) → Save securely!
   ⚠️  This will ONLY show once!

✅ SAVE THIS: Client Secret Value

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 3️⃣  ADD API PERMISSIONS
─────────────────────────────

1. Go to "API permissions"
2. Click "Add a permission"
3. Search for and select "Microsoft Graph"
4. Choose "Delegated permissions"
5. Search for and ADD these:
   ☑ Mail.Read
   ☑ Mail.ReadWrite
   ☑ MailboxSettings.Read
6. Click "Grant admin consent for [Organization]"

✅ Info: Once granted, you should see "Granted" status

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 4️⃣  GATHER CREDENTIALS
────────────────────────────

Go back to "Overview" tab and COPY:

📌 Application (Client) ID:
   ________________________________

📌 Directory (Tenant) ID:
   ________________________________
   (You can also use "common" for multi-tenant)

📌 Client Secret (from Step 2):
   ________________________________

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 5️⃣  CONFIGURE APPLICATION
───────────────────────────────

1. Open: .env
2. Update these lines:

   AZURE_CLIENT_ID=<paste-client-id-here>
   AZURE_CLIENT_SECRET=<paste-secret-here>
   AZURE_TENANT_ID=common
   ENABLE_GRAPH_API=true

3. Save file

🔒 Security note: Never commit .env with real credentials!

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 6️⃣  TEST OUTLOOK INTEGRATION
──────────────────────────────────

1. Start API server:
   python main.py

2. Open browser:
   http://localhost:8000/docs

3. Look for "Outlook" section at bottom

4. Click "/auth/outlook/login" → "Try it out" → "Execute"

5. Copy the "auth_url" from response

6. Visit the auth_url in browser

7. Click "Accept" to grant permissions

8. You'll be redirected back with a token ✅

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 7️⃣  FETCH EMAILS
─────────────────────

In Swagger UI (/docs):

1. Click "/outlook/fetch-and-process"
2. Try it out
3. Set parameters:
   - unread_only: true
   - limit: 10
   - auto_reply: false (start with false!)
4. Execute

✅ Should show fetched and processed emails!

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🎉 SUCCESS! You now have Outlook integration!

Next Steps:
  1. Test with sample emails
  2. Review triage results
  3. Enable auto_reply (carefully!)
  4. Set up background polling
  5. Deploy to production

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📚 FULL DOCUMENTATION:
   See: OUTLOOK_INTEGRATION.md

🆘 TROUBLESHOOTING:
   See: DEPLOYMENT.md → Security Considerations
        OUTLOOK_INTEGRATION.md → Troubleshooting section

    """
    print(guide)


if __name__ == "__main__":
    print_setup_guide()
