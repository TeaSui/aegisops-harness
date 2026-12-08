#!/usr/bin/env python3
"""PreToolUse hook (Edit|Write|MultiEdit): spec.md and plan.md are not edited in place once approved.

`spec.md` is editable while the spec is `proposed`; `plan.md` while it is `proposed` or `accepted`. Later, a change goes
through the gate: `aidlc advance <spec> proposed|accepted --back --reason "..."`, edit, approve again (rules/
spec-integrity.md). A guard rail for the default path: it reads the README the session can also write, and it does not
see a shell redirect. Off with AEGISOPS_HARNESS_SPEC_GUARD=off. Fails open on anything it cannot read.
"""
import json
import os
import pathlib
import re
import sys

TARGET = re.compile(r'(?:^|/)docs/specs/([^/]+)/(spec|plan)\.md$')
EDITABLE = {'spec': ('proposed',), 'plan': ('proposed', 'accepted')}
BACK = {'spec': 'proposed', 'plan': 'accepted'}


def status(readme):
    try:
        text = readme.read_text(encoding='utf-8')
    except OSError:
        return None
    block = re.match(r'\A---\n(.*?)\n---', text, re.S)
    found = re.search(r'(?m)^status:\s*(\S+)', block.group(1)) if block else None
    return found.group(1).strip('\'"').lower() if found else 'proposed'


def main():
    if os.environ.get('AEGISOPS_HARNESS_SPEC_GUARD', '').lower() == 'off':
        return 0
    payload = json.load(sys.stdin)
    if payload.get('tool_name') not in ('Edit', 'Write', 'MultiEdit'):
        return 0
    path = str((payload.get('tool_input') or {}).get('file_path', '')).replace('\\', '/')
    match = TARGET.search(path)
    if not match:
        return 0
    slug, kind = match.groups()
    current = status(pathlib.Path(path).parent / 'README.md')
    if current is None or current in EDITABLE[kind]:
        return 0
    sys.stderr.write(
        f'spec-guard: {kind}.md of {slug} is approved ({current}); an approval covers the text it approved. To change it: '
        f'python3 "${{CLAUDE_PLUGIN_ROOT}}/scripts/aidlc.py" advance {slug} {BACK[kind]} --back --reason "<why>", edit, '
        f'approve again (rules/spec-integrity.md). Off with AEGISOPS_HARNESS_SPEC_GUARD=off.\n')
    return 2


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:  # a guard rail must never block on its own failure
        sys.exit(0)
