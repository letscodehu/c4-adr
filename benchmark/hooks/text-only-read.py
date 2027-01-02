#!/usr/bin/env python3
"""Claude Code PreToolUse hook for a model without image input.

Claude Code sends an image the agent opens to the model. A server that takes no images
answers with an error, and that ends the session. This hook refuses the read with a
message instead, so the agent goes on. See README.md, "Another model in Claude Code".
"""
import json
import sys

path = str(json.load(sys.stdin).get("tool_input", {}).get("file_path", "")).lower()
if path.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".pdf")):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "Cannot read this file: this model does not support image input.",
    }}))
