"""
memory.py - Persistent memory system that helps Claude learn about you over time.

The memory is stored as a Markdown file that gets updated after each run.
It accumulates knowledge about your habits, contacts, courses, and preferences.
"""

import os
from datetime import datetime
from pathlib import Path
from summarizer import call_claude_cli, generate_memory_update_prompt


# Default location for the memory file
DEFAULT_MEMORY_DIR = Path(__file__).parent / "data"
DEFAULT_MEMORY_FILE = DEFAULT_MEMORY_DIR / "memory.md"
DEFAULT_HISTORY_DIR = DEFAULT_MEMORY_DIR / "history"


def ensure_dirs():
    """Create data directories if they don't exist."""
    DEFAULT_MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    DEFAULT_HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def load_memory(memory_path: str = None) -> str:
    """Load the current memory context from file."""
    path = Path(memory_path) if memory_path else DEFAULT_MEMORY_FILE

    if path.exists():
        return path.read_text(encoding='utf-8')
    return ""


def save_memory(content: str, memory_path: str = None):
    """Save updated memory to file."""
    ensure_dirs()
    path = Path(memory_path) if memory_path else DEFAULT_MEMORY_FILE
    path.write_text(content, encoding='utf-8')


def update_memory(digest: str, memory_path: str = None):
    """
    Use Claude to analyze the digest and update the memory file.
    This is what makes the bot "learn" about you over time.
    """
    current_memory = load_memory(memory_path)
    prompt = generate_memory_update_prompt(digest, current_memory)

    print("[...] Updating memory based on today's digest...")
    updated_memory = call_claude_cli(prompt)

    # Check if we got a real error (from our own code) vs Claude output that happens
    # to contain "Error" somewhere. Our errors start with "Error: " or "Error calling"
    is_real_error = (
        not updated_memory
        or updated_memory.startswith("Error: Claude Code CLI not found")
        or updated_memory.startswith("Error: Claude CLI timed out")
        or updated_memory.startswith("Error calling Claude")
    )

    if not is_real_error:
        # Strip any "Error: Reached max turns" line that Claude CLI may append
        clean = "\n".join(
            line for line in updated_memory.split("\n")
            if "Reached max turns" not in line
        ).strip()
        if clean:
            save_memory(clean, memory_path)
            print("[OK] Memory updated successfully")
            return

    print(f"[Warning] Memory update failed: {updated_memory[:200] if updated_memory else 'empty'}")


def save_digest_to_history(digest: str, date_str: str = None):
    """Save today's digest to history for future reference."""
    ensure_dirs()

    if not date_str:
        date_str = datetime.now().strftime('%Y-%m-%d')

    history_file = DEFAULT_HISTORY_DIR / f"digest_{date_str}.md"
    history_file.write_text(digest, encoding='utf-8')
    print(f"[OK] Digest saved to history: {history_file.name}")


def get_recent_history(days: int = 3) -> str:
    """Load recent digest history for context."""
    ensure_dirs()

    history_files = sorted(DEFAULT_HISTORY_DIR.glob("digest_*.md"), reverse=True)
    recent = history_files[:days]

    if not recent:
        return ""

    parts = ["## Recent Digest History (for context):"]
    for f in recent:
        date = f.stem.replace("digest_", "")
        content = f.read_text(encoding='utf-8')
        # Only include a brief summary, not the full digest
        lines = content.split('\n')
        # Take first ~20 lines as summary
        summary = '\n'.join(lines[:20])
        parts.append(f"\n### {date}:\n{summary}\n...")

    return '\n'.join(parts)
