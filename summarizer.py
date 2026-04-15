"""
summarizer.py - Use Claude Code CLI to analyze emails and generate a daily digest.
Integrates the memory system for personalized summaries.
"""

import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path


def _find_claude_cli() -> str:
    """
    Find the Claude CLI executable across common Windows, Linux, and macOS locations.
    """
    found = shutil.which('claude')
    if found:
        return found

    home = Path.home()
    candidates = [
        home / '.local' / 'bin' / 'claude',
        home / '.npm-global' / 'bin' / 'claude',
        home / 'bin' / 'claude',
        Path('/usr/local/bin/claude'),
        Path('/opt/homebrew/bin/claude'),
    ]

    if os.name == 'nt':
        candidates.extend([
            home / 'AppData' / 'Roaming' / 'npm' / 'claude.cmd',
            home / 'AppData' / 'Roaming' / 'npm' / 'claude',
            home / '.npm-global' / 'bin' / 'claude.cmd',
            Path('C:/Program Files/nodejs/claude.cmd'),
            home / 'AppData' / 'Roaming' / 'nvm' / 'current' / 'claude.cmd',
        ])

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    lookup_cmd = ['where', 'claude'] if os.name == 'nt' else ['which', 'claude']
    try:
        result = subprocess.run(
            lookup_cmd,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().splitlines()[0]
    except Exception:
        pass

    return 'claude'


def _build_claude_command(claude_path: str, max_turns: int) -> list[str]:
    """
    Build a subprocess command that works for both native executables and Windows .cmd shims.
    """
    path = Path(claude_path)
    if os.name == 'nt' and path.suffix.lower() in {'.cmd', '.bat'}:
        return ['cmd', '/c', claude_path, '-p', '--max-turns', str(max_turns)]
    return [claude_path, '-p', '--max-turns', str(max_turns)]


def build_prompt(emails_text: str, memory_context: str, today: str) -> str:
    """
    Build the prompt that will be sent to Claude Code CLI.
    Includes email content + memory context for personalization.
    """
    return f"""You are my personal email digest assistant. Today is {today}.

## Your Memory / What You Know About Me
{memory_context if memory_context else "No memory yet - this is the first run."}

## Task
Analyze the following emails and produce a structured daily digest in Chinese.

### Output Format (use this exact structure):

# 今日邮件摘要 - {today}

## 紧急 / 需要立即处理
(List items that need immediate attention, with deadlines if any)

## Deadlines
(List all deadlines found in emails, sorted by date, including course assignments, applications, payments, etc.)

## 待办事项
(Action items I need to take, be specific about what to do)

## 信息 / 公告
(News, announcements, FYI items that don't require action)

## 可忽略内容
(Newsletters, promotions, automated notifications that aren't important)

## 建议
(Any suggestions based on what you see - time management tips, conflicts, etc.)

### Rules:
1. Prioritize by urgency and importance
2. Always note which account/source the email came from (SJTU/UMich/Rice/Gmail/QQ)
3. Extract specific dates and deadlines
4. If you see patterns (e.g., same sender, recurring themes), mention them
5. Be concise but don't miss important details
6. Flag anything that looks like it has a deadline within 3 days as urgent

## Emails to Analyze:
{emails_text}
"""


def call_claude_cli(prompt: str, max_turns: int = 3) -> str:
    """
    Call Claude Code CLI with the given prompt.
    Uses a temp file as stdin so Unicode-heavy prompts stay stable across platforms.
    """
    claude_path = _find_claude_cli()
    print(f"[Info] Using Claude CLI at: {claude_path}")

    tmp_path = None
    try:
        tmp_fd, tmp_path = tempfile.mkstemp(suffix='.txt', prefix='claude_prompt_')
        with os.fdopen(tmp_fd, 'w', encoding='utf-8') as handle:
            handle.write(prompt)

        cmd = _build_claude_command(claude_path, max_turns)
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        env.setdefault('PYTHONUTF8', '1')

        with open(tmp_path, 'r', encoding='utf-8') as prompt_file:
            result = subprocess.run(
                cmd,
                stdin=prompt_file,
                capture_output=True,
                text=True,
                timeout=300,
                encoding='utf-8',
                errors='replace',
                env=env,
            )

        if result.returncode != 0:
            error_msg = result.stderr.strip() if result.stderr else "Unknown error"
            print(f"[Error] Claude CLI returned code {result.returncode}")
            if error_msg != "Unknown error":
                print(f"[Error] stderr: {error_msg[:500]}")
            if result.stdout and result.stdout.strip():
                print("[Info] Got output despite error code, using it")
                return result.stdout.strip()
            return f"Error calling Claude: {error_msg}"

        return result.stdout.strip()

    except FileNotFoundError:
        return "Error: Claude Code CLI not found. Make sure 'claude' is installed and in your PATH."
    except subprocess.TimeoutExpired:
        return "Error: Claude CLI timed out after 5 minutes."
    except Exception as exc:
        return f"Error calling Claude CLI: {exc}"
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def generate_digest(emails_text: str, memory_context: str) -> str:
    """
    Generate the email digest using Claude Code CLI.
    Returns the formatted digest string.
    """
    today = datetime.now().strftime('%Y-%m-%d (%A)')
    prompt = build_prompt(emails_text, memory_context, today)

    print("[...] Calling Claude Code CLI for analysis...")
    digest = call_claude_cli(prompt)
    print("[OK] Digest generated successfully")

    return digest


def generate_memory_update_prompt(digest: str, current_memory: str) -> str:
    """
    Build a prompt asking Claude to update the memory file
    based on what it learned from today's digest.
    """
    return f"""Based on the email digest I just processed, I need to update my memory file
about this user. The memory file helps me provide better, more personalized summaries over time.

## Current Memory:
{current_memory if current_memory else "(empty - first run)"}

## Today's Digest:
{digest}

## Task:
Update the memory file. Output ONLY the updated memory content (no extra commentary).
The memory should include:

1. **User Profile**: Schools, programs, roles (inferred from emails)
2. **Key Contacts**: Important senders the user frequently gets emails from
3. **Recurring Patterns**: Regular newsletters, class schedules, recurring meetings
4. **Preferences**: What topics seem important vs ignorable to the user
5. **Active Projects/Courses**: Current courses, research projects, applications
6. **Known Deadlines**: Upcoming deadlines still relevant
7. **Communication Style**: Language preferences, time zones

Keep it concise (under 2000 words). Merge new info with existing memory.
Remove outdated info. Use bullet points for clarity.
Format as Markdown.
"""
