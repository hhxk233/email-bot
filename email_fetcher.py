"""
email_fetcher.py - Fetch emails from Gmail (OAuth2) and QQ Mail (IMAP)

Gmail receives forwarded emails from all school accounts (sjtu, umich, rice),
so we only need to connect to Gmail + QQ Mail.
"""

import os
import json
import imaplib
import email
from email.header import decode_header
from datetime import datetime, timedelta
from pathlib import Path

# ============================================================
# Gmail API (OAuth2) - handles 2FA gracefully
# ============================================================

def get_gmail_service(credentials_path: str, token_path: str):
    """
    Authenticate with Gmail API using OAuth2.
    First run will open a browser for authorization.
    Subsequent runs use the saved token.
    """
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    SCOPES = [
        'https://www.googleapis.com/auth/gmail.readonly',
        'https://www.googleapis.com/auth/gmail.send',
    ]

    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, 'w') as token_file:
            token_file.write(creds.to_json())

    return build('gmail', 'v1', credentials=creds)


def fetch_gmail_emails(credentials_path: str, token_path: str,
                       hours_back: int = 24, max_results: int = 50) -> list[dict]:
    """
    Fetch recent emails from Gmail using the API.
    Returns a list of dicts with: subject, from, date, body_snippet, labels, body_text
    """
    import base64

    service = get_gmail_service(credentials_path, token_path)

    # Calculate the date query
    after_date = (datetime.now() - timedelta(hours=hours_back)).strftime('%Y/%m/%d')
    query = f'after:{after_date}'

    results = service.users().messages().list(
        userId='me', q=query, maxResults=max_results
    ).execute()

    messages = results.get('messages', [])
    emails = []

    for msg_info in messages:
        msg = service.users().messages().get(
            userId='me', id=msg_info['id'], format='full'
        ).execute()

        headers = {h['name'].lower(): h['value'] for h in msg['payload']['headers']}

        # Extract body text
        body_text = _extract_gmail_body(msg['payload'])

        # Truncate very long emails
        if len(body_text) > 3000:
            body_text = body_text[:3000] + "\n... [truncated]"

        emails.append({
            'source': 'Gmail',
            'subject': headers.get('subject', '(no subject)'),
            'from': headers.get('from', 'unknown'),
            'date': headers.get('date', ''),
            'snippet': msg.get('snippet', ''),
            'body': body_text,
            'labels': msg.get('labelIds', []),
            'original_to': headers.get('to', ''),
            'forwarded_from': _detect_forward_source(headers, body_text),
        })

    return emails


def _extract_gmail_body(payload) -> str:
    """Recursively extract text body from Gmail message payload."""
    import base64

    body_text = ""

    if payload.get('body', {}).get('data'):
        body_text = base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8', errors='replace')

    if payload.get('parts'):
        for part in payload['parts']:
            mime_type = part.get('mimeType', '')
            if mime_type == 'text/plain' and part.get('body', {}).get('data'):
                decoded = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8', errors='replace')
                body_text += decoded
            elif mime_type.startswith('multipart/'):
                body_text += _extract_gmail_body(part)

    return body_text


def _detect_forward_source(headers: dict, body: str) -> str:
    """Try to detect which school account originally received the email."""
    domains = {
        'sjtu.edu.cn': 'SJTU',
        'umich.edu': 'UMich',
        'rice.edu': 'Rice',
        'gmail.com': 'Gmail (direct)',
    }

    # Check X-Forwarded-To or similar headers
    for header_key in ['x-forwarded-to', 'x-original-to', 'delivered-to']:
        val = headers.get(header_key, '')
        for domain, label in domains.items():
            if domain in val:
                return label

    # Check body for forwarding clues
    for domain, label in domains.items():
        if f'@{domain}' in body[:500]:
            return label

    return 'Unknown'


# ============================================================
# QQ Mail (IMAP) - uses app-specific password
# ============================================================

def fetch_qq_emails(qq_email: str, qq_auth_code: str,
                    hours_back: int = 24, max_results: int = 30) -> list[dict]:
    """
    Fetch recent emails from QQ Mail via IMAP.
    qq_auth_code: the authorization code from QQ Mail settings (not your QQ password)
    """
    emails = []

    try:
        # Connect to QQ Mail IMAP
        imap = imaplib.IMAP4_SSL('imap.qq.com', 993)
        imap.login(qq_email, qq_auth_code)
        imap.select('INBOX')

        # Search for recent emails
        since_date = (datetime.now() - timedelta(hours=hours_back)).strftime('%d-%b-%Y')
        _, message_ids = imap.search(None, f'(SINCE "{since_date}")')

        ids = message_ids[0].split()
        # Get the most recent ones
        ids = ids[-max_results:] if len(ids) > max_results else ids

        for msg_id in ids:
            _, msg_data = imap.fetch(msg_id, '(RFC822)')
            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)

            subject = _decode_mime_header(msg['Subject'] or '(no subject)')
            sender = _decode_mime_header(msg['From'] or 'unknown')
            date_str = msg['Date'] or ''

            body_text = _extract_imap_body(msg)
            if len(body_text) > 3000:
                body_text = body_text[:3000] + "\n... [truncated]"

            emails.append({
                'source': 'QQ Mail',
                'subject': subject,
                'from': sender,
                'date': date_str,
                'snippet': body_text[:200],
                'body': body_text,
                'labels': [],
                'original_to': qq_email,
                'forwarded_from': 'QQ Mail',
            })

        imap.logout()

    except Exception as e:
        print(f"[Warning] Failed to fetch QQ Mail: {e}")

    return emails


def _decode_mime_header(header_str: str) -> str:
    """Decode MIME encoded email headers (handles Chinese etc.)."""
    if not header_str:
        return ''
    decoded_parts = decode_header(header_str)
    result = []
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            result.append(part.decode(charset or 'utf-8', errors='replace'))
        else:
            result.append(part)
    return ' '.join(result)


def _extract_imap_body(msg) -> str:
    """Extract text body from an email.message.Message object."""
    body_text = ""

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if content_type == 'text/plain':
                charset = part.get_content_charset() or 'utf-8'
                payload = part.get_payload(decode=True)
                if payload:
                    body_text += payload.decode(charset, errors='replace')
    else:
        content_type = msg.get_content_type()
        if content_type == 'text/plain':
            charset = msg.get_content_charset() or 'utf-8'
            payload = msg.get_payload(decode=True)
            if payload:
                body_text = payload.decode(charset, errors='replace')

    return body_text


# ============================================================
# Unified fetcher
# ============================================================

def fetch_all_emails(config: dict, hours_back: int = 24) -> list[dict]:
    """
    Fetch emails from all configured sources.
    config should contain gmail and optionally qq settings.
    """
    all_emails = []

    # Fetch Gmail (includes forwarded school emails)
    if config.get('gmail'):
        gmail_cfg = config['gmail']
        try:
            gmail_emails = fetch_gmail_emails(
                credentials_path=gmail_cfg['credentials_path'],
                token_path=gmail_cfg['token_path'],
                hours_back=hours_back,
                max_results=gmail_cfg.get('max_results', 50),
            )
            all_emails.extend(gmail_emails)
            print(f"[OK] Fetched {len(gmail_emails)} emails from Gmail")
        except Exception as e:
            print(f"[Error] Gmail fetch failed: {e}")

    # Fetch QQ Mail (supports single dict or list of dicts)
    if config.get('qq'):
        qq_list = config['qq']
        # Support both old format (single dict) and new format (list of dicts)
        if isinstance(qq_list, dict):
            qq_list = [qq_list]

        for qq_cfg in qq_list:
            qq_emails = fetch_qq_emails(
                qq_email=qq_cfg['email'],
                qq_auth_code=qq_cfg['auth_code'],
                hours_back=hours_back,
                max_results=qq_cfg.get('max_results', 30),
            )
            all_emails.extend(qq_emails)
            print(f"[OK] Fetched {len(qq_emails)} emails from QQ Mail ({qq_cfg['email']})")

    # Sort by date (newest first)
    all_emails.sort(key=lambda e: e.get('date', ''), reverse=True)

    return all_emails


def emails_to_text(emails: list[dict]) -> str:
    """Convert email list to a formatted text block for Claude to analyze."""
    if not emails:
        return "No new emails found in the specified time period."

    lines = [f"=== Email Digest: {len(emails)} emails ===\n"]

    for i, em in enumerate(emails, 1):
        lines.append(f"--- Email #{i} ---")
        lines.append(f"Source: {em['source']} (originally to: {em.get('forwarded_from', 'N/A')})")
        lines.append(f"From: {em['from']}")
        lines.append(f"Subject: {em['subject']}")
        lines.append(f"Date: {em['date']}")
        lines.append(f"Body:\n{em['body']}")
        lines.append("")

    return "\n".join(lines)
