# context-notifier

A [Claude Code](https://code.claude.com/docs) hook that shows a Windows notification when a session's context passes a limit (60% by default). It also tells Claude, so it can suggest compacting or moving to a new session before auto-compact kicks in.

You get one notification per session. It re-arms if usage drops back below the limit, for example after a compaction.

## Requirements

- Windows 10 or 11
- Python 3.8+ (no packages to install)

## Install

1. Clone or download this repo.
2. Add the hook to your global Claude Code settings, `C:/Users/<you>/.claude/settings.json`. If you already have a `hooks` section, merge these entries into it.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "C:/path/to/python.exe",
            "args": ["C:/path/to/context-notifier/context_notifier.py"],
            "async": true
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "C:/path/to/python.exe",
            "args": ["C:/path/to/context-notifier/context_notifier.py"],
            "async": true
          }
        ]
      }
    ]
  }
}
```

Replace both paths with your own. To find your Python path, run `python -c "import sys; print(sys.executable)"`.

The hook checks usage after each tool call and at the end of each turn. `async` keeps it from slowing Claude down.

## Settings

Edit these at the top of `context_notifier.py`:

- `THRESHOLD`: the percentage that triggers the notification. Set it to `1` to test your install, because a new session already uses more than that.
- `AUTO_COMPACT_WINDOW`: the token count the percentage is based on, 400,000 by default. Models with a smaller context window use their own size if Claude Code sends it to the hook.
