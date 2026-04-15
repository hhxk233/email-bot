# Email Digest Bot

An email digest bot that pulls recent emails, filters noise, asks Claude Code CLI to summarize them in Chinese, and keeps a lightweight memory file so later digests become more personalized.

## What it does

1. Fetches email from Gmail via OAuth2 and optionally QQ Mail via IMAP.
2. Applies a pre-AI filter layer to remove obvious noise before spending tokens.
3. Sends the cleaned email bundle to Claude Code CLI for a structured digest.
4. Saves digest history and updates a Markdown memory file for future runs.
5. Delivers the result through terminal output, desktop notifications, and optionally an email to yourself.

## Project structure

- `main.py`: orchestration, CLI flags, digest flow, and interactive feedback mode
- `email_fetcher.py`: Gmail API + QQ IMAP fetchers
- `filters.py`: pre-AI filtering rules
- `summarizer.py`: Claude CLI discovery and prompt execution
- `memory.py`: persistent memory and digest history
- `notifier.py`: terminal, desktop, and email notifications
- `config_example.json`: safe config template for new users

## Supported platforms

- Windows
- Linux
- macOS

Desktop notifications are platform-aware:

- Windows: PowerShell / BurntToast fallback
- Linux: `notify-send` if available
- macOS: `osascript`

## Quick start

### Windows

```powershell
install.bat
run.bat
```

### Linux / macOS

```bash
chmod +x install.sh run.sh run_scheduled.sh
./install.sh
./run.sh
```

## Configuration

1. Copy `config_example.json` to `config.json`.
2. Put your Gmail OAuth desktop credentials in `credentials.json`.
3. Fill in your own email addresses, QQ auth codes, and notification email.
4. Make sure `claude` is installed and available in your `PATH`.

## Scheduling

- Windows: use `setup_task_scheduler.bat`
- Linux: point cron to `run_scheduled.sh`
- macOS: point LaunchAgent or `launchd` to `run_scheduled.sh`

## What should stay out of git

These are intentionally ignored and should remain local:

- `config.json`
- `credentials.json`
- `data/`
- `venv/`
- `__pycache__/`

## Notes

- The bot currently assumes Gmail + QQ as the configured sources.
- The repo contains setup helpers, but the actual secrets and runtime data stay local.
- If you only want terminal output, run with `--no-notify --no-desktop`.
