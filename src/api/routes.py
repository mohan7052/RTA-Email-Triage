"""
FastAPI endpoints for Email Triage System
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, UploadFile, File, Query, Request
from fastapi.responses import HTMLResponse
from typing import List, Optional
import uuid
from datetime import datetime
import os
import re
import PyPDF2
from docx import Document

from src.models import (
    RawEmail, TriageResult, ComplianceDocument
)
from src.modules.orchestrator import triage_orchestrator
from src.modules.rag import compliance_rag
from src.modules.outlook_client import get_outlook_client, initialize_outlook_client, get_outlook_status
from src.logger import get_logger

logger = get_logger("api")

router = APIRouter(prefix="/api/triage", tags=["Triage"])

# Storage for results (in production, use persistent database)
triage_results = {}


def _ensure_outlook_client(client_id: Optional[str] = None, client_secret: Optional[str] = None, tenant_id: Optional[str] = None):
    """Ensure global Outlook client is initialized from params or settings.

    If explicit credentials are provided, always reinitialize so that client_secret
    is correctly stored (needed for confidential-client token requests).
    """
    from src.config import settings

    if client_id or client_secret or tenant_id:
        # Explicit credentials supplied – always (re)initialize to capture them
        cid = client_id or settings.AZURE_CLIENT_ID
        csec = client_secret or settings.AZURE_CLIENT_SECRET
        tid = tenant_id or settings.AZURE_TENANT_ID or "common"
        if not cid:
            raise ValueError("AZURE_CLIENT_ID is required")
        return initialize_outlook_client(cid, csec, tid)

    # No credentials supplied – reuse existing client or fall back to settings
    try:
        client = get_outlook_client()

        # Backfill missing credentials from settings for confidential-client flows.
        if not client.client_id and settings.AZURE_CLIENT_ID:
            client.client_id = settings.AZURE_CLIENT_ID
        if not client.client_secret and settings.AZURE_CLIENT_SECRET:
            client.client_secret = settings.AZURE_CLIENT_SECRET
        if not client.tenant_id and settings.AZURE_TENANT_ID:
            client.tenant_id = settings.AZURE_TENANT_ID

        return client
    except Exception:
        cid = settings.AZURE_CLIENT_ID
        csec = settings.AZURE_CLIENT_SECRET
        tid = settings.AZURE_TENANT_ID or "common"
        if not cid:
            raise ValueError("AZURE_CLIENT_ID is required")
        return initialize_outlook_client(cid, csec, tid)


@router.post("/auth/outlook/login")
async def outlook_login(
    redirect_uri: Optional[str] = Query("http://localhost:8000/api/triage/auth/outlook/callback"),
    client_id: Optional[str] = Query(None),
    client_secret: Optional[str] = Query(None)
):
    """
    Initiate Outlook OAuth login
    
    Returns:
        Authorization URL for user to visit
    """
    try:
        from src.config import settings

        resolved_client_id = client_id or settings.AZURE_CLIENT_ID
        resolved_client_secret = client_secret or settings.AZURE_CLIENT_SECRET
        resolved_tenant_id = settings.AZURE_TENANT_ID or "common"

        if not resolved_client_id:
            raise HTTPException(
                status_code=400,
                detail="Azure AD client ID not provided. Set AZURE_CLIENT_ID in .env or pass client_id."
            )
        if not resolved_client_secret:
            raise HTTPException(
                status_code=400,
                detail="Azure AD client secret not provided. Set AZURE_CLIENT_SECRET in .env or pass client_secret."
            )
        
        # Initialize or reuse client
        outlook_client = _ensure_outlook_client(resolved_client_id, resolved_client_secret, resolved_tenant_id)
        
        # Generate auth URL
        auth_url = outlook_client.get_auth_url(redirect_uri)
        
        logger.info("Generated Outlook OAuth URL")
        
        return {
            "auth_url": auth_url,
            "message": "Visit the URL to authorize RTA Email Triage System to access your Outlook mailbox"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error initiating Outlook login: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/auth/outlook/device/start")
async def outlook_device_start(
    client_id: Optional[str] = Query(None),
    client_secret: Optional[str] = Query(None),
    tenant_id: Optional[str] = Query(None),
):
    """Start Microsoft device-code login flow."""
    try:
        client = _ensure_outlook_client(client_id, client_secret, tenant_id)
        payload = await client.start_device_code_flow()
        return {
            "success": True,
            "user_code": payload.get("user_code"),
            "verification_uri": payload.get("verification_uri"),
            "verification_uri_complete": payload.get("verification_uri_complete"),
            "expires_in": payload.get("expires_in"),
            "interval": payload.get("interval"),
            "message": payload.get("message"),
        }
    except ValueError as e:
        logger.error(f"Error starting device login: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        msg = str(e)
        logger.error(f"Error starting device login: {msg}")
        if "AADSTS70002" in msg or "must be marked as 'mobile'" in msg:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Device code flow is disabled for this app registration. "
                    "In Azure Portal, add 'Mobile and desktop applications' platform and enable "
                    "'Allow public client flows', or use Browser OAuth flow instead."
                ),
            )
        raise HTTPException(status_code=500, detail=msg)


@router.post("/auth/outlook/device/complete")
async def outlook_device_complete(
    timeout_seconds: int = Query(180, ge=30, le=600),
    client_id: Optional[str] = Query(None),
    client_secret: Optional[str] = Query(None),
    tenant_id: Optional[str] = Query(None),
):
    """Complete device-code login by polling token endpoint."""
    try:
        from src.config import settings

        previous_device_payload = None
        try:
            previous_client = get_outlook_client()
            previous_device_payload = previous_client.device_code_payload
        except Exception:
            previous_client = None

        # If explicit credentials are provided at completion time, reinitialize client
        # with those credentials, but preserve previously issued device code payload.
        if client_id or client_secret or tenant_id:
            client = _ensure_outlook_client(client_id, client_secret, tenant_id)
            if previous_device_payload and not client.device_code_payload:
                client.device_code_payload = previous_device_payload
        else:
            client = _ensure_outlook_client()

        effective_client_id = client_id or client.client_id or settings.AZURE_CLIENT_ID
        effective_client_secret = client_secret or client.client_secret or settings.AZURE_CLIENT_SECRET

        if not effective_client_secret:
            raise HTTPException(
                status_code=400,
                detail="Device code completion requires AZURE_CLIENT_SECRET for this app registration. Provide client_secret or set AZURE_CLIENT_SECRET in .env."
            )

        logger.info(
            "Completing device login (has_client_id=%s, has_client_secret=%s)",
            bool(effective_client_id),
            bool(effective_client_secret),
        )

        result = await client.complete_device_code_flow(
            timeout_seconds=timeout_seconds,
            client_secret_override=effective_client_secret,
            client_id_override=effective_client_id,
        )
        return {
            "success": True,
            "message": "Device login completed successfully",
            "expires_in": result.get("expires_in"),
        }
    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"Error completing device login: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error completing device login: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/auth/outlook/callback")
async def outlook_callback(
    code: str = Query(...),
    redirect_uri: Optional[str] = Query(None)
):
    """
    Handle Outlook OAuth callback
    
    Args:
        code: Authorization code from OAuth flow
        
    Returns:
        Token information and confirmation
    """
    try:
        outlook_client = _ensure_outlook_client()
        
        # Exchange code for token
        token_result = await outlook_client.get_access_token(code, redirect_uri)
        
        logger.info("Successfully obtained Outlook access token")
        
        return {
            "success": True,
            "message": "Successfully authenticated with Outlook",
            "access_token": token_result.get("access_token")[:20] + "...",  # Don't expose full token
            "expires_in": token_result.get("expires_in")
        }
        
    except Exception as e:
        logger.error(f"Error in Outlook callback: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/auth/outlook/callback", response_class=HTMLResponse)
async def outlook_callback_browser(
    request: Request,
    code: Optional[str] = Query(None),
    error: Optional[str] = Query(None),
    error_description: Optional[str] = Query(None),
):
    """
    Browser-friendly Outlook OAuth callback handler.

    This endpoint is intended as the Azure redirect URI and performs token exchange directly.
    """
    try:
        if error:
            return HTMLResponse(
                content=f"""
                <html><body style='font-family:Segoe UI;padding:24px;'>
                <h2>Outlook Login Failed</h2>
                <p><b>Error:</b> {error}</p>
                <p>{error_description or ''}</p>
                <p>Return to the Streamlit app and retry with the correct redirect URI registered in Azure.</p>
                </body></html>
                """,
                status_code=400,
            )

        if not code:
            return HTMLResponse(
                content="<html><body style='font-family:Segoe UI;padding:24px;'><h2>Missing authorization code</h2><p>No code was provided in callback URL.</p></body></html>",
                status_code=400,
            )

        outlook_client = _ensure_outlook_client()

        # Use the exact callback URL hit by browser (without query string) as redirect_uri.
        # This avoids failures when in-memory last_redirect_uri is lost after reload/restart.
        callback_redirect_uri = str(request.url).split("?", 1)[0]
        await outlook_client.get_access_token(code, redirect_uri=callback_redirect_uri)

        return HTMLResponse(
            content="""
            <html><body style='font-family:Segoe UI;padding:24px;'>
            <h2>Outlook Connected Successfully</h2>
            <p>You can now return to the Streamlit dashboard and click <b>Check Outlook Status</b> or <b>Refresh Inbox</b>.</p>
            </body></html>
            """,
            status_code=200,
        )
    except Exception as e:
        logger.error(f"Error in browser callback: {str(e)}")
        return HTMLResponse(
            content=f"""
            <html><body style='font-family:Segoe UI;padding:24px;'>
            <h2>Outlook Callback Error</h2>
            <p>{str(e)}</p>
            </body></html>
            """,
            status_code=500,
        )


@router.get("/outlook/fetch-emails")
async def fetch_outlook_emails(
    unread_only: bool = Query(True),
    limit: int = Query(20, ge=1, le=100),
    background_tasks: BackgroundTasks = None
):
    """
    Fetch emails directly from Outlook inbox
    
    Args:
        unread_only: Only fetch unread emails
        limit: Maximum number of emails to fetch
        background_tasks: For async processing
        
    Returns:
        List of fetched emails
    """
    try:
        outlook_client = _ensure_outlook_client()
        
        logger.info(f"Fetching {limit} emails from Outlook (unread_only={unread_only})")
        
        # Fetch emails from Outlook
        emails = await outlook_client.fetch_emails(
            unread_only=unread_only,
            limit=limit,
            folder="inbox"
        )
        
        logger.info(f"Fetched {len(emails)} emails from Outlook")
        
        return {
            "total_fetched": len(emails),
            "emails": [
                {
                    "email_id": email.email_id,
                    "subject": email.subject,
                    "sender": email.sender_email,
                    "sender_name": email.sender_name,
                    "received": email.received_date.isoformat(),
                    "is_unread": email.is_unread,
                    "has_attachments": email.has_attachments,
                    "attachment_names": email.attachment_names,
                    "body_text": email.body_text,
                    "body_preview": _build_body_preview(email.body_html, email.body_text)
                }
                for email in emails
            ]
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching Outlook emails: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/outlook/status")
async def outlook_status():
    """Return current Outlook client/token status for UI diagnostics."""
    try:
        _ensure_outlook_client()
    except Exception:
        # Return raw status even if credentials are missing/not configured.
        pass
    return get_outlook_status()


@router.get("/outlook/whoami")
async def outlook_whoami():
    """Return Microsoft identity and mailbox for currently authenticated token."""
    try:
        outlook_client = _ensure_outlook_client()
        profile = await outlook_client.get_current_user_profile()
        return {
            "id": profile.get("id"),
            "display_name": profile.get("displayName"),
            "mail": profile.get("mail"),
            "user_principal_name": profile.get("userPrincipalName"),
            "mailbox": profile.get("mail") or profile.get("userPrincipalName"),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting Outlook profile: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/outlook/fetch-and-process")
async def fetch_and_process_outlook_emails(
    unread_only: bool = Query(True),
    limit: int = Query(10, ge=1, le=50),
    auto_reply: bool = Query(False),
    auto_mark_read: bool = Query(True),
    background_tasks: BackgroundTasks = None
):
    """
    Fetch emails from Outlook and process them through triage
    
    Args:
        unread_only: Only fetch unread emails
        limit: Maximum emails to process
        auto_reply: Automatically send replies for auto-response cases
        auto_mark_read: Mark processed emails as read
        background_tasks: For async operations
        
    Returns:
        Processing results for all emails
    """
    try:
        outlook_client = get_outlook_client()
        
        logger.info(f"Fetching and processing emails from Outlook...")
        
        # Fetch emails
        emails = await outlook_client.fetch_emails(
            unread_only=unread_only,
            limit=limit,
            folder="inbox"
        )
        
        if not emails:
            logger.info("No emails to process")
            return {
                "total_fetched": 0,
                "total_processed": 0,
                "results": []
            }
        
        # Process each email through triage
        results = []
        for email in emails:
            try:
                triage_result = triage_orchestrator.process_email(email)
                
                # Store result
                triage_results[triage_result.email_id] = triage_result.dict()
                
                # Save result to file
                results.append({
                    "email_id": triage_result.email_id,
                    "classification": triage_result.classification.value,
                    "action": triage_result.action.value,
                    "assigned_team": triage_result.assigned_team,
                    "requires_review": triage_result.requires_human_review
                })
                
                # Auto-reply if configured
                if auto_reply and triage_result.action.value == "Auto-Reply":
                    success = await outlook_client.send_reply(
                        email.email_id,
                        triage_result.suggested_response
                    )
                    if success:
                        logger.info(f"Auto-replied to {email.email_id}")
                
                # Mark as read if configured
                if auto_mark_read:
                    await outlook_client.mark_as_read(email.email_id)
                
                # Log to audit trail
                background_tasks.add_task(audit_log_result, triage_result)
                
            except Exception as e:
                logger.error(f"Error processing email {email.email_id}: {str(e)}")
                results.append({
                    "email_id": email.email_id,
                    "error": str(e)
                })
        
        logger.info(f"Processed {len(results)} emails from Outlook")
        
        return {
            "total_fetched": len(emails),
            "total_processed": len([r for r in results if "error" not in r]),
            "results": results
        }
        
    except Exception as e:
        logger.error(f"Error in fetch and process: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/outlook/polling/start")
async def start_polling(interval_minutes: int = Query(5, ge=1, le=60)):
    """
    Start automatic polling of Outlook inbox
    (Requires background task execution)
    
    Args:
        interval_minutes: Poll interval in minutes
        
    Returns:
        Polling configuration
    """
    logger.info(f"Starting Outlook polling every {interval_minutes} minutes")
    
    return {
        "status": "polling_started",
        "interval_minutes": interval_minutes,
        "message": "Polling will check for new emails every {} minutes".format(interval_minutes),
        "note": "Implement background task scheduler (Celery/APScheduler) for production"
    }





@router.post("/process-email", response_model=TriageResult)
async def process_email(email: RawEmail, background_tasks: BackgroundTasks):
    """
    Process a single email through the triage system
    
    Args:
        email: RawEmail object with email content
        background_tasks: For async audit logging
        
    Returns:
        Complete TriageResult
    """
    try:
        logger.info(f"Received email {email.email_id} for processing")
        
        # Process email
        result = triage_orchestrator.process_email(email)
        
        # Store result
        triage_results[result.email_id] = result.dict()
        
        # Log to audit trail (background)
        background_tasks.add_task(audit_log_result, result)
        
        logger.info(f"Successfully processed email {email.email_id}")
        return result
        
    except Exception as e:
        logger.error(f"Error processing email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Email processing failed: {str(e)}")


@router.post("/process-email-trace", response_model=dict)
async def process_email_trace(email: RawEmail, background_tasks: BackgroundTasks):
    """
    Process a single email and return detailed stage-wise trace for UI demos.

    Args:
        email: RawEmail object with email content
        background_tasks: For async audit logging

    Returns:
        Dict containing trace stages and final triage result
    """
    try:
        logger.info(f"Received email {email.email_id} for traced processing")

        trace_result = triage_orchestrator.process_email_with_trace(email)
        final_result = trace_result.get("result", {})

        if final_result.get("email_id"):
            triage_results[final_result["email_id"]] = final_result

        # Audit using the final model payload where possible
        try:
            if final_result:
                triage_model = TriageResult(**final_result)
                background_tasks.add_task(audit_log_result, triage_model)
        except Exception as audit_err:
            logger.warning(f"Trace audit model conversion failed: {str(audit_err)}")

        logger.info(f"Successfully traced email {email.email_id}")
        return trace_result

    except Exception as e:
        logger.error(f"Error processing traced email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Traced email processing failed: {str(e)}")


@router.get("/result/{email_id}", response_model=dict)
async def get_triage_result(email_id: str):
    """
    Retrieve a previously processed triage result
    
    Args:
        email_id: Email identifier
        
    Returns:
        TriageResult dict
    """
    if email_id not in triage_results:
        raise HTTPException(status_code=404, detail=f"Email {email_id} not found")
    
    return triage_results[email_id]


@router.post("/upload-compliance-document")
async def upload_compliance_document(
    file: UploadFile = File(...),
    doc_type: str = "SEBI_Guideline",
    version: str = "1.0"
):
    """
    Upload a compliance document for RAG
    
    Args:
        file: PDF or DOCX file
        doc_type: Type of document (SEBI_Guideline, AMFI_Regulation, Internal_SOP)
        version: Document version
        
    Returns:
        Success message with document ID
    """
    try:
        # Check file type
        file_extension = os.path.splitext(file.filename)[1].lower()
        
        if file_extension not in ['.pdf', '.docx', '.txt']:
            raise HTTPException(
                status_code=400,
                detail="Only PDF, DOCX, and TXT files are supported"
            )
        
        logger.info(f"Uploading compliance document: {file.filename}")
        
        # Read file content
        content = await file.read()
        
        # Extract text based on file type
        if file_extension == '.pdf':
            text = extract_text_from_pdf(content)
        elif file_extension == '.docx':
            text = extract_text_from_docx(content)
        else:  # .txt
            text = content.decode('utf-8', errors='ignore')
        
        # Generate document ID
        doc_id = str(uuid.uuid4())
        
        # Ingest into RAG
        compliance_rag.ingest_documents([{
            "id": doc_id,
            "content": text,
            "type": doc_type,
            "version": version
        }])
        
        logger.info(f"Ingested document {doc_id}: {file.filename}")
        
        return {
            "success": True,
            "doc_id": doc_id,
            "filename": file.filename,
            "doc_type": doc_type,
            "version": version,
            "text_length": len(text)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading document: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "vector_db": {
            "total_vectors": compliance_rag.vector_db.index.ntotal if compliance_rag.vector_db.index else 0,
            "documents": len(compliance_rag.vector_db.metadata)
        }
    }


@router.get("/stats")
async def get_stats():
    """Get system statistics"""
    return {
        "total_emails_processed": len(triage_results),
        "vector_db_size": compliance_rag.vector_db.index.ntotal if compliance_rag.vector_db.index else 0,
        "compliance_documents": len(compliance_rag.vector_db.metadata),
        "timestamp": datetime.utcnow().isoformat()
    }


@router.post("/demo/bootstrap")
async def bootstrap_demo_data():
    """
    Load sample compliance documents for demo environments.

    Returns:
        Summary of documents and vectors loaded
    """
    try:
        from tests.sample_data import get_compliance_documents

        docs = get_compliance_documents()
        compliance_rag.ingest_documents(docs)

        vector_count = compliance_rag.vector_db.index.ntotal if compliance_rag.vector_db.index else 0
        retrieval_mode = "vector+fallback" if vector_count > 0 else "fallback-only"

        return {
            "success": True,
            "message": "Demo compliance documents loaded",
            "documents_loaded": len(docs),
            "vector_count": vector_count,
            "retrieval_mode": retrieval_mode,
        }
    except Exception as e:
        logger.error(f"Failed to bootstrap demo data: {str(e)}")
        return {
            "success": False,
            "message": "Demo bootstrap encountered an issue; system can still run with available data.",
            "error": str(e),
            "documents_loaded": len(compliance_rag.raw_documents) if hasattr(compliance_rag, "raw_documents") else 0,
            "vector_count": compliance_rag.vector_db.index.ntotal if compliance_rag.vector_db.index else 0,
            "retrieval_mode": "fallback-only",
        }


@router.post("/batch-process")
async def batch_process_emails(emails: List[RawEmail], background_tasks: BackgroundTasks):
    """
    Process multiple emails in batch
    
    Args:
        emails: List of RawEmail objects
        background_tasks: For async processing
        
    Returns:
        List of TriageResults
    """
    try:
        logger.info(f"Processing batch of {len(emails)} emails")
        
        results = []
        for email in emails:
            result = triage_orchestrator.process_email(email)
            results.append(result)
            triage_results[result.email_id] = result.dict()
            background_tasks.add_task(audit_log_result, result)
        
        logger.info(f"Batch processing completed: {len(results)} emails")
        return results
        
    except Exception as e:
        logger.error(f"Batch processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Helper functions

def extract_text_from_pdf(pdf_bytes):
    """Extract text from PDF bytes"""
    try:
        from io import BytesIO
        pdf_reader = PyPDF2.PdfReader(BytesIO(pdf_bytes))
        text = ""
        for page_num in range(len(pdf_reader.pages)):
            page = pdf_reader.pages[page_num]
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        logger.error(f"Error extracting PDF: {str(e)}")
        raise


def extract_text_from_docx(docx_bytes):
    """Extract text from DOCX bytes"""
    try:
        from io import BytesIO
        doc = Document(BytesIO(docx_bytes))
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text
    except Exception as e:
        logger.error(f"Error extracting DOCX: {str(e)}")
        raise


def _build_body_preview(body_html: Optional[str], body_text: Optional[str], max_chars: int = 240) -> str:
    """Build a short plain-text preview for inbox display."""
    text = body_text or ""
    if not text and body_html:
        text = re.sub(r"<[^>]+>", " ", body_html)

    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= max_chars:
        return text

    return text[:max_chars].rstrip() + "..."


def audit_log_result(result: TriageResult):
    """
    Log triage result to audit trail
    
    In production, write to database or append-only log
    """
    try:
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "email_id": result.email_id,
            "classification": result.classification.value,
            "action": result.action.value,
            "assigned_team": result.assigned_team,
            "risk_level": result.risk_level,
            "requires_review": result.requires_human_review
        }
        
        logger.info(f"AUDIT: {audit_entry}")
        # In production: write to audit log database
        
    except Exception as e:
        logger.error(f"Audit logging failed: {str(e)}")
