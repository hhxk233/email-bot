# Setup Guide

This guide walks through the first-time setup for `email-digest-bot`.

## 1. Install Python dependencies

### Windows

```powershell
install.bat
```

### Linux / macOS

```bash
chmod +x install.sh run.sh run_scheduled.sh
./install.sh
```

## 2. Prepare Gmail OAuth

The bot reads Gmail through the Gmail API and can also send the digest back to you through the same account.

### Create the Google Cloud project

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project, for example `Email Digest Bot`.
3. Inside that project, enable `Gmail API`.

### Create OAuth credentials

1. Open `APIs & Services -> OAuth consent screen`.
2. Set up an external app.
3. Add these scopes:
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.send`
4. Add your own Gmail account as a test user if needed.
5. Open `APIs & Services -> Credentials`.
6. Create an `OAuth client ID`.
7. Choose `Desktop app`.
8. Download the JSON file and place it in the project root as `credentials.json`.

## 3. Prepare QQ Mail (optional)

If you want QQ Mail support:

1. Enable IMAP in QQ Mail settings.
2. Generate the QQ app authorization code.
3. Put the QQ address and auth code into `config.json`.

## 4. Fill in config.json

Copy `config_example.json` to `config.json` and edit it with your own values.

Example:

```json
{
  "gmail": {
    "credentials_path": "credentials.json",
    "token_path": "data/gmail_token.json",
    "max_results": 50
  },
  "qq": [
    {
      "email": "first_qq@qq.com",
      "auth_code": "your_qq_auth_code",
      "max_results": 30
    }
  ],
  "notification_email": "you@example.com",
  "hours_back": 24,
  "update_memory": true,
  "save_history": true
}
```

## 5. Make sure Claude CLI is installed

The digest generation step depends on Claude Code CLI.

```powershell
claude --version
```

or on Linux/macOS:

```bash
claude --version
```

## 6. Run the bot

### Interactive run

Windows:

```powershell
run.bat
```

Linux / macOS:

```bash
./run.sh
```

### Direct CLI usage

```bash
python main.py
python main.py --hours 48
python main.py --no-memory
python main.py --no-notify --no-desktop
python main.py --auto
```

## 7. Scheduling

### Windows Task Scheduler

Use:

```powershell
setup_task_scheduler.bat
```

### Linux cron

Example twice per day:

```cron
0 9,21 * * * cd /path/to/email-digest-bot && /bin/bash ./run_scheduled.sh
```

### macOS launchd

Use `run_scheduled.sh` as the script target in your LaunchAgent plist.

## Local-only files

These should stay private and are intentionally ignored by git:

- `config.json`
- `credentials.json`
- `data/`
- `venv/`
- `__pycache__/`
