"""
Microsoft Outlook/Graph API Integration
Fetches emails directly from Outlook inbox
"""

import aiohttp
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import json
from urllib.parse import urlencode
from src.config import settings
from src.models import RawEmail
from src.logger import get_logger

logger = get_logger("outlook_client")


class OutlookGraphClient:
    """
    Microsoft Graph API client for Outlook integration
    Fetches emails from user's inbox
    """
    
    # Microsoft Graph API endpoints
    GRAPH_API_BASE = "https://graph.microsoft.com/v1.0"
    
    # Required scopes for this app's current capabilities:
    # - read mailbox
    # - mark mail as read / modify messages
    # - send replies when auto_reply is enabled
    # - obtain refresh tokens for long-running sessions
    SCOPES = ["Mail.Read", "Mail.ReadWrite", "Mail.Send", "offline_access"]
    
    def __init__(self, 
                 client_id: Optional[str] = None,
                 client_secret: Optional[str] = None,
                 tenant_id: str = "common",
                 access_token: Optional[str] = None):
        """
        Initialize Outlook Graph client
        
        Args:
            client_id: Azure AD application ID
            client_secret: Azure AD application secret
            tenant_id: Azure tenant ID (default: common)
            access_token: Pre-existing access token (optional)
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.tenant_id = tenant_id
        self.access_token = access_token
        self.refresh_token = None
        self.token_expires_at = None
        self.last_redirect_uri = None
        self.device_code_payload: Optional[Dict[str, Any]] = None
        
        logger.info("Outlook Graph Client initialized")
    
    def get_auth_url(self, redirect_uri: str, state: str = "random_state") -> str:
        """
        Generate OAuth authorization URL for user login
        
        Args:
            redirect_uri: Where to redirect after login (e.g., http://localhost:8000/auth/callback)
            state: State parameter for security
            
        Returns:
            Authorization URL
        """
        params = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(self.SCOPES),
            "state": state,
            "prompt": "select_account"
        }

        self.last_redirect_uri = redirect_uri
        
        authorize_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/authorize"
        url = f"{authorize_url}?{urlencode(params)}"
        logger.info("Generated auth URL for user login")
        return url
    
    async def get_access_token(self, auth_code: str, redirect_uri: Optional[str] = None) -> Dict[str, Any]:
        """
        Exchange authorization code for access token
        
        Args:
            auth_code: Authorization code from OAuth flow
            redirect_uri: Same redirect URI used in auth request
            
        Returns:
            Token response with access_token, refresh_token, expires_in
        """
        try:
            effective_redirect_uri = redirect_uri or self.last_redirect_uri
            if not effective_redirect_uri:
                raise ValueError("No redirect_uri provided and no previous redirect URI stored")

            async with aiohttp.ClientSession() as session:
                data = {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "code": auth_code,
                    "redirect_uri": effective_redirect_uri,
                    "grant_type": "authorization_code",
                    "scope": " ".join(self.SCOPES)
                }
                
                token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
                async with session.post(token_url, data=data) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"Token exchange failed: {error_text}")
                        raise Exception(f"Token exchange failed: {error_text}")
                    
                    result = await response.json()
                    
                    # Store tokens
                    self.access_token = result.get("access_token")
                    self.refresh_token = result.get("refresh_token")
                    expires_in = result.get("expires_in", 3600)
                    self.token_expires_at = datetime.now() + timedelta(seconds=expires_in)
                    
                    logger.info("Successfully obtained access token")
                    return result
                    
        except Exception as e:
            logger.error(f"Error getting access token: {str(e)}")
            raise

    async def start_device_code_flow(self) -> Dict[str, Any]:
        """
        Start device-code login flow (robust fallback when redirect URI setup is difficult).
        """
        if not self.client_id:
            raise ValueError("Client ID is required for device code flow")

        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/devicecode"
        data = {
            "client_id": self.client_id,
            "scope": " ".join(self.SCOPES),
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(token_url, data=data) as response:
                payload = await response.json()
                if response.status != 200:
                    raise Exception(payload.get("error_description") or str(payload))

                self.device_code_payload = payload
                logger.info("Device code flow started")
                return payload

    async def complete_device_code_flow(
        self,
        timeout_seconds: int = 180,
        client_secret_override: Optional[str] = None,
        client_id_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Poll token endpoint until device-code login completes or times out.
        """
        if not self.device_code_payload:
            raise ValueError("Device code flow not started")

        device_code = self.device_code_payload.get("device_code")
        interval = int(self.device_code_payload.get("interval", 5))
        deadline = datetime.now().timestamp() + timeout_seconds
        token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"

        client_id_to_use = client_id_override or self.client_id
        client_secret_to_use = client_secret_override if client_secret_override is not None else self.client_secret

        if not client_id_to_use:
            raise ValueError("Client ID is required for device code completion")

        while datetime.now().timestamp() < deadline:
            post_data = {
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": client_id_to_use,
                "device_code": device_code,
            }

            # For confidential clients, include secret if available.
            if client_secret_to_use:
                post_data["client_secret"] = client_secret_to_use

            logger.info("Device token poll request prepared (has_client_secret=%s)", bool(client_secret_to_use))

            async with aiohttp.ClientSession() as session:
                async with session.post(token_url, data=post_data) as response:
                    payload = await response.json()

            if "access_token" in payload:
                self.access_token = payload.get("access_token")
                self.refresh_token = payload.get("refresh_token")
                expires_in = payload.get("expires_in", 3600)
                self.token_expires_at = datetime.now() + timedelta(seconds=expires_in)
                logger.info("Device code login completed")
                return payload

            err = payload.get("error")
            if err in ["authorization_pending", "slow_down"]:
                await asyncio.sleep(interval + (2 if err == "slow_down" else 0))
                continue

            raise Exception(payload.get("error_description") or str(payload))

        raise TimeoutError("Timed out waiting for device code authentication")
    
    async def refresh_access_token(self) -> Dict[str, Any]:
        """
        Refresh access token using refresh token
        
        Returns:
            New token response
        """
        if not self.refresh_token:
            raise ValueError("No refresh token available")
        
        try:
            async with aiohttp.ClientSession() as session:
                data = {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token",
                    "scope": " ".join(self.SCOPES)
                }
                
                token_url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
                async with session.post(token_url, data=data) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"Token refresh failed: {error_text}")
                        raise Exception(f"Token refresh failed: {error_text}")
                    
                    result = await response.json()
                    
                    self.access_token = result.get("access_token")
                    expires_in = result.get("expires_in", 3600)
                    self.token_expires_at = datetime.now() + timedelta(seconds=expires_in)
                    
                    logger.info("Successfully refreshed access token")
                    return result
                    
        except Exception as e:
            logger.error(f"Error refreshing token: {str(e)}")
            raise
    
    async def _ensure_token_valid(self):
        """Ensure access token is valid, refresh if needed"""
        if not self.access_token:
            raise ValueError("No access token set")
        
        if self.token_expires_at and datetime.now() > self.token_expires_at:
            logger.info("Token expired, refreshing...")
            await self.refresh_access_token()
    
    async def fetch_emails(self,
                          unread_only: bool = True,
                          limit: int = 20,
                          folder: str = "inbox") -> List[RawEmail]:
        """
        Fetch emails from Outlook inbox
        
        Args:
            unread_only: Only fetch unread emails
            limit: Maximum number of emails to fetch
            folder: Email folder (inbox, drafts, etc.)
            
        Returns:
            List of RawEmail objects
        """
        try:
            await self._ensure_token_valid()
            
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            # Build Graph query params safely
            query_params = {
                "$top": limit,
                "$orderby": "receivedDateTime desc"
            }
            if unread_only:
                query_params["$filter"] = "isRead eq false"

            url = f"{self.GRAPH_API_BASE}/me/mailFolders/{folder}/messages?{urlencode(query_params)}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"Failed to fetch emails: {error_text}")
                        raise Exception(f"Failed to fetch emails: {error_text}")
                    
                    data = await response.json()
                    
            # Convert to RawEmail objects
            emails = []
            for msg in data.get("value", []):
                try:
                    email = self._parse_outlook_message(msg)
                    emails.append(email)
                except Exception as e:
                    logger.warning(f"Failed to parse message {msg.get('id')}: {str(e)}")
                    continue
            
            logger.info(f"Fetched {len(emails)} emails from Outlook")
            return emails
            
        except Exception as e:
            logger.error(f"Error fetching emails: {str(e)}")
            raise

    async def get_current_user_profile(self) -> Dict[str, Any]:
        """Return the signed-in Microsoft profile tied to current access token."""
        await self._ensure_token_valid()

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
        url = f"{self.GRAPH_API_BASE}/me?$select=id,displayName,mail,userPrincipalName"

        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Failed to get current user profile: {error_text}")
                    raise Exception(f"Failed to get current user profile: {error_text}")
                return await response.json()
    
    async def fetch_emails_paginated(self,
                                    unread_only: bool = True,
                                    limit_per_batch: int = 20,
                                    folder: str = "inbox"):
        """
        Fetch emails with pagination support
        
        Yields:
            Lists of RawEmail objects
        """
        try:
            await self._ensure_token_valid()
            
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            query_params = {
                "$top": limit_per_batch,
                "$orderby": "receivedDateTime desc"
            }
            if unread_only:
                query_params["$filter"] = "isRead eq false"

            url = f"{self.GRAPH_API_BASE}/me/mailFolders/{folder}/messages?{urlencode(query_params)}"
            
            async with aiohttp.ClientSession() as session:
                while url:
                    async with session.get(url, headers=headers) as response:
                        if response.status != 200:
                            error_text = await response.text()
                            logger.error(f"Failed to fetch emails: {error_text}")
                            raise Exception(f"Failed to fetch emails: {error_text}")
                        
                        data = await response.json()
                    
                    # Convert to RawEmail objects
                    emails = []
                    for msg in data.get("value", []):
                        try:
                            email = self._parse_outlook_message(msg)
                            emails.append(email)
                        except Exception as e:
                            logger.warning(f"Failed to parse message {msg.get('id')}: {str(e)}")
                            continue
                    
                    yield emails
                    
                    # Check for next page
                    url = data.get("@odata.nextLink")
                    if not url:
                        break
                    
                    logger.debug(f"Fetching next page: {len(emails)} emails")
            
            logger.info("Completed paginated email fetch")
            
        except Exception as e:
            logger.error(f"Error in paginated fetch: {str(e)}")
            raise
    
    def _parse_outlook_message(self, msg: Dict[str, Any]) -> RawEmail:
        """
        Parse Outlook message JSON to RawEmail object
        
        Args:
            msg: Message object from Graph API
            
        Returns:
            RawEmail object
        """
        # Parse email addresses
        sender_email = msg.get("from", {}).get("emailAddress", {}).get("address", "unknown@example.com")
        sender_name = msg.get("from", {}).get("emailAddress", {}).get("name", "Unknown")
        
        # Parse body
        body_html = None
        body_text = None
        
        body_obj = msg.get("body", {})
        body_type = body_obj.get("contentType", "html")
        body_content = body_obj.get("content", "")
        
        if body_type == "html":
            body_html = body_content
        else:
            body_text = body_content
        
        # Parse attachments
        has_attachments = msg.get("hasAttachments", False)
        attachment_names = []
        if has_attachments and "attachments" in msg:
            attachment_names = [att.get("name", "attachment") for att in msg.get("attachments", [])]
        
        # Create RawEmail
        email = RawEmail(
            email_id=msg.get("id", "unknown"),
            subject=msg.get("subject", "(No Subject)"),
            body_html=body_html,
            body_text=body_text,
            sender_email=sender_email,
            sender_name=sender_name,
            received_date=self._parse_datetime(msg.get("receivedDateTime")),
            is_unread=msg.get("isRead", False) is False,  # Graph API returns True for read
            has_attachments=has_attachments,
            attachment_names=attachment_names
        )
        
        return email
    
    @staticmethod
    def _parse_datetime(dt_string: str) -> datetime:
        """Parse ISO datetime string from Graph API"""
        if not dt_string:
            return datetime.now()
        try:
            # Graph API returns: "2024-04-14T10:30:00.0000000"
            return datetime.fromisoformat(dt_string.replace('Z', '+00:00').split('.')[0])
        except Exception as e:
            logger.warning(f"Failed to parse datetime {dt_string}: {str(e)}")
            return datetime.now()
    
    async def mark_as_read(self, message_id: str) -> bool:
        """
        Mark email as read
        
        Args:
            message_id: Outlook message ID
            
        Returns:
            True if successful
        """
        try:
            await self._ensure_token_valid()
            
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            url = f"{self.GRAPH_API_BASE}/me/messages/{message_id}"
            
            data = {"isRead": True}
            
            async with aiohttp.ClientSession() as session:
                async with session.patch(url, headers=headers, json=data) as response:
                    if response.status not in [200, 204]:
                        error_text = await response.text()
                        logger.error(f"Failed to mark as read: {error_text}")
                        return False
                    
                    logger.debug(f"Marked {message_id} as read")
                    return True
                    
        except Exception as e:
            logger.error(f"Error marking as read: {str(e)}")
            return False
    
    async def send_reply(self, message_id: str, reply_text: str) -> bool:
        """
        Send reply to email
        
        Args:
            message_id: Original message ID
            reply_text: Reply body text
            
        Returns:
            True if successful
        """
        try:
            await self._ensure_token_valid()
            
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            url = f"{self.GRAPH_API_BASE}/me/messages/{message_id}/reply"
            
            body = {
                "comment": reply_text
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=body) as response:
                    if response.status not in [200, 202]:
                        error_text = await response.text()
                        logger.error(f"Failed to send reply: {error_text}")
                        return False
                    
                    logger.info(f"Sent reply to {message_id}")
                    return True
                    
        except Exception as e:
            logger.error(f"Error sending reply: {str(e)}")
            return False


# Global Outlook client instance
outlook_client: Optional[OutlookGraphClient] = None


def initialize_outlook_client(client_id: str, client_secret: Optional[str] = None, tenant_id: str = "common") -> OutlookGraphClient:
    """Initialize global Outlook client"""
    global outlook_client
    outlook_client = OutlookGraphClient(
        client_id=client_id,
        client_secret=client_secret,
        tenant_id=tenant_id
    )
    return outlook_client


def get_outlook_client() -> OutlookGraphClient:
    """Get global Outlook client instance"""
    if outlook_client is None:
        raise ValueError("Outlook client not initialized. Call initialize_outlook_client first.")
    return outlook_client


def get_outlook_status() -> Dict[str, Any]:
    """Get current Outlook auth/client status for UI diagnostics."""
    if outlook_client is None:
        return {
            "initialized": False,
            "authenticated": False,
            "token_expires_at": None,
            "tenant_id": None,
        }

    return {
        "initialized": True,
        "authenticated": bool(outlook_client.access_token),
        "token_expires_at": outlook_client.token_expires_at.isoformat() if outlook_client.token_expires_at else None,
        "tenant_id": outlook_client.tenant_id,
    }
