#!/usr/bin/env python3
"""Generate HOW-IT-WORKS.md, the one-page human map of the plugin, from the plugin's own sources.

  python3 scripts/map.py           write HOW-IT-WORKS.md
  python3 scripts/map.py --check   exit 1 when HOW-IT-WORKS.md is stale (scripts/check-setup.py runs this)

Sources: skills/*/SKILL.md, agents/*.md and commands/*.md frontmatter. COMMANDS and SUPPORT below are the only
hand-kept grouping; check-setup fails when a skill is in neither.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent if (ROOT.parent.parent / '.claude-plugin' / 'marketplace.json').is_file() else ROOT
OUT = REPO / 'HOW-IT-WORKS.md'  # the repository's page, not part of what ships

# Situation → command → what it loads. The only hand-kept part; check-setup fails when a skill is in no row.
COMMANDS = (
    ('New backend feature or behaviour change (a request or a pasted spec)', 'aidlc',
     ('spec', 'plan', 'build', 'verify', 'review', 'ship')),
    ('Stage 1: spec.md, security, the spec approval', 'spec', ()),
    ('Approve a spec, or with --plan its plan (your words, not the model\'s)', 'approve', ()),
    ('Stage 2: plan.md, tasks.md, the plan approval', 'plan', ()),
    ('Stage 3: build the tasks test-first', 'build', ('test-driven-development', 'systematic-debugging')),
    ('Stage 4: the pinned suite and the revert check → verified', 'verify', ()),
    ('Stage 5: one reviewer with a checklist → reviewed', 'review', ()),
    ('Stage 6: PR, CI, ship.md with Learn → shipped (merge on request)', 'ship', ()),
    ('Bug fix or small change with no new decision', 'fix',
     ('systematic-debugging', 'test-driven-development', 'verify', 'review', 'ship')),
)
# Commands in commands/ with the situation they serve (their own descriptions follow in the map).
COMMAND_FILES = {
    'upgrade-service-docs': 'After the merge: promote the spec into the living docs, write its traceability',
    'generate-service-docs': 'A service has no living docs yet',
}
# Support skills: never invoked by name; a stage Reads them when the change calls for them.
SUPPORT = (
    ('test-driven-development', 'build, fix: before any production code'),
    ('systematic-debugging', 'fix; build when a test fails for an unexplained reason or a fix fails twice'),
    ('session-bootstrap', 'injected at every session start by hooks/session-start'),
)

# Hook script → what it does to the session (one line each; the script's docstring has the detail).
GATES = (
    ('session-start', 'SessionStart', 'injects ten rules and the stage + next command of every open spec'),
    ('tdd-gate.py', 'Edit / Write', 'first production edit needs a failing test run first (asks once)'),
    ('contract-gate.py', 'Edit / Write / Bash', 'external API contract must pass check-contract.py (advisory)'),
    ('security-gate.py', 'git commit / push (any spelling)', 'blocked while gitleaks finds a secret'),
    ('ship-gate.py', 'merging a PR (gh, API call or GitHub MCP)', 'blocked until the branch\'s spec passes the '
     '`shipped` gate'),
    ('ship-gate.py', 'aidlc approve', 'the model cannot record a person\'s approval: it needs the user\'s own '
     '/aegisops-harness:approve (or a request that delegated the decisions)'),
)

GLOSSARY = (
    ('Command', 'the only way AegisOps-Harness starts: `/aegisops-harness:<name>`. Every skill has `disable-model-invocation: true`.'),
    ('AIDLC', 'proposed → accepted → planned → building → verified → reviewed → shipped; '
              '`scripts/aidlc.py advance` moves a stage only when its gate passes.'),
    ('Two approvals', '`approved_by` (the spec) and `plan_approved_by` (the plan), each recorded by `aidlc approve`; '
                      'merge and deploy need the user\'s words.'),
    ('Trust boundary', 'PII or money, auth/session/permissions, a new public endpoint, a new vendor, secrets or '
                       'security config. Unsure counts as yes.'),
    ('Path gate', 'migrations, auth, payments, infra, CI files and destructive SQL: a human reads the diff first.'),
    ('spec.md', 'Goal, Context, Constraints (incl. Security), Contracts, Acceptance Criteria (testable), Non-Goals.'),
    ('Criterion ID', 'acceptance criterion n of a spec with `key: RFD` is `RFD-n`; a test carries it in its name, and the pinned '
                 'run must show that test passing.'),
    ('Pinned command', 'the full-suite command in `.aidlc.json`, read from the default branch: the session that is '
                       'verified does not choose what verifies it.'),
    ('Revert check', 'the suite run with this branch\'s production source put back to its base version; it must fail, '
                     'or no test depends on the change.'),
    ('Stateless proof', 'nothing is stored about a past run; `advance verified` and `aidlc ci` run the suite now.'),
    ('Task', 'one agent session in tasks.md, with Blocked by, Covers and done checks; plan.md holds approach and trade-offs.'),
    ('Learn', 'five questions answered in ship.md; an escaped defect becomes a regression test.'),
    ('PROGRESS.md', 'decided / done / next: where a fresh session resumes.'),
)


def frontmatter(path):
    text = path.read_text(errors='replace')
    match = re.match(r'---\s*\n(.*?)\n---', text, re.S)
    fields, current = {}, None
    for line in (match.group(1).splitlines() if match else []):
        if line.startswith((' ', '\t')):
            if current:  # continuation of a YAML block scalar (| or >)
                fields[current] = (fields[current] + ' ' + line.strip()).strip()
            continue
        key, sep, value = line.partition(':')
        if sep:
            value = value.strip().strip('"')
            current = key.strip() if value in ('|', '>', '|-', '>-', '') else None
            fields[key.strip()] = '' if current else value
    return fields


def gist(description, limit=120):
    """The trigger part of a description: up to the first ' — ' or sentence end, cut at a word."""
    text = re.sub(r'\s*\(AegisOps-Harness[^)]*\)\s*$', '', description)
    text = re.split(r' — |(?<=[a-z)])\. ', text, maxsplit=1)[0].rstrip('.')
    text = re.sub(r'^Use (when|in|before|after|first|once)\b', lambda m: m.group(0)[4:].capitalize(), text)
    text = text.replace('|', '\\|').replace('<', '&lt;')
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0] + ' …'


def unphased():
    listed = {name for _, cmd, loads in COMMANDS for name in (cmd, *loads)} | {name for name, _ in SUPPORT}
    present = {p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md')}
    return sorted(present - listed), sorted(listed - present)


def render():
    skills = {p.parent.name: frontmatter(p) for p in sorted((ROOT / 'skills').glob('*/SKILL.md'))}
    agents = {p.stem: frontmatter(p) for p in sorted((ROOT / 'agents').glob('*.md'))}
    commands = {p.stem: frontmatter(p) for p in sorted((ROOT / 'commands').glob('*.md'))}
    out = ['# How AegisOps-Harness works', '',
           '<!-- Generated by scripts/map.py from the plugin sources. Do not edit; run `python3 scripts/map.py`. -->',
           '', 'AegisOps-Harness starts only from a slash command. No prompt keyword starts anything, and the model cannot load '
           'an AegisOps-Harness skill on its own. Inside a command, each stage is a fixed file and support skills are chosen from '
           'the repository\'s files.', '',
           '## The lifecycle', '', '```text',
           '/aegisops-harness:aidlc <request or pasted spec>     (or each stage on its own)',
           '  spec     spec.md: goal, criteria, constraints, Security     gate: your approval (/aegisops-harness:approve)',
           '  plan     plan.md (trade-offs) + tasks.md                    gate: your approval of the plan (approve --plan)',
           '  build    TDD task by task, one agent                        reminder: failing test before code',
           '  verify   the pinned suite, run now                          gate: red without the change, green with it,',
           '                                                                    a passing test per criterion (JUnit)',
           '  review   one reviewer, a checklist, at most two rounds      gate: no open blocker, Verdict: APPROVE',
           '  ship     PR, CI green, ship.md with Learn                   gate: a result from CI; then the merge',
           'stop and ask: 3 failed attempts · data deletion or migration · code contradicting the spec · the path gate',
           '```', '',
           '## What enforces what', '',
           '| Layer | What it is | Stops |', '|---|---|---|',
           '| Prompts | skills, agents | nothing: they advise |',
           '| Hooks and local gates | `hooks/`, `aidlc check` | the default path: a session that forgets or takes the short '
           'way. They read files the session can write, so they are a guard rail, not a control |',
           '| CI on a protected branch | `aidlc ci` as a required status check, plus a required review by a person | a '
           'session that writes its own evidence: it cannot write CI\'s result or the base branch\'s config |', '',
           'Setup for the last row, once per repository: `aidlc config init` (pins the verify command in `.aidlc.json`), '
           'the `aidlc-gate` action in CI, branch protection that requires it (README, Enforce it in CI).',
           '',
           '## Situation → command → what it loads', '',
           '| Situation | Command | Loads, in order |', '|---|---|---|']
    for situation, cmd, loads in COMMANDS:
        out.append(f'| {situation} | `/aegisops-harness:{cmd}` | {" → ".join(f"`{x}`" for x in loads) or "—"} |')
    out += [f'| {COMMAND_FILES.get(name) or gist(meta.get("description", ""), 90)} | `/aegisops-harness:{name}` | — |'
            for name, meta in commands.items()]
    out += ['', '## Support skills (never invoked by name)', '', '| Skill | Read when |', '|---|---|']
    out += [f'| `{name}` | {when} |' for name, when in SUPPORT if name in skills]
    out += ['', '## Agents', '', '| Agent | Job |', '|---|---|']
    out += [f'| `aegisops-harness:{name}` ({meta.get("model", "inherit")}) | {gist(meta.get("description", ""), 110)} |'
            for name, meta in agents.items()]
    out += ['', '## Gates (on in every session)', '', '| Hook | Fires on | Effect |', '|---|---|---|']
    out += [f'| `hooks/{script}` | {event} | {effect} |' for script, event, effect in GATES]
    out += ['', '## Files one feature leaves behind', '', '| File | Read it? | What |', '|---|---|---|',
            '| `docs/specs/<feature>/spec.md` | yes | what and why: goal, constraints, security, criteria, contracts |',
            '| `docs/specs/<feature>/plan.md`, `tasks.md` | when planning | approach, trade-offs; the tasks and their order |',
            '| the pull request | yes | the change, the threats checked, the review |',
            '| `README.md`, `review.md`, `ship.md` in the spec folder | no | state and what the gates check |',
            '| `docs/specs/<feature>/PROGRESS.md` | when resuming | decided / done / next |',
            '| `.aidlc.json` at the repository root | once, by a person | the verify command every gate trusts; read from '
            'the default branch |',
            '', '## Words', '', '| Term | Meaning |', '|---|---|']
    out += [f'| {term} | {meaning} |' for term, meaning in GLOSSARY]
    out += ['', 'Exact rules: each stage skill carries its own format; `aidlc check <spec>` names what a gate lacks; `skills/session-bootstrap/SKILL.md`.', '']
    return '\n'.join(out)


def main(argv):
    missing, unknown = unphased()
    if missing or unknown:
        print(f'map.py: skills in no phase: {missing}; rows naming missing skills: {unknown}', file=sys.stderr)
        return 1
    text = render()
    if '--check' in argv:
        current = OUT.read_text() if OUT.exists() else ''
        if current != text:
            print('HOW-IT-WORKS.md is stale: run python3 scripts/map.py', file=sys.stderr)
            return 1
        return 0
    OUT.write_text(text)
    print(f'wrote {OUT.relative_to(REPO)} ({len(text.splitlines())} lines)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
