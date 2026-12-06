"""Parsers for spec.md, plan.md, tasks.md, review.md, ship.md, .aidlc.json."""
import os
import shlex
import urllib.parse
from aidlc_lib.core import *  # noqa: F401,F403


def _set_verify(req, value, where):
    match = VERIFY.match(value)
    if not match:
        return [fail(f'{where}: {req["id"]} Verify: {value!r} is not test, check — <command>, manual — <reason> '
                     'or none — <reason>')]
    req['verify'], req['verify_detail'] = match.group(1).lower(), match.group(2).strip()
    if req['verify'] != 'test' and not req['verify_detail']:
        return [fail(f'{where}: {req["id"]} Verify: {req["verify"]} needs "— <command, procedure or reason>"')]
    return []


def parse_spec(text, label, key):
    """(criteria, findings) for spec.md. Each top-level item under ## Acceptance Criteria (`- [ ] KEY-n: …` or a
    numbered list, item n is KEY-n) is requirement <key>-<n>. An item may end with `(Verify: check — <command>)`,
    `(Verify: manual — <reason>)` or `(Verify: none — <reason>)` (not delivered here)."""
    lines, findings = strip_noise(text), []
    ranges = section_ranges(lines)
    items, current = [], None
    start, end = ranges.get('acceptance criteria', (0, 0))
    for i in range(start + 1, end):
        line = lines[i]
        match = CRITERION.match(line)
        if match:
            box = line[0] in '-*+'
            number = None if box else int(re.match(r'\d+', line).group(0))
            current = {'text': match.group(1), 'line': i + 1, 'box': box, 'number': number,
                       'ticked': (line[line.index('[') + 1] != ' ') if box else None}
            items.append(current)
        elif current and line.strip() and line[0] in ' \t':
            current['text'] += ' ' + line.strip()
        elif line.strip():
            current = None
    criteria, seen = [], {}
    for item in items:
        where = f'{label}:{item["line"]}'
        given = CRITERION_ID.match(item['text'])
        if given:
            if given.group(1) != key:
                findings.append(fail(f'{where}: criterion id {given.group(1)}-{given.group(2)} must start with the key {key}-'))
                continue
            if item['box'] or item['number'] is None:
                item['number'] = int(given.group(2))
            item['text'] = given.group(3)
        elif item['box']:
            findings.append(fail(f'{where}: a checkbox criterion needs its id ("- [ ] {key}-<n>: …")'))
            continue
        rid = f'{key}-{item["number"]}'
        criterion = {'id': rid, 'prefix': key, 'line': item['line'], 'title': item['text'], 'criteria': [item['text']],
                     'verify': 'test', 'verify_detail': '', 'verify_line': None, 'ticked': item['ticked']}
        tag = STORY_VERIFY.search(item['text'])
        if tag:
            criterion['title'] = criterion['criteria'][0] = item['text'][:tag.start()].rstrip()
            criterion['verify_line'] = item['line']
            findings += _set_verify(criterion, tag.group(1).strip(), where)
        if rid in seen:
            findings.append(fail(f'{where}: duplicate acceptance criterion {rid} (also line {seen[rid]})'))
            continue
        seen[rid] = item['line']
        criteria.append(criterion)
    return criteria, findings


def spec_findings(text, label, criteria):
    """The accepted gate on spec.md: every section of the template present and filled, at least one criterion."""
    lines, findings = strip_noise(text), []
    ranges = section_ranges(lines)
    for name in SPEC_SECTIONS:
        if name not in ranges:
            findings.append(fail(f'{label}: no "## {name.title()}" section (spec template)'))
            continue
        start, end = ranges[name]
        if name != 'acceptance criteria' and not any(x.strip() and not x.lstrip().startswith('#') for x in lines[start + 1:end]):
            findings.append(fail(f'{label}:{start + 1}: "## {name.title()}" is empty'))
    if 'acceptance criteria' in ranges and not criteria:
        findings.append(fail(f'{label}: "## Acceptance Criteria" has no acceptance criterion ("- [ ] <KEY>-1: …")'))
    if 'user stories' in ranges or 'problem statement' in ranges:
        findings.append(fail(f'{label}: the old Problem Statement / User Stories template is no longer read: write '
                             'Goal, Context, Constraints, Acceptance Criteria and Non-Goals (skill spec)'))
    return findings


def spec_security(text):
    """spec.md records security decisions: a `### Security` heading or a **Security** bullet in Constraints."""
    lines, ranges = strip_noise(text), section_ranges(strip_noise(text))
    start, end = ranges.get('constraints', (0, 0))
    return any(SECURITY_DECISION.match(x) for x in lines[start + 1:end])


PLAN_TITLES = {'approach': 'Approach', 'trade-offs': 'Trade-offs', 'files affected': 'Files Affected',
               'sequencing': 'Sequencing'}


def plan_doc_findings(text, label):
    """plan.md: Approach, Trade-offs, Files Affected and Sequencing, each present and filled."""
    lines, findings = strip_noise(text), []
    ranges = section_ranges(lines)
    for name in PLAN_SECTIONS:
        if name not in ranges:
            findings.append(fail(f'{label}: no "## {PLAN_TITLES[name]}" section (plan template)'))
        elif not any(x.strip() and not x.lstrip().startswith('#') for x in lines[ranges[name][0] + 1:ranges[name][1]]):
            findings.append(fail(f'{label}:{ranges[name][0] + 1}: "## {PLAN_TITLES[name]}" is empty'))
    return findings


def parse_tasks(text, label):
    """(tasks, findings) for tasks.md: `## T<n>: <title>` sections with `Blocked by:`, `Covers:`, `Status:`
    (ready-for-agent | done), acceptance checkboxes (the done checks) and optional `Test:`, `Files:`."""
    tickets, findings, current = [], [], None
    for n, line in enumerate(strip_noise(text), 1):
        heading = HEADING.match(line)
        if heading:
            current = None
            if len(heading.group(1)) == 2:
                title = heading.group(2)
                token = (title.split() or [''])[0].rstrip(':.')
                if TASK_ID.match(token):
                    current = {'id': token, 'title': title[len(token):].strip(' :.—-'), 'line': n, 'fields': {},
                               'criteria': [], 'status_line': None}
                    tickets.append(current)
                elif re.match(r'^T\S*\d', token):
                    findings.append(fail(f'{label}:{n}: task ID {token!r} must be T<n>'))
            continue
        if current is None:
            continue
        box = CHECKBOX.match(line.strip())
        if box:
            current['criteria'].append({'done': box.group(2) != ' ', 'text': box.group(3).strip(), 'line': n})
            continue
        field = TICKET_FIELD.match(line.strip())
        if field:
            name = {'blocked by': 'depends', 'blocked-by': 'depends'}.get(
                field.group(1).lower(), field.group(1).lower())
            current['fields'].setdefault(name, field.group(2).strip())
            if name == 'status' and current['status_line'] is None:
                current['status_line'] = n
    result = []
    for raw in tickets:
        status = raw['fields'].get('status', 'ready-for-agent').strip().lower()
        criteria = raw.pop('criteria')
        status_line = raw.pop('status_line')
        raw['done'] = status.startswith('done')
        ticket = _task(raw)
        ticket.update(criteria=criteria, status_line=status_line)
        result.append(ticket)
    return result, findings


def _task(raw):
    fields = raw.pop('fields')
    covers = fields.get('covers')
    none = re.match(r'^none\b' + DASH + r'(.*)$', covers or '', re.I)
    files = []
    for part in (fields.get('files') or '').split(','):
        part = re.sub(r'\(new\)\s*$', '', part).strip().strip('`\'"').strip()
        if part and part.lower() != 'none':
            part = re.sub(r'^\./', '', part)
            files.append(part + '**' if part.endswith('/') else part)
    raw.update({'covers': [] if none or covers is None else _covers(covers),
                'covers_given': covers is not None, 'covers_none': none.group(1).strip() if none else None,
                'depends': re.findall(r'\bT\d+\b', fields.get('depends') or ''),
                'files': files, 'test': fields.get('test', '')})
    return raw


def _covers(value):
    """Requirement IDs in a covers list; `RFD-3..RFD-6` and `RFD-3..6` are inclusive ranges."""
    ids = []
    for prefix, first, second in re.findall(r'\b([A-Z][A-Z0-9]*)-(\d+)(?:\s*(?:\.\.|–|—)\s*(?:\1-)?(\d+))?\b', value):
        last = int(second) if second else int(first)
        ids += [f'{prefix}-{n}' for n in range(int(first), max(int(first), last) + 1)]
    return list(dict.fromkeys(ids))


def _switch(value, name, label, findings):
    """The reason of a `none — <reason>` waiver, or None for `required` (the default)."""
    if value is None or (isinstance(value, str) and value.strip().lower() == 'required'):
        return None
    waiver = WAIVER.match(value.strip()) if isinstance(value, str) else None
    if not waiver:
        findings.append(fail(f'{label}: {name} must be "required" or "none — <reason>"'))
    elif not waiver.group(1).strip():
        findings.append(fail(f'{label}: {name}: "none" needs a reason ("none — <reason>")'))
    else:
        return waiver.group(1).strip()
    return None


def _canonical(text):
    try:
        return json.dumps(json.loads(text), sort_keys=True)
    except ValueError:
        return text.strip()


def load_config(repo, folders):
    """The repository config for the first of `folders` that has one, or None.

    The gates read it from the trusted ref (the default branch; `--base` in CI): the command that verifies a branch
    is not the branch's to choose. A config that exists only on this branch is `onboarding` (trust on first use, with
    a warning a person is meant to read). Adds: source ('base' | 'onboarding'), ref, dir (where the command runs),
    label, findings."""
    trusted = repo.trusted_ref
    found = []
    for folder in folders:
        rel = repo.rel(folder / CONFIG_NAME)
        base = repo.show(trusted, rel) if trusted else None
        local, _ = read_text(folder / CONFIG_NAME, rel)
        if base is not None or local is not None:
            found.append((folder, rel, base, local))
    if not found:
        return None
    # A config that is on the trusted ref wins, wherever it is: a branch that adds a nearer one (a service folder)
    # does not choose its own command. Onboarding is for a repository that has none there.
    first = next((item for item in found if item[2] is not None), found[0])
    folder, rel, base, local = first
    ignored = [item[1] for item in found if item[2] is None and first[2] is not None]
    if base is not None:
        text = base.decode('utf-8', 'replace').replace('\r\n', '\n')
        config, findings = parse_config(text, f'{rel} on {trusted}')
        if local is None:
            findings.append(warn(f'{rel} is missing here: the gates use the version on {trusted}'))
        elif _canonical(local) != _canonical(text):
            findings.append(warn(f'{rel} differs from {trusted}: the gates use the version on {trusted} until this '
                                 'change is merged (a branch does not choose the command that verifies it)'))
        findings += [warn(f'{name} exists only on this branch and is ignored: the gates use {rel} on {trusted}')
                     for name in ignored]
        source = 'base'
    else:
        config, findings = parse_config(local, rel)
        where = f'not on {trusted} yet' if trusted else 'no default branch was found to read it from'
        findings.append(warn(f'onboarding: {rel} exists only on this branch ({where}). A person must read it '
                             'before the merge: it names the command every later gate trusts'))
        if not trusted and repo.has_origin():
            findings.append(fail('the default branch of origin was not found (no origin/HEAD, and no main, master or '
                                 'init.defaultBranch there): run `git remote set-head origin -a` so that the config '
                                 'is read from it, not from this branch'))
        source = 'onboarding'
    config.update(source=source, ref=trusted, dir=folder, label=rel, findings=findings)
    return config


def same_command(a, b):
    return ' '.join(str(a).split()) == ' '.join(str(b).split())


def says_green(value):
    value = (value or '').lower()
    return bool(re.search(r'\b(green|pass(ed|es|ing)?)\b', value)) and \
        not re.search(r'\b(not|no|red|fail\w*|pending|cancel\w*)\b', value)


def parse_config(text, label):
    """(config, findings) for the repository config, schema 1:

      {"schema": 1,
       "verify": {"cmd": "<the full test suite>",
                  "junit": "<glob of the reports it writes>" | "none — <reason>",
                  "unit": "<the fast unit-test command>",         optional: the task loop (red, green) runs this
                  "guardrails": {"lint": T, "secrets": T, "mutation": T}},   T: a tool in cmd | "none — <reason>"
       "ci": "required" | "none — <reason>"}                      optional, default required

    config: cmd, unit (or None), junit (glob or None), junit_waiver, ci_waiver. Waivers hold the reason."""
    try:
        data = json.loads(text)
    except ValueError as err:
        return {}, [fail(f'{label}: not valid JSON ({err})')]
    if not isinstance(data, dict):
        return {}, [fail(f'{label}: must be a JSON object')]
    findings = []
    schema = data.get('schema')
    if not isinstance(schema, int) or isinstance(schema, bool) or schema < 1:
        findings.append(fail(f'{label}: "schema": {SCHEMA} is required'))
    elif schema > SCHEMA:
        findings.append(fail(f'{label}: schema {schema} is newer than this plugin reads ({SCHEMA}): update the plugin'))
    verify = data.get('verify')
    if not isinstance(verify, dict):
        verify = {}
    cmd = verify.get('cmd')
    if not isinstance(cmd, str) or not cmd.strip():
        findings.append(fail(f'{label}: "verify.cmd" must be the command that runs the full test suite'))
        cmd = ''
    junit, glob, junit_waiver = verify.get('junit'), None, None
    if not isinstance(junit, str) or not junit.strip():
        findings.append(fail(f'{label}: "verify.junit" must be the glob of the JUnit reports the command writes, or '
                             '"none — <reason>"'))
    else:
        waiver = WAIVER.match(junit.strip())
        if waiver and not waiver.group(1).strip():
            findings.append(fail(f'{label}: "verify.junit": "none" needs a reason ("none — <reason>")'))
        elif waiver:
            junit_waiver = waiver.group(1).strip()
        else:
            glob = junit.strip()
    if 'revert_check' in verify:
        findings.append(warn(f'{label}: "verify.revert_check" was removed in 8.3.0 and is ignored: delete it '
                             '(for tests that prove nothing, run a mutation-testing tool in the pinned command)'))
    guardrails = _guardrails(verify.get('guardrails'), cmd, label, findings)
    unit = verify.get('unit')
    if unit is not None and (not isinstance(unit, str) or not unit.strip()):
        findings.append(fail(f'{label}: "verify.unit" must be the command that runs the fast unit tests (omit it if none)'))
        unit = None
    return {'cmd': cmd.strip(), 'unit': unit.strip() if unit else None, 'junit': glob, 'junit_waiver': junit_waiver,
            'guardrails': guardrails, 'ci_waiver': _switch(data.get('ci'), '"ci"', label, findings),
            'api': _api_block(data.get('api'), label, findings)}, findings


GUARDRAILS = ('lint', 'secrets', 'mutation')
GUARDRAIL_LABELS = {'lint': 'Lint', 'secrets': 'Secrets scan', 'mutation': 'Mutation testing'}


def command_words(cmd):
    """The words of a shell command, comments dropped, operators split off, paths reduced to their last part."""
    try:
        lexer = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lexer.whitespace_split, lexer.commenters = True, '#'
        words = list(lexer)
    except ValueError:
        words = cmd.split()
    return [word if word.startswith('-') else os.path.basename(word) or word for word in words]


def runs_tool(cmd, tool):
    """True when the tool's words appear in a row among the command's words (`lint` does not match `splint`, nor a
    comment). It proves the command names the tool, not that the tool runs: `true || gitleaks` still matches."""
    try:
        wanted = command_words(tool)
    except ValueError:
        wanted = tool.split()
    words = command_words(cmd)
    return bool(wanted) and any(words[i:i + len(wanted)] == wanted for i in range(len(words) - len(wanted) + 1))


def _guardrails(block, cmd, label, findings):
    """verify.guardrails: {lint, secrets, mutation}, each a tool name that appears in verify.cmd or "none — <reason>".
    Absent ones warn (older configs keep working); a named tool the command does not run fails. -> {name: value}."""
    if block is None:
        block = {}
    if not isinstance(block, dict):
        findings.append(fail(f'{label}: "verify.guardrails" must be an object with {", ".join(GUARDRAILS)}'))
        return {}
    declared = {}
    for name, value in block.items():
        if name not in GUARDRAILS:
            findings.append(fail(f'{label}: "verify.guardrails.{name}" is not one of {", ".join(GUARDRAILS)}'))
        elif not isinstance(value, str) or not value.strip():
            findings.append(fail(f'{label}: "verify.guardrails.{name}" must be a tool name that appears in verify.cmd '
                                 'or "none — <reason>"'))
        else:
            waiver = WAIVER.match(value.strip())
            if waiver and not waiver.group(1).strip():
                findings.append(fail(f'{label}: "verify.guardrails.{name}": "none" needs a reason ("none — <reason>")'))
            elif not waiver and len(value.strip()) < 3:
                findings.append(fail(f'{label}: "verify.guardrails.{name}" {value.strip()!r} is too short to be a tool name'))
            elif not waiver and not runs_tool(cmd, value.strip()):
                findings.append(fail(f'{label}: "verify.guardrails.{name}" names {value.strip()!r}, which verify.cmd '
                                     'does not run: add it to the command or write "none — <reason>"'))
            else:
                declared[name] = value.strip()
    missing = [name for name in GUARDRAILS if name not in block]
    if missing:
        findings.append(warn(f'{label}: "verify.guardrails" does not declare {", ".join(missing)}: name the tool '
                             'verify.cmd runs for each (lint, secrets scan, mutation testing on the touched files) '
                             'or "none — <reason>"; the reviewer carries what the command does not'))
    return declared


def _api_block(api, label, findings):
    """The optional "api" block (scripts/api-sync.py): the local service whose OpenAPI document is the contract.
    "ready" and "openapi" are a path ("/v3/api-docs", the host is the one the service runs on) or a URL on the
    loopback interface; "port" fixes the port; nothing in it ever calls another host."""
    if api is None:
        return None
    if not isinstance(api, dict) or not isinstance(api.get('openapi'), str):
        findings.append(fail(f'{label}: "api" must be an object with the "openapi" path or URL of the local service'))
        return None
    block = {'start': None, 'ready': None, 'openapi': api['openapi'].strip(), 'base': None, 'port': None, 'token_env': None}
    for key in ('start', 'ready', 'base'):
        if api.get(key) is not None and (not isinstance(api[key], str) or not api[key].strip()):
            findings.append(fail(f'{label}: "api.{key}" must be a non-empty string'))
        elif api.get(key):
            block[key] = api[key].strip()
    token_env = api.get('token_env')
    if token_env is not None:
        if isinstance(token_env, str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', token_env):
            block['token_env'] = token_env
        else:
            findings.append(fail(f'{label}: "api.token_env" is the NAME of the environment variable that holds the '
                                 'bearer token, never the token itself'))
    port = api.get('port')
    if port is not None:
        if isinstance(port, int) and not isinstance(port, bool) and 0 < port < 65536:
            block['port'] = port
        else:
            findings.append(fail(f'{label}: "api.port" must be a port number'))
    for key in ('ready', 'openapi', 'base'):
        value = block[key]
        if not value or (key != 'base' and value.startswith('/')):
            continue
        parts = urllib.parse.urlsplit(value)
        if parts.scheme not in ('http', 'https') or parts.hostname not in ('localhost', '127.0.0.1', '::1'):
            findings.append(fail(f'{label}: "api.{key}" must be a path such as "/v3/api-docs" or an http(s) URL on '
                                 'localhost, 127.0.0.1 or ::1 (the loopback interface): the calls never leave this machine'))
    if not block['base'] and not block['openapi'].startswith('/'):
        parts = urllib.parse.urlsplit(block['openapi'])
        block['base'] = f'{parts.scheme}://{parts.netloc}'
    return block


def parse_review(text, label):
    """(review, findings): review.md is one checklist (`- acceptance: pass — <evidence>`), the findings
    (`- [ ] R1 (blocker): file:line — one-line fix`, closed with `fixed:`, `cleared:` or `deferred:`) and a `Verdict:` line."""
    meta, start = parse_frontmatter(text)
    lines = strip_noise(text)
    review = {'round': (meta or {}).get('round', ''), 'checks': {}, 'findings': [], 'verdict': None, 'verdict_line': None}
    problems = []
    for i in range(start, len(lines)):
        line = lines[i]
        check = CHECK_LINE.match(line)
        if check and check.group(1).lower() in REVIEW_ITEMS:
            result = check.group(2).lower().replace('.', '')
            review['checks'].setdefault(check.group(1).lower(), {'result': 'na' if result == 'na' else result,
                                                                 'note': check.group(3).strip(' .—–-:'), 'line': i + 1})
            continue
        verdict = REVIEW_VERDICT.match(line)
        if verdict and review['verdict'] is None:
            review['verdict'], review['verdict_line'] = verdict.group(1).upper(), i + 1
            continue
        plain = PLAIN_FINDING.match(line)
        if plain:
            problems.append(fail(f'{label}:{i + 1}: {plain.group(1)} is a finding but not a checkbox '
                                 f'("- [ ] {plain.group(1)} (blocker): ..."): an untracked finding counts as open'))
        box = CHECKBOX.match(line.strip())
        if box:
            match = FINDING.match(box.group(3).strip())
            review['findings'].append({
                'id': match.group(1) if match else None, 'open': box.group(2) == ' ',
                'severity': (match.group(2) or '').strip().lower() if match else '', 'text': box.group(3).strip(),
                'line': i + 1})
    return review, problems


def review_findings(review, label):
    """Gate checks on review.md: every checklist item answered, none failed, no open blocker, closed findings say
    how, the verdict is APPROVE, at most MAX_ROUNDS rounds."""
    findings = []
    for item in REVIEW_ITEMS:
        found = review['checks'].get(item)
        if found is None:
            findings.append(fail(f'{label}: checklist item "{item}" is missing (`- {item}: pass|fail|n.a. — <evidence>`)'))
        elif found['result'] == 'fail':
            findings.append(fail(f'{label}:{found["line"]}: checklist item "{item}" failed: {found["note"][:100]}'))
        elif found['result'] == 'pass' and not re.search(r'\w', found['note']):
            findings.append(fail(f'{label}:{found["line"]}: "{item}: pass" has no evidence: name the file:line or the '
                                 'test that shows it'))
        elif found['result'] == 'na' and (item != 'security' or not found['note']):
            findings.append(fail(f'{label}:{found["line"]}: "{item}: n.a." is only for security, and it says why '
                                 '(the diff touches no trust boundary)'))
    for item in review['findings']:
        where, name = f'{label}:{item["line"]}', item['id'] or 'finding'
        if item['severity'] not in ('blocker', 'warning', 'nit'):
            findings.append(warn(f'{where}: {name} has no severity (blocker, warning or nit)'))
        if item['open']:
            findings.append(fail(f'{where}: open blocker {name}: {item["text"][:100]}') if item['severity'] == 'blocker'
                            else warn(f'{where}: open {item["severity"] or "finding"} {name}: {item["text"][:100]}'))
        elif not re.search(r'\b(fixed|cleared|deferred)\s*:', item['text'], re.I):
            findings.append(fail(f'{where}: {name} is closed but says none of "fixed:", "cleared:" or "deferred:"'))
        elif re.search(r'\bdeferred\s*:', item['text'], re.I):
            findings.append(warn(f'{where}: {name} is an owner decision, not a fix: it blocks shipping until the line '
                                 f'says "resolved: <who decided what>"'))
        elif item['severity'] == 'blocker' and re.search(r'\bcleared\s*:.*\b(non-?goals?|assumptions?|spec (line|context))\b',
                                                         item['text'], re.I):
            findings.append(warn(f'{where}: blocker {name} is cleared by the spec\'s own Non-Goals or Assumptions: if that '
                                 'text did not come from the source ticket or the owner, close it "deferred:" instead'))
    if review['verdict'] is None:
        findings.append(fail(f'{label}: no "Verdict: APPROVE" or "Verdict: REQUEST_CHANGES" line'))
    elif review['verdict'] != 'APPROVE':
        findings.append(fail(f'{label}:{review["verdict_line"]}: the verdict is REQUEST_CHANGES: fix, then review once '
                             f'more (round {MAX_ROUNDS} is the last; after it, ask the user)'))
    if str(review['round']).isdigit() and int(review['round']) > MAX_ROUNDS:
        findings.append(fail(f'{label}: round {review["round"]}: a review runs at most {MAX_ROUNDS} rounds; '
                             'ask the user how to proceed'))
    return findings


def parse_ship(text, label):
    meta, start = parse_frontmatter(text)
    raw, lines = strip_noise(text, fences=False), strip_noise(text)
    ship = {'decision': (meta or {}).get('decision', ''),
            'frontmatter': meta is not None, 'sections': {}, 'ci': None, 'ci_line': None}
    for name, (head, end) in section_ranges(lines, start).items():
        ship['sections'][name] = any(x.strip() for x in raw[head + 1:end])
        if name == 'checks':
            for i in range(head + 1, end):
                match = re.match(r'^\s*(?:[-*+]\s+)?[*_]*CI[*_]*\s*:\s*(.*)$', raw[i])
                if match and ship['ci'] is None:
                    ship['ci'], ship['ci_line'] = match.group(1).strip(), i + 1
    return ship, []


def ship_findings(ship, label):
    """Structure checks of ship.md (CI is checked by the gate)."""
    findings = []
    if not ship['frontmatter']:
        findings.append(fail(f'{label}:1: no frontmatter (decision: GO)'))
    if ship['decision'] != 'GO':
        findings.append(fail(f'{label}: decision is {ship["decision"] or "missing"!s}, not GO'))
    for title in ('Rollback', 'Post-release verification', 'Learn'):
        if not ship['sections'].get(title.lower()):
            findings.append(fail(f'{label}: "## {title}" is missing or empty'))
    return findings


__all__ = [name for name in dir() if not name.startswith('__')]  # private names too: the layers above use them
