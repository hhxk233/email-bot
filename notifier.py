"""
notifier.py - Send digest results via multiple channels:
  1. Terminal output (colored)
  2. Desktop notification (Windows/macOS/Linux)
  3. Email to self via Gmail API
"""

import os
import shutil
import subprocess
import sys
from datetime import datetime

# Force UTF-8 output
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass


# ============================================================
# Terminal Output (with colors)
# ============================================================

def print_to_terminal(digest: str):
    """Print the digest to terminal with nice formatting."""
    if sys.platform == 'win32':
        os.system('')

    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    RESET = '\033[0m'

    separator = f"{CYAN}{'=' * 60}{RESET}"

    print(f"\n{separator}")
    print(f"{BOLD}{GREEN}  Email Digest - {datetime.now().strftime('%Y-%m-%d %H:%M')}{RESET}")
    print(f"{separator}\n")

    for line in digest.split('\n'):
        if line.startswith('## 紧急'):
            print(f"{RED}{BOLD}{line}{RESET}")
        elif line.startswith('## Deadlines'):
            print(f"{YELLOW}{BOLD}{line}{RESET}")
        elif line.startswith('## ') or line.startswith('# '):
            print(f"{GREEN}{BOLD}{line}{RESET}")
        else:
            print(line)

    print(f"\n{separator}\n")


# ============================================================
# Desktop Notifications
# ============================================================

def send_desktop_notification(title: str, message: str):
    """Send a desktop notification on the current platform."""
    if sys.platform == 'win32':
        _send_windows_notification(title, message)
        return

    if sys.platform == 'darwin':
        _send_macos_notification(title, message)
        return

    _send_linux_notification(title, message)


def _send_windows_notification(title: str, message: str):
    """
    Send a Windows 10/11 toast notification.
    Uses PowerShell's BurntToast module if available,
    falls back to a basic balloon notification.
    """
    short_msg = message[:300] + "..." if len(message) > 300 else message
    short_msg = short_msg.replace('"', '`"').replace('\n', ' | ')
    title = title.replace('"', '`"')

    burnttoast_script = f'''
    try {{
        Import-Module BurntToast -ErrorAction Stop
        New-BurntToastNotification -Text "{title}", "{short_msg}" -AppLogo None
    }} catch {{
        Add-Type -AssemblyName System.Windows.Forms
        $notify = New-Object System.Windows.Forms.NotifyIcon
        $notify.Icon = [System.Drawing.SystemIcons]::Information
        $notify.Visible = $true
        $notify.BalloonTipTitle = "{title}"
        $notify.BalloonTipText = "{short_msg}"
        $notify.ShowBalloonTip(10000)
        Start-Sleep -Seconds 12
        $notify.Dispose()
    }}
    '''

    try:
        subprocess.run(
            ['powershell', '-NoProfile', '-Command', burnttoast_script],
            capture_output=True,
            timeout=30,
        )
        print("[OK] Windows notification sent")
    except FileNotFoundError:
        print("[Skip] PowerShell not available for notifications")
    except subprocess.TimeoutExpired:
        print("[Warning] Notification timed out")
    except Exception as exc:
        print(f"[Warning] Notification failed: {exc}")


def _send_macos_notification(title: str, message: str):
    """Send a notification via AppleScript."""
    if not shutil.which('osascript'):
        print("[Skip] osascript not available for macOS notifications")
        return

    short_msg = message[:300] + "..." if len(message) > 300 else message
    safe_title = title.replace('\\', '\\\\').replace('"', '\\"')
    safe_msg = short_msg.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')

    try:
        subprocess.run(
            [
                'osascript',
                '-e',
                f'display notification "{safe_msg}" with title "{safe_title}"'
            ],
            capture_output=True,
            timeout=15,
            check=False,
        )
        print("[OK] macOS notification sent")
    except Exception as exc:
        print(f"[Warning] Notification failed: {exc}")


def _send_linux_notification(title: str, message: str):
    """Send a notification via notify-send when available."""
    notify_send = shutil.which('notify-send')
    if not notify_send:
        print("[Skip] notify-send not available for Linux notifications")
        return

    short_msg = message[:300] + "..." if len(message) > 300 else message
    try:
        subprocess.run(
            [notify_send, title, short_msg],
            capture_output=True,
            timeout=15,
            check=False,
        )
        print("[OK] Linux notification sent")
    except Exception as exc:
        print(f"[Warning] Notification failed: {exc}")


# ============================================================
# Email Notification (send digest to self via Gmail)
# ============================================================

def send_email_notification(digest: str, config: dict):
    """
    Send the digest to yourself via Gmail API.
    Reuses the OAuth2 credentials from email_fetcher.
    """
    if not config.get('gmail') or not config.get('notification_email'):
        print("[Skip] Email notification not configured")
        return

    try:
        import base64
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        from email_fetcher import get_gmail_service

        gmail_cfg = config['gmail']
        service = get_gmail_service(
            gmail_cfg['credentials_path'],
            gmail_cfg['token_path'],
        )

        today = datetime.now().strftime('%Y-%m-%d')
        to_email = config['notification_email']

        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'今日邮件摘要 - {today}'
        msg['From'] = 'me'
        msg['To'] = to_email

        text_part = MIMEText(digest, 'plain', 'utf-8')
        msg.attach(text_part)

        html_body = _markdown_to_simple_html(digest)
        html_part = MIMEText(html_body, 'html', 'utf-8')
        msg.attach(html_part)

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        service.users().messages().send(
            userId='me',
            body={'raw': raw},
        ).execute()

        print(f"[OK] Digest emailed to {to_email}")

    except Exception as exc:
        print(f"[Error] Failed to send email notification: {exc}")


def _markdown_to_simple_html(md_text: str) -> str:
    """Convert basic markdown to HTML for email rendering."""
    import re

    html = md_text
    html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    html = re.sub(r'^- (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)
    html = html.replace('\n', '<br>\n')

    return f"""
    <html>
    <body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                 max-width: 700px; margin: 0 auto; padding: 20px;
                 color: #333; line-height: 1.6;">
    {html}
    <hr style="margin-top: 30px; border: none; border-top: 1px solid #ddd;">
    <p style="color: #999; font-size: 12px;">
        Generated by Email Digest Bot at {datetime.now().strftime('%Y-%m-%d %H:%M')}
    </p>
    </body>
    </html>
    """


# ============================================================
# Unified notification
# ============================================================

def notify_all(digest: str, config: dict):
    """Send digest through all configured notification channels."""
    print_to_terminal(digest)

    urgent_summary = _extract_urgent_summary(digest)
    send_desktop_notification(
        title="邮件摘要提醒",
        message=urgent_summary,
    )

    send_email_notification(digest, config)


def _extract_urgent_summary(digest: str) -> str:
    """Extract just the urgent/deadline sections for a short notification."""
    lines = digest.split('\n')
    summary_lines = []
    capturing = False

    for line in lines:
        if line.startswith('## 紧急') or line.startswith('## Deadlines'):
            capturing = True
            summary_lines.append(line)
        elif capturing and line.startswith('## '):
            capturing = False
        elif capturing and line.strip():
            summary_lines.append(line)

    if summary_lines:
        return '\n'.join(summary_lines[:10])
    return "今天没有明显紧急事项，稍后查看完整摘要。"
