"""The gate of each stage. Every gate reads files only (README frontmatter, spec.md, plan.md, tasks.md, review.md, ship.md);
the suite is run by `aidlc verify`, `aidlc advance SPEC verified` and `aidlc ci`, never read back from a log."""
from aidlc_lib.core import *  # noqa: F401,F403
from aidlc_lib.parsers import *  # noqa: F401,F403
from aidlc_lib.graph import *  # noqa: F401,F403
from aidlc_lib.model import *  # noqa: F401,F403


def _signed(spec, field, command):
    value = spec.meta.get(field, '')
    if not value or re.search(r'<[^>]*>', value):
        return [fail(f'{spec.label("README.md")}: {field}: is not set ({command}: a person approves, or the request '
                     'delegated it and `--delegated` says so)')]
    return []


def gate_accepted(spec):
    readme, findings = spec.label('README.md'), []
    key = spec.meta.get('key', '')
    if not KEY.match(key):
        findings.append(fail(f'{readme}: key: {key!r} must be 2-6 capital letters (prefix of every requirement ID)'))
    else:
        for other in spec.repo.spec_dirs():
            if other != spec.dir and Spec(other, spec.repo).meta.get('key') == key:
                findings.append(fail(f'{readme}: key {key} is also used by {spec.repo.rel(other)}'))
    findings += spec.requirements[1]
    findings += _security(spec) + _contracts_hint(spec)
    approval = _signed(spec, 'approved_by', f'aidlc approve {spec.slug}')
    if spec.repo.fast:
        return findings + [warn('contract gate not run (fast status)')] + approval
    try:
        for level, message in _contract.run(spec.dir, repo_arg=spec.repo.root):
            if level != 'OK':
                findings.append((level, 'contract gate: ' + message.replace(str(spec.dir), spec.repo.rel(spec.dir))))
    except Exception as err:
        findings.append(fail(f'contract gate could not run ({err.__class__.__name__}: {err})'))
    return findings + approval


def _security(spec):
    waiver = NOT_APPLICABLE.match(spec.meta.get('security', ''))
    if waiver:
        return [] if waiver.group(1).strip() else [
            fail(f'{spec.label("README.md")}: security: not-applicable needs "— <reason>"')]
    text, _ = read_text(spec.dir / 'spec.md', spec.label('spec.md'))
    if text is not None and spec_security(text):
        return []
    return [fail(f'{spec.label("spec.md")}: Constraints has no security controls (a "### Security" subsection or '
                 'a "**Security**" bullet: assets, threats, numbered controls), or set README '
                 'security: not-applicable — <reason>')]


def _contracts_hint(spec):
    if spec.meta.get('contract', '').strip().lower() != 'external':
        return []
    text, _ = read_text(spec.dir / 'spec.md', spec.label('spec.md'))
    if text is None or 'contracts' in section_ranges(strip_noise(text)):
        return []
    return [warn(f'{spec.label("spec.md")}: contract: external but no "## Contracts" section (each interface once, '
                 'with its source)')]


def gate_planned(spec):
    reqs = spec.requirements[0]
    tasks, problems = spec.tasks
    findings = earlier(gate_accepted(spec)) + problems + _plan_doc(spec)
    findings += _signed(spec, 'plan_approved_by', f'aidlc approve {spec.slug} --plan')
    if tasks is None:
        return unique(findings + (spec.missing(spec.tasks_name) if not problems else []))
    ids = [r['id'] for r in reqs if r['verify'] != 'none'] if reqs is not None else None
    findings += plan_findings(tasks, ids, spec.label(spec.tasks_name))
    config = spec.config
    full = config['cmd'] if config and not failed(config['findings']) else None
    for task in tasks if full else []:
        if task['test'] and same_command(task['test'], full):
            findings.append(warn(f'{spec.label(spec.tasks_name)}: {task["id"]} Test: runs the full suite; use the unit '
                                 'command (red and green run the unit tests only)'))
    return unique(findings)


def _plan_doc(spec):
    """plan.md with its four sections. A spec still on 8.0.0's tickets.md (the approach was written at its top) only warns."""
    text, error = read_text(spec.dir / 'plan.md', spec.label('plan.md'))
    if text is None:
        if error:
            return [fail(error)]
        return [warn(f'{spec.label("plan.md")}: missing (a tickets.md spec predates it)')] \
            if spec.tasks_name == 'tickets.md' else spec.missing('plan.md')
    return plan_doc_findings(text, spec.label('plan.md'))


def gate_building(spec):
    findings, branch = [], spec.repo.branch()
    if not branch:
        findings.append(fail('not on a branch (detached HEAD or no git repository): check out a feature branch'))
    elif branch in spec.repo.default_branches():
        findings.append(fail(f'current branch {branch} is the default branch: create a feature branch'))
    recorded = spec.meta.get('branch', '')
    if recorded and branch and recorded != branch:
        findings.append(fail(f'{spec.label("README.md")}: branch: {recorded} but the current branch is {branch}'))
    return findings


def gate_verified(spec):
    """What the files show: every task done with its criteria ticked, every `Verify: test` criterion named by a test.
    That the suite is green is not read from here: `advance verified`, `verify` and `ci` run it."""
    findings = earlier(gate_planned(spec))
    for task in spec.tasks[0] or []:
        where = f'{spec.label(spec.tasks_name)}:{task["line"]}'
        if not task['done']:
            findings.append(fail(f'{where}: {task["id"]} is not done (aidlc task-done)'))
        findings += [fail(f'{spec.label(spec.tasks_name)}:{c["line"]}: {task["id"]} acceptance criterion not ticked: '
                          f'{c["text"][:80]}') for c in task.get('criteria', []) if not c['done']]
    for req in spec.requirements[0] or []:
        if req['verify'] == 'test' and not spec.repo.tests_referencing(req['id']):
            findings.append(fail(f'{spec.label("spec.md")}:{req["line"]}: {req["id"]} (Verify: test) is not '
                                 'referenced by any test file'))
    config = spec.config
    if config is None:
        findings.append(fail(NO_CONFIG.format(name=CONFIG_NAME)))
    else:
        findings += config['findings']
    return unique(findings)


def _tested(spec):
    return [r['id'] for r in spec.requirements[0] or [] if r['verify'] == 'test']


def _revert_verdict(code, junit, still_green, tested):
    """(level, message) of a revert-check run: the suite must fail without the production change, and with JUnit at
    least one story of this spec must have a test that stopped passing."""
    if code == 124:
        return fail('the revert check timed out: a suite that does not finish proves nothing')
    if code == 0:
        return fail('the suite still passes without the production change: no test depends on it')
    if isinstance(junit, dict) and tested and set(tested) <= set(still_green):
        return fail(f'every criterion test of this spec still passes without the production change '
                    f'({", ".join(still_green)}): the suite went red for another reason')
    return 'OK', f'the suite goes red without the production change (exit {code})'


def gate_reviewed(spec):
    before = earlier(gate_verified(spec))
    review, findings = spec.review
    if review is None:
        return unique(before + (findings or spec.missing('review.md')))
    return unique(before + findings + review_findings(review, spec.label('review.md')))


def _stage_at_least(spec, stage):
    current = spec.stage
    if current in STAGES and STAGES.index(current) >= STAGES.index(stage):
        return []
    return [fail(f'{spec.label("README.md")}: stage is {current}; this gate needs stage {stage}')]


def gate_shipped(spec):
    findings = _stage_at_least(spec, 'reviewed') + earlier(gate_reviewed(spec))
    ship, problems = spec.ship
    findings += problems
    if ship is None:
        return unique(findings + (spec.missing('ship.md') if not problems else []))
    label = spec.label('ship.md')
    findings += _open_owner_decisions(spec)
    return unique(findings + ship_findings(ship, label) + _ci_findings(spec, ship, label) + _changelog(spec, ship, label))


def _open_owner_decisions(spec):
    """A review finding closed `deferred:` is the owner's call: shipping waits until its line says `resolved:`."""
    review, _ = spec.review
    if review is None:
        return []
    label = spec.label('review.md')
    return [fail(f'{label}:{item["line"]}: owner decision open for {item["id"] or "a finding"}: the line needs '
                 f'"resolved: <who decided what>" before this ships')
            for item in review['findings']
            if not item['open'] and re.search(r'\bdeferred\s*:', item['text'], re.I)
            and not re.search(r'\bresolved\s*:', item['text'], re.I)]


def gh_checks(root, branch):
    """[(name, state)] from the PR's CI: `gh pr checks <branch>`, or Bitbucket's PR statuses (scripts/pr.py); None
    when nothing can tell (CLI or credentials missing, no checks reported)."""
    if not branch or branch.startswith('-'):
        return None
    try:
        pr = _load('aegisops_harness_pr', HERE / 'pr.py')
        if pr.provider(root)[0] == 'bitbucket':
            return pr.checks_for(root, branch)
    except Exception:
        pass
    exe = os.environ['AIDLC_GH'] if 'AIDLC_GH' in os.environ else shutil.which('gh')
    if not exe or not os.access(exe, os.X_OK):
        return None
    try:  # `--` ends gh's flags, so a branch name can never be read as an option
        result = subprocess.run([exe, 'pr', 'checks', '--', branch], cwd=root, capture_output=True, text=True,
                                timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    rows = []
    for line in result.stdout.splitlines():
        cols = line.split('\t')
        if len(cols) >= 2 and cols[1].strip().lower() in GH_STATES:
            rows.append((cols[0].strip(), cols[1].strip().lower()))
    return rows or None


def _ci_findings(spec, ship, label):
    """CI is green according to the provider. A sentence in ship.md is taken at its word only when the repository
    config waives CI, which is a person's decision on the default branch."""
    if spec.repo.fast:
        return [warn('CI not checked (fast status)')]
    branch = spec.meta.get('branch') or spec.repo.branch()
    checks = gh_checks(spec.repo.root, branch)
    if checks is not None:
        bad = [f'{name} ({state})' for name, state in checks if state not in ('pass', 'skipping')]
        return [fail(f'CI is not green (pr.py checks {branch}): {", ".join(bad[:8])}')] if bad else []
    config = spec.config or {}
    if not config.get('ci_waiver'):
        return [fail(f'no CI result for {branch}: `pr.py checks` returned nothing (gh missing or not signed in, no PR '
                     f'yet, or no CI on this repository). The shipped gate needs a result from CI, not a line in '
                     f'{label}; a repository without CI says so in {CONFIG_NAME}: "ci": "none — <reason>"')]
    waived = warn(f'CI is waived in {config["label"]} ({config["ci_waiver"]}): the "CI:" line of {label} is taken at '
                  'its word')
    if ship['ci'] is None:
        return [waived, fail(f'{label}: no "CI:" line in ## Checks')]
    if not says_green(ship['ci']):
        return [waived, fail(f'{label}:{ship["ci_line"]}: CI is not green: {ship["ci"]}')]
    return [waived]


def _changelog(spec, ship, label):
    version = ship['version']
    if not version or NOT_APPLICABLE.match(version) or re.match(r'^n/?a\b', version, re.I):
        return []
    changelog = next((p for p in (spec.service / 'CHANGELOG.md', spec.repo.root / 'CHANGELOG.md') if p.is_file()), None)
    if changelog is None:
        return []
    text, error = read_text(changelog, spec.repo.rel(changelog))
    if text is None:
        return [fail(error)]
    if re.search(rf'(?<![\w.-]){re.escape(version)}(?![\w.-]*\w)', text):
        return []
    return [fail(f'{spec.repo.rel(changelog)} does not mention version {version} ({label})')]


GATES = {'accepted': gate_accepted, 'planned': gate_planned, 'building': gate_building, 'verified': gate_verified,
         'reviewed': gate_reviewed, 'shipped': gate_shipped}


def next_stage(current):
    if current in STAGES[:-1]:
        return STAGES[STAGES.index(current) + 1]
    return None


def _check(spec, target=None):
    findings = list(spec.readme[2])
    target = target or next_stage(spec.stage)
    label = spec.repo.rel(spec.dir)
    if spec.dir in spec.repo.ignored_spec_dirs:
        findings.append(fail(f'{label}: git ignores this spec folder, so it is never committed and a PR cannot reach '
                             f'it; run `git add -f {label}` (see `git check-ignore -v {label}/README.md`)'))
    if target is None:
        return findings + [('OK', f'{label}: {spec.stage} has no next stage')]
    if target not in GATES:
        return findings + [fail(f'no gate for stage {target!r} (gates: {", ".join(GATES)})')]
    try:
        findings += GATES[target](spec)
    except Exception as err:  # a gate bug must be a finding, never a traceback
        findings.append(fail(f'{label}: gate {target} could not run ({err.__class__.__name__}: {err})'))
    if not failed(findings):
        findings.append(('OK', f'{label}: gate {target} passes'))
    return findings


__all__ = [name for name in dir() if not name.startswith('__')]  # private names too: the layers above use them
