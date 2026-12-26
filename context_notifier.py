"""Claude Code hook: notify the user and tell Claude when a session's context passes THRESHOLD."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

THRESHOLD = 60  # percent
# Claude Code compacts 1M-window models near 400K by default, so a percentage of
# the full window might never be reached. Change this if you change /autocompact.
AUTO_COMPACT_WINDOW = 400_000

# Text goes in through env vars so folder names never need PowerShell escaping.
TOAST = r"""
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent('ToastText02')
$text = $xml.GetElementsByTagName('text')
$null = $text.Item(0).AppendChild($xml.CreateTextNode($env:TOAST_TITLE))
$null = $text.Item(1).AppendChild($xml.CreateTextNode($env:TOAST_BODY))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($toast)
"""


def context_tokens(transcript):
    """Input tokens of the latest main-conversation response, or 0 if there is none."""
    for line in reversed(Path(transcript).read_text(encoding="utf-8").splitlines()):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue  # last line may still be being written
        if entry.get("type") != "assistant" or entry.get("isSidechain"):
            continue
        usage = entry["message"].get("usage") or {}
        tokens = sum(
            usage.get(key) or 0
            for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        )
        if tokens:  # locally generated error messages report 0
            return tokens
    return 0


def main():
    hook = json.load(sys.stdin)
    if hook.get("agent_id"):  # subagents have their own context
        return

    size = hook.get("context_window", {}).get("context_window_size", AUTO_COMPACT_WINDOW)
    window = min(size, AUTO_COMPACT_WINDOW)
    tokens = context_tokens(hook["transcript_path"])
    percent = tokens * 100 / window

    marker = Path(tempfile.gettempdir()) / f"claude-context-{hook['session_id']}"
    if percent < THRESHOLD:
        marker.unlink(missing_ok=True)  # re-arm after a compaction
        return
    try:
        marker.touch(exist_ok=False)  # atomic, so parallel hooks notify only once
    except FileExistsError:
        return

    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", TOAST],
        env={
            **os.environ,
            "TOAST_TITLE": f"Claude Code context at {percent:.0f}%",
            "TOAST_BODY": f"{Path(hook['cwd']).name}: {tokens:,} of {window:,} tokens",
        },
        check=True,
    )
    # The hook is async, so Claude sees this on its next request, not immediately.
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": hook["hook_event_name"],
        "additionalContext": (
            f"This session's context is at {percent:.0f}% of the auto-compact window. "
            "At the next natural stopping point, briefly suggest that the user run /compact, "
            "or hand off to a new session (with a handoff skill if one is available). "
            "Do not do either unless they ask."
        ),
    }}))


if __name__ == "__main__":
    main()
