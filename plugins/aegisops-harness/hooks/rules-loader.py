#!/usr/bin/env python3
"""SessionStart hook: puts rules/*.md into the session as context.

Claude Code loads no `rules/` folder from a plugin (only a project's own `.claude/rules/`), and an unloaded file is dead
weight (6.x shipped nine; 8.0.0 removed them). This hook is the loader: it runs at startup, resume, clear and compact,
so the rules survive a compaction. The rules are short on purpose (tests/test_rules_loader.py holds a 4 KB budget):
every session pays for them. Off with AEGISOPS_HARNESS_RULES=off. Fails open: a broken file never blocks a session.
"""
import json
import os
import pathlib
import re
import sys

RULES = pathlib.Path(__file__).resolve().parent.parent / 'rules'


def body(text):
    """The rule without its optional frontmatter."""
    return re.sub(r'\A---\n.*?\n---\n', '', text, flags=re.S).strip()


def main():
    if os.environ.get('AEGISOPS_HARNESS_RULES', '').lower() == 'off':
        return 0
    parts = []
    for path in sorted(RULES.glob('*.md')):
        try:
            parts.append(body(path.read_text(encoding='utf-8')))
        except OSError:
            continue
    if not parts:
        return 0
    context = ('AegisOps-Harness rules, for work under this plugin (`aidlc`, `docs/specs/`, its stages); ignore them elsewhere:\n\n'
               + '\n\n'.join(parts))
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': context}}))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:  # a context helper must never break a session
        sys.exit(0)
