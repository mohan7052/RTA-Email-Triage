"""
FastAPI endpoints for Email Triage System
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, UploadFile, File, Query
from typing import List, Optional
import uuid
from datetime import datetime
import os
import PyPDF2
from docx import Document

from src.models import (
    RawEmail, TriageResult, ComplianceDocument
)
from src.modules.orchestrator import triage_orchestrator
from src.modules.rag import compliance_rag
from src.modules.outlook_client import get_outlook_client, initialize_outlook_client
from src.logger import get_logger

logger = get_logger("api")

router = APIRouter(prefix="/api/triage", tags=["Triage"])

# Storage for results (in production, use persistent database)
triage_results = {}


@router.post("/auth/outlook/login")
async def outlook_login(
    redirect_uri: Optional[str] = Query("http://localhost:8000/auth/outlook/callback"),
    client_id: Optional[str] = Query(None),
    client_secret: Optional[str] = Query(None)
):
    """
    Initiate Outlook OAuth login
    
    Returns:
        Authorization URL for user to visit
    """
    try:
        if not client_id or not client_secret:
            from src.config import settings
            env_file_path = ".env"
            env_vars = {}
            if os.path.exists(env_file_path):
                with open(env_file_path) as f:
                    for line in f:
                        if '=' in line and not line.startswith('#'):
                            k, v = line.strip().split('=', 1)
                            env_vars[k] = v
            
            client_id = client_id or env_vars.get("AZURE_CLIENT_ID")
            client_secret = client_secret or env_vars.get("AZURE_CLIENT_SECRET")
            tenant_id = env_vars.get("AZURE_TENANT_ID", "common")
        else:
            tenant_id = "common"
        
        if not client_id or not client_secret:
            raise HTTPException(
                status_code=400,
                detail="Azure AD credentials not provided. Set AZURE_CLIENT_ID and AZURE_CLIENT_SECRET in .env"
            )
        
        # Initialize client
        outlook_client = initialize_outlook_client(client_id, client_secret, tenant_id)
        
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


@router.post("/auth/outlook/callback")
async def outlook_callback(code: str = Query(...)):
    """
    Handle Outlook OAuth callback
    
    Args:
        code: Authorization code from OAuth flow
        
    Returns:
        Token information and confirmation
    """
    try:
        outlook_client = get_outlook_client()
        redirect_uri = "http://localhost:8000/auth/outlook/callback"
        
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
        outlook_client = get_outlook_client()
        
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
                    "received": email.received_date.isoformat()
                }
                for email in emails
            ]
        }
        
    except Exception as e:
        logger.error(f"Error fetching Outlook emails: {str(e)}")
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
