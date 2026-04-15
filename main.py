"""
main.py - Email Digest Bot orchestrator.

Usage:
    python main.py               # Run with default settings (last 24 hours)
    python main.py --hours 48    # Look back 48 hours
    python main.py --no-memory   # Skip memory update
    python main.py --no-notify   # Skip email notification (terminal only)
    python main.py --interactive # Force interactive feedback mode
    python main.py --auto        # Force non-interactive (for scheduled tasks)
"""

import argparse
import io
import json
import sys
from datetime import datetime
from pathlib import Path

# Force UTF-8 output to avoid console encoding issues
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Ensure the script directory is in the Python path
SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))

from email_fetcher import emails_to_text, fetch_all_emails
from filters import DEFAULT_FILTERS, apply_filters
from memory import get_recent_history, load_memory, save_digest_to_history, update_memory
from notifier import _extract_urgent_summary, notify_all, print_to_terminal, send_desktop_notification
from summarizer import generate_digest


def load_config(config_path: str = None) -> dict:
    """Load configuration from JSON file."""
    config_file = Path(config_path) if config_path else SCRIPT_DIR / "config.json"

    if not config_file.exists():
        print(f"[Error] Config file not found: {config_file}")
        print("[Info] Copy config_example.json to config.json and fill in your credentials.")
        sys.exit(1)

    with config_file.open('r', encoding='utf-8') as handle:
        return json.load(handle)


def main():
    parser = argparse.ArgumentParser(
        description='Email Digest Bot - Daily email summary powered by Claude'
    )
    parser.add_argument(
        '--hours',
        type=int,
        default=None,
        help='How many hours back to look (default: from config or 24)',
    )
    parser.add_argument(
        '--config',
        type=str,
        default=None,
        help='Path to config.json',
    )
    parser.add_argument(
        '--no-memory',
        action='store_true',
        help='Skip memory update after digest',
    )
    parser.add_argument(
        '--no-notify',
        action='store_true',
        help='Skip email notification (terminal output only)',
    )
    parser.add_argument(
        '--no-desktop',
        action='store_true',
        help='Skip desktop notifications on the current platform',
    )
    parser.add_argument(
        '--interactive',
        action='store_true',
        help='Force interactive feedback mode after digest',
    )
    parser.add_argument(
        '--auto',
        action='store_true',
        help='Force non-interactive mode (for scheduled tasks)',
    )
    args = parser.parse_args()

    print("=" * 56)
    print(" Email Digest Bot")
    print("=" * 56)
    print(f" Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    config = load_config(args.config)
    hours_back = args.hours or config.get('hours_back', 24)

    print(f"[Step 1/4] Fetching emails from the last {hours_back} hours...")
    emails = fetch_all_emails(config, hours_back=hours_back)

    if not emails:
        print("[Info] No new emails found. Nothing to summarize.")
        return

    print(f"[Info] Found {len(emails)} emails total")

    filter_rules = config.get('filters', DEFAULT_FILTERS)
    emails, filtered_out = apply_filters(emails, filter_rules)
    if filtered_out:
        print(f"[Filter] Skipped {len(filtered_out)} email(s) before AI:")
        by_rule = {}
        for email_item in filtered_out:
            by_rule.setdefault(email_item.get('_filtered_by', 'unnamed'), []).append(email_item)
        for rule_name, items in by_rule.items():
            print(f"  - {rule_name}: {len(items)}")
            for email_item in items[:3]:
                print(f"      * {email_item.get('from', '?')[:60]} | {email_item.get('subject', '?')[:60]}")
            if len(items) > 3:
                print(f"      ... and {len(items) - 3} more")
        print(f"[Info] {len(emails)} emails remain for Claude")

    if not emails:
        print("[Info] All emails were filtered out. Nothing to summarize.")
        return

    emails_text = emails_to_text(emails)

    print("[Step 2/4] Loading memory and context...")
    memory_context = load_memory()
    recent_history = get_recent_history(days=3)
    full_context = memory_context
    if recent_history:
        full_context += "\n\n" + recent_history

    print("[Step 3/4] Generating digest with Claude...")
    digest = generate_digest(emails_text, full_context)

    is_fatal = (
        digest.startswith("Error: Claude Code CLI not found")
        or digest.startswith("Error: Claude CLI timed out")
        or digest.startswith("Error calling Claude")
    )
    if is_fatal:
        print(f"\n[Error] Failed to generate digest: {digest}")
        print("[Fallback] Showing raw email list instead:\n")
        print(emails_text[:2000])
        return

    print("[Step 4/4] Sending notifications...")

    if args.no_notify and args.no_desktop:
        print_to_terminal(digest)
    elif args.no_notify:
        print_to_terminal(digest)
        send_desktop_notification("邮件摘要提醒", _extract_urgent_summary(digest))
    else:
        notify_all(digest, config)

    if config.get('save_history', True):
        save_digest_to_history(digest)

    if not args.no_memory and config.get('update_memory', True):
        update_memory(digest)

    is_interactive = args.interactive or (not args.auto and sys.stdin and sys.stdin.isatty())
    if is_interactive:
        interactive_feedback_loop()

    print("\n[Done] Email digest complete! Have a great day!")


def interactive_feedback_loop():
    """
    After showing the digest, let the user type updates about
    what they've completed or want to remember. Each input is
    sent to Claude to update the memory file.
    """
    from memory import load_memory, save_memory
    from summarizer import call_claude_cli

    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BOLD = '\033[1m'
    RESET = '\033[0m'

    print(f"\n{CYAN}{'=' * 60}{RESET}")
    print(f"{BOLD}{GREEN}  Interactive Mode{RESET}")
    print("  Type what you've done or want to update, e.g.:")
    print(f"  - {YELLOW}Clips4Sale refund resolved{RESET}")
    print(f"  - {YELLOW}ENGR03J report submitted{RESET}")
    print(f"  - {YELLOW}Ignore all ZIPAIR emails from now on{RESET}")
    print(f"  Type {BOLD}q{RESET} or {BOLD}quit{RESET} or press Enter on empty line to exit.")
    print(f"{CYAN}{'=' * 60}{RESET}\n")

    updates = []

    while True:
        try:
            user_input = input(f"{GREEN}> {RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input or user_input.lower() in ('q', 'quit', 'exit'):
            break

        updates.append(user_input)
        print(f"  {YELLOW}[noted]{RESET} {user_input}")

    if not updates:
        print("\n[Info] No updates. Skipping memory update.")
        return

    current_memory = load_memory()
    updates_text = "\n".join(f"- {item}" for item in updates)

    prompt = f"""I need to update my memory file based on user feedback.
The user has told me the following updates:

{updates_text}

## Current Memory:
{current_memory}

## Rules:
1. If the user says something is "done", "completed", "resolved", "submitted", etc.,
   move it from "Pending Action Items" to "Resolved Items (IGNORE in future digests)".
2. If the user says to "ignore" something, add it to "Resolved Items" with a note.
3. If the user provides new info about themselves, update "User Profile" or the relevant section.
4. Keep ALL existing memory that is still relevant.
5. Output ONLY the updated memory file content (no commentary).
6. Format as Markdown.
"""

    print("\n[...] Updating memory with your feedback...")
    updated_memory = call_claude_cli(prompt)

    is_fatal = (
        not updated_memory
        or updated_memory.startswith("Error: Claude Code CLI not found")
        or updated_memory.startswith("Error: Claude CLI timed out")
        or updated_memory.startswith("Error calling Claude")
    )

    if not is_fatal:
        clean = "\n".join(
            line for line in updated_memory.split("\n")
            if "Reached max turns" not in line
        ).strip()
        if clean:
            save_memory(clean)
            print(f"[OK] Memory updated with {len(updates)} item(s)")
            return

    print("[Warning] Claude update failed, appending manually...")
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
    manual_update = current_memory.rstrip()
    manual_update += f"\n\n## User Updates ({timestamp})\n"
    for item in updates:
        manual_update += f"- {item}\n"
    save_memory(manual_update)
    print(f"[OK] Manually appended {len(updates)} item(s) to memory")
if __name__ == '__main__':
    main()
