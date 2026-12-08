"""One function per CLI command."""
from aidlc_lib.core import *  # noqa: F401,F403
from aidlc_lib.parsers import *  # noqa: F401,F403
from aidlc_lib.graph import *  # noqa: F401,F403
from aidlc_lib.model import *  # noqa: F401,F403
from aidlc_lib.gates import *  # noqa: F401,F403
from aidlc_lib.api import *  # noqa: F401,F403


def quoted(text):
    return json.dumps(' '.join(str(text).split()), ensure_ascii=False)


def run_command(cmd, cwd, timeout, env=None):
    """(exit code, last ~2KB of combined output); 124 on timeout. Nothing is streamed. `env` adds variables."""
    timed_out = False
    with tempfile.TemporaryFile() as out:
        try:
            proc = subprocess.Popen(cmd, shell=True, cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=out,
                                    stderr=subprocess.STDOUT, start_new_session=os.name == 'posix',
                                    env=dict(os.environ, **env) if env else None)
        except OSError as err:
            return 127, str(err)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out, code = True, 124
            _kill_tree(proc)
        except BaseException:  # Ctrl-C, SIGTERM: do not leave the suite running behind us
            _kill_tree(proc)
            raise
        size = out.seek(0, 2)
        out.seek(max(0, size - TAIL_BYTES))
        tail = out.read().decode('utf-8', 'replace')
    return code, tail + (f'\n[aidlc: timed out after {timeout}s]' if timed_out else '')


def _kill_tree(proc):
    """Kill the shell and its children (process group on POSIX; the shell alone elsewhere)."""
    killpg, sigkill = getattr(os, 'killpg', None), getattr(signal, 'SIGKILL', None)
    try:
        if killpg and sigkill:
            killpg(proc.pid, sigkill)
        else:
            proc.kill()
    except OSError:
        proc.kill()
    proc.wait()


def parse_junit(paths, req_ids, repo):
    """(summary, findings): summary {passed, failed, req_pass, req_fail, unreadable}."""
    patterns = {rid: id_pattern(rid) for rid in req_ids}
    summary = {'passed': 0, 'failed': 0, 'cases': 0, 'req_pass': set(), 'req_fail': set(), 'unreadable': False}
    findings = []
    for path in paths:
        try:
            root = ET.parse(str(path)).getroot()
        except ET.ParseError as err:
            summary['unreadable'] = True
            findings.append(fail(f'{repo.rel(path)}:{err.position[0]}: JUnit XML does not parse ({err})'))
            continue
        except OSError as err:
            summary['unreadable'] = True
            findings.append(fail(f'{repo.rel(path)}: unreadable ({err.strerror or err})'))
            continue
        for case in root.iter('testcase'):
            summary['cases'] += 1
            bad = case.find('failure') is not None or case.find('error') is not None
            skipped = case.find('skipped') is not None
            summary['failed' if bad else 'passed'] += 0 if skipped and not bad else 1
            name = f'{case.get("classname", "")} {case.get("name", "")}'
            for rid, pattern in patterns.items():
                if pattern.search(name) and not (skipped and not bad):
                    summary['req_fail' if bad else 'req_pass'].add(rid)
    summary['req_pass'] = sorted(summary['req_pass'] - summary['req_fail'])
    summary['req_fail'] = sorted(summary['req_fail'])
    return summary, findings


def cmd_next(args):
    spec = spec_arg(args)
    tasks, findings = spec.tasks
    if not tasks or failed(findings):
        findings = findings or (spec.missing('tasks.md') if tasks is None
                                else plan_findings([], None, spec.label('tasks.md')))
        return finding_result(findings, {'spec': spec.repo.rel(spec.dir), 'ready': []})
    ready = ready_tasks(tasks)
    lines = [f'{t["id"]}: {t["title"]}' for t in ready]
    if not ready:
        lines = ['all tasks are done'] if all(t['done'] for t in tasks) else ['no task is ready (open dependencies)']
    return 0, {'spec': spec.repo.rel(spec.dir), 'ready': [t['id'] for t in ready]}, lines


def _clear_reports(config):
    """Delete the old JUnit reports before a run: a build tool that finds its outputs unchanged (Gradle's UP-TO-DATE or
    FROM-CACHE) writes no new report, and the run could not be tied to a test. Only git-ignored reports (build output) are deleted."""
    if not config['junit']:
        return
    found = [p for p in globlib.glob(os.path.join(str(config['dir']), config['junit']), recursive=True)
             if os.path.isfile(p) and not os.path.islink(p)]
    try:  # only what git ignores: a tracked report is code
        listed = subprocess.run(['git', 'check-ignore', '-z', '--stdin'], cwd=config['dir'], capture_output=True, text=True,
                                input='\0'.join(found), timeout=60).stdout.split('\0') if found else []
    except (OSError, subprocess.SubprocessError):
        return
    for path in set(listed) & set(found):
        try:
            os.unlink(path)
        except OSError:
            pass


def pinned_config(spec, args):
    """The usable config of a spec, or raise UsageError; (None, result) when the config itself has failures."""
    config = spec.config
    if config is None:
        raise UsageError(NO_CONFIG.format(name=CONFIG_NAME))
    if failed(config['findings']):
        return None, finding_result(config['findings'], {'spec': spec.repo.rel(spec.dir), 'command_exit': None})
    return config, None


def _ci_base(args):
    if args.base:
        return args.base
    for name in ('GITHUB_BASE_REF', 'BITBUCKET_PR_DESTINATION_BRANCH'):
        if os.environ.get(name):
            return 'origin/' + os.environ[name]
    return None


def _guardrail_waivers(config):
    waived = [(name, WAIVER.match(value)) for name, value in (config.get('guardrails') or {}).items()]
    return [f'{GUARDRAIL_LABELS[name]} is waived ({m.group(1).strip()})' for name, m in waived if m and name in GUARDRAIL_LABELS]


def _waivers(config):
    lines = []
    if config['source'] == 'onboarding':
        lines.append(f'ONBOARDING: the verify command comes from this change ({config["label"]} is not on '
                     f'{config["ref"] or "the default branch"} yet): read that file before approving')
    if config.get('junit_waiver'):
        lines.append(f'JUnit is waived ({config["junit_waiver"]}): criteria are traced by a text search, not by a test '
                     'that ran')
    lines += _guardrail_waivers(config)
    if config.get('ci_waiver'):
        lines.append(f'CI is waived ({config["ci_waiver"]})')
    return lines


def _ci_summary(head, branch, trusted, rows, findings):
    bound = any(row['stage'] != '-' for row in rows)
    ran = ('The suite was run by this job; nothing was taken from a stored log.' if bound else
           'No spec is bound to this branch. Only the pinned suite was run by this job (no stage required); '
           'nothing was taken from a stored log.')
    lines = [f'## Lifecycle gate: {"FAIL" if failed(findings) else "PASS"}', '',
             f'Head `{head}` ({branch or "detached"}) against `{trusted}`. {ran}', '']
    for row in rows:
        lines.append(f'- **{row["name"]}**, stage `{row["stage"]}`, verify command {row["config"] or "(none)"}')
    claims = [(row['name'], claim) for row in rows for claim in row['claims']]
    if claims:
        lines += ['', '### Not checked by this job (read it)', ''] + [f'- {name}: {claim}' for name, claim in claims]
    shown = [(level, message) for level, message in findings if level != 'OK']
    if shown:
        lines += ['', '### Findings', ''] + [f'- **{level}** {message.splitlines()[0]}' for level, message in shown]
    return lines


class Unbound:
    """What `aidlc ci` runs the pinned suite for when no spec is bound to the branch (a fix, a chore)."""

    def __init__(self, repo):
        self.repo, self.dir, self.requirements = repo, repo.root, ([], [])


def _junit_results(pattern, started, spec, repo, folder=None):
    """(summary or None, findings). Reports older than the run (1 s clock slack) are ignored."""
    paths = sorted(p for p in globlib.glob(os.path.join(str(folder or repo.root), pattern), recursive=True)
                   if os.path.isfile(p))
    fresh = [p for p in paths if os.path.getmtime(p) >= started - 1]
    findings = [warn(f'ignored {len(paths) - len(fresh)} JUnit file(s) older than this run')] if len(fresh) < len(paths) else []
    if not fresh:
        return None, findings + [fail(f'verify.junit {pattern} matches no report written by this run')]
    junit, problems = parse_junit(fresh, [r['id'] for r in spec.requirements[0] or []], repo)
    findings += problems
    if junit['unreadable']:
        return junit, findings
    if not junit['cases']:
        return junit, findings + [fail(f'verify.junit {pattern}: the reports hold no test case')]
    if junit['req_fail']:
        findings.append(fail(f'requirement tests failed: {", ".join(junit["req_fail"])}'))
    return junit, findings


def run_pinned(spec, config, timeout):
    """Run the pinned verify command once in the config's folder: (findings, payload). Nothing is written."""
    root = spec.repo.root
    before = Repo(root).code_changes()
    _clear_reports(config)
    started = time.time()
    code, tail = run_command(config['cmd'], config['dir'], timeout)
    repo = Repo(root)
    findings, junit = [], None
    if code != 0:
        findings.append(fail(f'the pinned command exited {code}\n{tail}'))
    if before != repo.code_changes():  # the tests did not run against one version of the code: not green
        findings.append(fail('the test command changed code files during the run (reports and build output belong '
                             'in git-ignored paths); fix that and re-run'))
    if config['junit']:
        junit, problems = _junit_results(config['junit'], started, spec, repo, config['dir'])
        findings += problems
        if code == 0 and junit and junit.get('failed'):
            findings.append(fail(f'the JUnit results hold {junit["failed"]} failed test(s) although the pinned command '
                                 'exited 0 (a runner that ignores failures is not a green suite)'))
    return findings, {'spec': repo.rel(spec.dir), 'pinned_command': config['cmd'], 'pinned': config['source'],
                      'command_exit': code, 'junit': junit, 'output_tail': tail}


def run_verification(spec, config, timeout):
    """The proof, computed now: the pinned suite once, then every `Verify: test` criterion must have a passing test
    in the JUnit reports. (findings, payload)."""
    notes = [f for f in config['findings'] if f[0] == 'WARN']
    notes += [warn(line) for line in _guardrail_waivers(config)]
    findings, payload = run_pinned(spec, config, timeout)
    findings = notes + findings
    junit = payload['junit']
    if isinstance(junit, dict) and not junit.get('unreadable'):
        findings += [fail(f'{rid} has no passing test in the JUnit results (skipped or absent)')
                     for rid in _tested(spec) if rid not in junit['req_pass'] and rid not in junit['req_fail']]
    elif config.get('junit_waiver') and _tested(spec):
        findings.append(warn(f'traceability is static (test files name the story IDs; no test is known to have run for '
                             f'them). JUnit is waived in {config["label"]}: {config["junit_waiver"]}'))
    return findings, payload


def cmd_verify(args):
    """Run the proof now (the pinned suite once, JUnit per criterion) and print it. Writes nothing."""
    spec = spec_arg(args)
    config, refused = pinned_config(spec, args)
    if refused:
        return refused
    findings, payload = run_verification(spec, config, args.timeout)
    ok = [('OK', f'verify: the pinned command exited {payload["command_exit"]}')] if not failed(findings) else []
    return finding_result(findings + ok, payload)


def cmd_status(args):
    root = repo_arg(args)
    items = status(root)
    lines = []
    for item in items:
        state = {True: 'PASS', False: 'BLOCKED', None: ''}[item['passes']]
        lines.append(f'{item["path"]}  {item["stage"]} → {item["next"] or "-"}  {state}')
        lines += [f'    {b}' for b in item['blockers'][:3]]
    return 0, {'repo': str(root), 'specs': items}, lines or ['no specs under docs/specs/ or */docs/specs/']


def cmd_check(args):
    spec = spec_arg(args)
    findings = _check(spec, args.to)
    return finding_result(findings, {'spec': spec.repo.rel(spec.dir), 'stage': spec.stage,
                                     'target': args.to or next_stage(spec.stage)})


def cmd_advance(args):
    spec = spec_arg(args)
    with spec_lock(spec.dir):
        return _advance(spec, args.stage, args)


def _advance(spec, target, args):
    current = spec.stage
    payload = {'spec': spec.repo.rel(spec.dir), 'from': current, 'to': target, 'advanced': False}
    if current not in STAGES:
        raise UsageError(f'{spec.label("README.md")}: {stage_problem(current)}')
    if args.back:
        return _move_back(spec, current, target, args.reason, payload)
    expected = STAGES[STAGES.index(target) - 1] if target in STAGES[1:] else None
    if expected != current and not (target == 'verified' and current == 'verified'):  # verified re-runs: re-prove, re-tick
        raise UsageError(f'{current} cannot advance to {target} (next: {next_stage(current) or "none"}; '
                         'use --back --reason to move backwards)')
    findings = [] if spec.key else [fail(f'{spec.label("README.md")}: no valid key: — add "key: <2-6 capitals>" '
                                         '(unique per repository) before advancing')]
    findings += _check(spec, target, ticking=target == 'verified')
    if target == 'verified' and not failed(findings):  # stateless: the suite runs now, nothing stored is trusted
        config, refused = pinned_config(spec, args)
        if refused:
            return refused
        proof, payload_run = run_verification(spec, config, args.timeout)
        findings = [f for f in findings if f[0] != 'OK'] + proof
        payload['command_exit'] = payload_run['command_exit']
        proven = payload_run['junit']['req_pass'] if isinstance(payload_run['junit'], dict) else None
    if failed(findings):
        return finding_result(findings, payload)
    updates = {'status': target, 'updated': today()}
    if target == 'executing':
        updates['branch'] = spec.repo.branch()
    set_frontmatter(spec.dir / 'README.md', updates)
    if target == 'verified':
        _set_boxes(spec, True, proven)
    payload.update(advanced=True)
    return finding_result(findings + [('OK', f'{payload["spec"]}: {current} → {target}')], payload)


def _set_boxes(spec, tick, proven=None):
    """Tick (`- [ ]` to `- [x]`) the `Verify: test` criteria with a passing test (`proven`; None when JUnit is waived:
    every one the gate traced), or untick every criterion. Only the box character of those lines changes; the file is
    read and written as bytes, so line endings and all other text stay identical."""
    path = spec.dir / 'spec.md'
    lines = path.read_bytes().split(b'\n')
    lines_by_no = {r['line']: r for r in spec.requirements[0] or []}
    changed = False
    for no, req in lines_by_no.items():
        if req.get('ticked') is None or no > len(lines):
            continue
        if tick and (req['ticked'] or req['verify'] != 'test' or (proven is not None and req['id'] not in proven)):
            continue
        if not tick and not req['ticked']:
            continue
        new = re.sub(rb'^([-*+]\s+\[)[ ](\])' if tick else rb'^([-*+]\s+\[)[xX](\])',
                     rb'\g<1>' + (b'x' if tick else b' ') + rb'\g<2>', lines[no - 1], count=1)
        changed = changed or new != lines[no - 1]
        lines[no - 1] = new
    if changed:
        path.write_bytes(b'\n'.join(lines))


def _move_back(spec, current, target, reason, payload):
    if not reason:
        raise UsageError('--back needs --reason')
    if current not in STAGES or target not in STAGES or STAGES.index(target) >= STAGES.index(current):
        raise UsageError(f'--back moves to an earlier stage than {current}')
    updates = {'status': target, 'updated': today()}
    if STAGES.index(target) <= STAGES.index('specified'):
        updates['plan_approved_by'] = ''  # the plan is reworked: it needs its own approval again
    if target == 'proposed':
        updates['approved_by'] = ''  # a spec sent back to proposed needs a fresh approval
    set_frontmatter(spec.dir / 'README.md', updates)
    if STAGES.index(target) <= STAGES.index('executing'):
        _set_boxes(spec, False)
    payload.update(advanced=True, reason=reason)
    return 0, payload, [f'OK {payload["spec"]}: {current} → {target} (back: {reason})']


def cmd_task_done(args):
    """Set `Status: done` once every check of the task is ticked. Runs no test: the agent saw red, then green, on the
    unit command, and the full suite runs once at verify."""
    spec = spec_arg(args)
    tasks, problems = spec.tasks
    task = next((t for t in tasks or [] if t['id'] == args.task), None)
    if task is None:
        raise UsageError(f'{args.task} is not a task in {spec.label("tasks.md")}')
    open_criteria = [fail(f'{spec.label("tasks.md")}:{c["line"]}: {task["id"]} acceptance criterion not ticked: '
                          f'{c["text"][:80]}') for c in task.get('criteria', []) if not c['done']]
    if open_criteria:  # the implementer ticks each criterion once a test shows it; done means all of them
        return finding_result(open_criteria, {'spec': spec.repo.rel(spec.dir), 'task': task['id'], 'ticked': False})
    done = {t['id'] for t in tasks if t['done']}
    findings = [warn(f'{task["id"]} depends on open {d}') for d in task['depends'] if d not in done]
    payload = {'spec': spec.repo.rel(spec.dir), 'task': task['id'], 'ticked': False}
    with spec_lock(spec.dir):
        if not _tick(spec.dir / 'tasks.md', task['id']):
            findings.append(fail(f'{task["id"]} is no longer in {spec.label("tasks.md")}; nothing ticked'))
            return finding_result(findings, payload)
    payload.update(ticked=True)
    return finding_result(findings + [('OK', f'{task["id"]} done')], payload)


def _tick(plan, task_id):
    """Set the task's `Status:` to done."""
    text, newline = read_for_edit(plan)
    tasks, _ = parse_tasks(text, plan.name)
    task = next((t for t in tasks if t['id'] == task_id), None)
    if task is None:
        return False
    lines = text.split('\n')
    if task['status_line']:
        line = lines[task['status_line'] - 1]
        lines[task['status_line'] - 1] = line[:len(line) - len(line.lstrip())] + 'Status: done'
    else:
        lines.insert(task['line'], 'Status: done')
    write_atomic(plan, '\n'.join(lines), newline)
    return True


def cmd_approve(args):
    """Record who approved the spec (or, with --plan, the plan) in the README. A person's act: hooks/integrate-gate.py
    refuses it to the model unless the user typed it or the request delegated the decisions."""
    spec = spec_arg(args)
    name = 'plan.md' if args.plan else 'spec.md'
    if not (spec.dir / name).is_file():
        raise UsageError(f'{spec.label(name)} does not exist: nothing to approve')
    by = args.by
    if not by:
        user = spec.repo.git('config', 'user.name')
        by = user.stdout.strip() if user is not None and user.returncode == 0 else ''
    by = ' '.join(str(by or '').split())
    if not by:
        raise UsageError('pass --by "<name>" (git user.name is not set)')
    field = 'plan_approved_by' if args.plan else 'approved_by'
    stamp = f'{by} (delegated in request)' if args.delegated else f'{by} ({today()})'
    with spec_lock(spec.dir):
        set_frontmatter(spec.dir / 'README.md', {field: stamp})
    return 0, {'spec': spec.repo.rel(spec.dir), field: stamp}, [f'OK {field}: {stamp}']


def _claims(spec, config):
    """What CI cannot check and a person should read: who is said to have approved, the review verdict, every waiver."""
    lines = [f'approved_by: {spec.meta.get("approved_by") or "(not set)"}; '
             f'plan_approved_by: {spec.meta.get("plan_approved_by") or "(not set)"}']
    review = spec.review[0]
    if review:
        lines.append(f'review verdict: {review["verdict"] or "(none)"}')
    return lines + _waivers(config)


CI_GATE = {'specified': 'specified', 'planned': 'planned', 'executing': 'planned', 'verified': 'verified',
           'integrated': 'verified', 'learned': 'verified'}  # `integrated` itself waits for this check's result


def cmd_ci(args):
    """Recompute the evidence on the checked-out head with the config of the base ref. Reads nothing from a log and
    writes nothing to a spec folder."""
    root = repo_arg(args)
    base = _ci_base(args)
    repo = Repo(root, base=base)
    trusted = repo.trusted_ref
    if trusted is None:
        what = f'--base {base} is not a commit in this checkout' if base else 'no base ref found'
        raise UsageError(f'{what}: fetch the base branch with its history (actions/checkout fetch-depth: 0, or '
                         '`git fetch origin <branch>`) and pass --base origin/<branch>')
    branch = args.branch or os.environ.get('GITHUB_HEAD_REF') or os.environ.get('BITBUCKET_BRANCH') or repo.branch()
    head = repo.git('rev-parse', 'HEAD')
    head = head.stdout.strip()[:12] if head is not None and head.returncode == 0 else '?'
    specs = [spec for spec in (Spec(folder, repo) for folder in repo.spec_dirs())
             if branch and spec.meta.get('branch') == branch]
    findings, rows = [], []
    if repo.code_dirty:
        findings.append(fail('the checkout has uncommitted code: this check judges a commit'))
    for spec in specs or [Unbound(repo)]:
        bound = isinstance(spec, Spec)
        name = repo.rel(spec.dir) if bound else f'(no spec bound to {branch or "this checkout"})'
        config = spec.config if bound else load_config(repo, [root])
        row = {'name': name, 'stage': spec.stage if bound else '-', 'config': None, 'claims': []}
        rows.append(row)
        if bound and spec.stage not in STAGES:
            findings.append(fail(f'{name}: {stage_problem(spec.stage)}'))
            continue
        if config is None:
            findings.append(fail(NO_CONFIG.format(name=CONFIG_NAME)))
            continue
        findings += config['findings']
        if failed(config['findings']):
            continue
        row.update(config=f'`{config["cmd"]}` ({config["label"]}, {config["source"]})',
                   claims=_claims(spec, config) if bound else _waivers(config))
        proof, _ = run_verification(spec, config, args.timeout)
        findings += proof
        if not bound:
            findings.append(('OK', f'no spec is bound to {branch or "this checkout"}: only the pinned suite was run'))
            continue
        if args.require != 'none' and STAGES.index(spec.stage) < STAGES.index(args.require):
            findings.append(fail(f'{name}: the spec is at {spec.stage}; this check needs it at {args.require} '
                                 '(finish the stages, commit the spec folder and push)'))
        findings += _check(spec, CI_GATE[spec.stage]) if spec.stage in CI_GATE else []
    findings = unique(findings)
    summary = _ci_summary(head, branch, trusted, rows, findings)
    target = args.summary or os.environ.get('GITHUB_STEP_SUMMARY')
    if target:
        try:
            with open(target, 'a', encoding='utf-8') as handle:
                handle.write('\n'.join(summary) + '\n')
        except OSError:
            pass
    return finding_result(findings, {'base': trusted, 'branch': branch, 'head': head,
                                     'specs': [row['name'] for row in rows], 'summary': summary})


CONFIG_SKELETON = {'schema': SCHEMA, 'verify': {'cmd': '', 'junit': ''}}


# `config init --stack`: a starting point per stack, never a verdict. Each pins one command that runs lint, tests with a
# JUnit report, a secrets scan and mutation testing, names those tools as guardrails, and lists what to install. An
# explicit flag beats the preset. Edit the result: scope mutation testing to what the team can afford to run.
STACKS = {
    'java': {'cmd': './gradlew spotlessCheck test pitest && gitleaks dir .', 'unit': './gradlew test',
             'junit': 'build/test-results/**/*.xml', 'lint': 'spotlessCheck', 'secrets': 'gitleaks', 'mutation': 'pitest',
             'needs': 'Gradle plugins spotless and info.solidsoft.pitest; gitleaks'},
    'node': {'cmd': 'npx eslint . && npx vitest run --reporter=junit --outputFile=reports/junit.xml && gitleaks dir . '
                    '&& npx stryker run', 'unit': 'npx vitest run', 'junit': 'reports/junit.xml', 'lint': 'eslint',
             'secrets': 'gitleaks', 'mutation': 'stryker',
             'needs': 'eslint, vitest (with jest: jest-junit), @stryker-mutator/core; gitleaks (Next.js and plain Node)'},
    'go': {'cmd': 'golangci-lint run && gotestsum --junitfile reports/junit.xml ./... && gitleaks dir . '
                  '&& go-mutesting ./...', 'unit': 'go test ./...', 'junit': 'reports/junit.xml', 'lint': 'golangci-lint',
           'secrets': 'gitleaks', 'mutation': 'go-mutesting',
           'needs': 'golangci-lint, gotestsum, go-mutesting; gitleaks'},
    'rust': {'cmd': 'cargo clippy --all-targets -- -D warnings && cargo nextest run --profile ci && gitleaks dir . '
                    '&& cargo mutants', 'unit': 'cargo nextest run', 'junit': 'target/nextest/ci/junit.xml',
             'lint': 'clippy', 'secrets': 'gitleaks', 'mutation': 'cargo mutants',
             'needs': 'cargo-nextest with a `ci` profile that writes junit.xml (.config/nextest.toml), cargo-mutants; gitleaks'},
    'php': {'cmd': 'vendor/bin/phpstan analyse && vendor/bin/phpunit --log-junit reports/junit.xml && gitleaks dir . '
                   '&& vendor/bin/infection', 'unit': 'vendor/bin/phpunit', 'junit': 'reports/junit.xml',
            'lint': 'phpstan', 'secrets': 'gitleaks', 'mutation': 'infection',
            'needs': 'phpstan, phpunit, infection/infection (composer require --dev); gitleaks'},
    'python': {'cmd': 'ruff check . && pytest --junitxml=reports/junit.xml && gitleaks dir . && mutmut run',
               'unit': 'pytest', 'junit': 'reports/junit.xml', 'lint': 'ruff', 'secrets': 'gitleaks',
               'mutation': 'mutmut', 'needs': 'ruff, pytest, mutmut; gitleaks'},
}


def cmd_config(args):
    """init: write the repository config (never overwrites)."""
    root = repo_arg(args)
    preset = STACKS[args.stack] if args.stack else {}
    for name in ('cmd', 'junit', 'unit', *GUARDRAILS):
        if getattr(args, name) is None and name in preset:
            setattr(args, name, preset[name])
    folder = (root / args.dir).resolve() if args.dir else root
    path = folder / CONFIG_NAME
    if path.exists():
        raise UsageError(f'{path} already exists: edit it (in its own change, read by a person)')
    if not args.cmd or not args.junit:
        raise UsageError('config init needs --cmd "<full test suite>" and --junit "<report glob>" '
                         '(or --junit "none — <reason>")')
    data = json.loads(json.dumps(CONFIG_SKELETON))
    data['verify'].update(cmd=args.cmd, junit=args.junit)
    if args.unit:
        data['verify']['unit'] = args.unit
    guardrails = {name: getattr(args, name) for name in GUARDRAILS if getattr(args, name) is not None}
    if guardrails:
        data['verify']['guardrails'] = guardrails
    text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    _, findings = parse_config(text, CONFIG_NAME)
    if failed(findings):
        raise UsageError('; '.join(m for level, m in findings if level == 'FAIL'))
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    rel = Repo(root).rel(path)
    absent = [name for name in GUARDRAILS if name not in guardrails]
    notes = [f'WARN guardrails not declared: {", ".join(absent)} (--lint, --secrets, --mutation: a tool the command '
             'runs, or "none — <reason>")'] if absent else []
    if preset:
        notes.insert(0, f'NOTE stack {args.stack} is a starting point: install {preset["needs"]}; edit the command '
                        '(scope mutation testing to what you can afford) before merging it.')
    return 0, {'path': rel, 'config': data}, [
        f'OK wrote {rel}', *notes, 'Keep the JUnit reports and build output git-ignored, protect this file '
        '(CODEOWNERS), and merge it to the default branch: until then the gates run in onboarding mode.']


README_SKELETON = """---
status: proposed
key: {key}
branch:
security: required
approved_by:
plan_approved_by:
updated: {today}
---
# {slug}

Spec: `spec.md`. Plan: `plan.md`, tasks: `tasks.md`. Handoff for a fresh session: `PROGRESS.md`.
"""
SPEC_SKELETON = """# SPEC: {slug}

<!-- Template: skills/specify/SKILL.md. Criterion n is requirement {key}-n; tests reference it as {key}-n.
     One to three pages. No technology choices, file paths or code except what an interface fixes. -->

## Goal
<!-- 1-2 sentences: what we build and why. -->

## Context
<!-- Short bullets about the existing system. Every assumption: `Assumption: <it> (source: <where> | no source)`. -->

## Constraints
<!-- What must not break. A trust boundary adds `### Security`: assets, threats, numbered controls. -->

## Acceptance Criteria
<!-- - [ ] {key}-1: <independently testable; name the test or check that proves it> (Verify: check — <command>)
     Risky change (money, data, security, external integration): add failure-mode, concurrency, observability, rollback. -->

## Non-Goals
<!-- What is explicitly out of scope. -->
"""
PLAN_SKELETON = """# PLAN: {slug}

<!-- Written from spec.md and the code; approved with `aidlc approve {slug} --plan`. No implementation code. -->

## Approach
<!-- How, in a few lines. -->

## Trade-offs
<!-- Each real alternative and why not. -->

## Files Affected
<!-- Paths, new or changed. -->

## Sequencing
<!-- What first, and why. -->
"""
TASKS_SKELETON = """# Tasks — {slug}

<!--
## T1: <one verb, one outcome>
Blocked by: none
Covers: {key}-1..{key}-3
Status: ready-for-agent        (aidlc task-done sets: done)
- [ ] <done check: an objective result>
Test: <a test or command>      (the unit command for red and green)
Files: <glob>, <glob>          (optional: what the task touches; the gate warns past 3 files across layers)
-->
"""
PROGRESS_SKELETON = """# Progress — {slug}

A fresh session resumes from this file and the spec folder, not from the conversation.

## Decided

## Surprises

## Done

## Next
"""


def cmd_init(args):
    if not KEY.match(args.key):
        raise UsageError(f'--key {args.key!r} must be 2-6 capital letters')
    root = repo_arg(args)
    ref = args.spec
    target = pathlib.Path(ref).resolve() if ('/' in ref or os.sep in ref) else root / 'docs' / 'specs' / ref
    if not SLUG.match(target.name):
        raise UsageError(f'{target.name!r} is not a kebab-case slug')
    if (target / 'README.md').exists():
        raise UsageError(f'{target} already has a README.md')
    repo = Repo(repo_root(target))
    for other in repo.spec_dirs():
        if Spec(other, repo).meta.get('key') == args.key:
            raise UsageError(f'key {args.key} is already used by {repo.rel(other)}')
    target.mkdir(parents=True, exist_ok=True)
    values = {'key': args.key, 'slug': target.name, 'today': today()}
    written = []
    for name, skeleton in (('README.md', README_SKELETON), ('spec.md', SPEC_SKELETON),
                           ('plan.md', PLAN_SKELETON), ('tasks.md', TASKS_SKELETON), ('PROGRESS.md', PROGRESS_SKELETON)):
        if not (target / name).exists():
            (target / name).write_text(skeleton.format(**values), encoding='utf-8')
            written.append(name)
    rel = repo.rel(target)
    lines = [f'OK created {rel}: {", ".join(written)}']
    if not any((repo.root / RULES_DIR).glob('*.md')):
        lines.append(f'WARN no project rules in {RULES_DIR}/: run `aidlc rules init`, then write the conventions '
                     'the reviewer must hold the code to')
    else:
        stale = stale_plugin_rules(repo.root)
        if stale:
            lines.append(f'WARN the plugin\'s rules in {RULES_DIR}/ are missing or out of date ({", ".join(stale)}): run '
                         '`aidlc rules sync`')
    return 0, {'path': rel, 'files': written}, lines


RULES_DIR = '.claude/rules'  # Claude Code loads every *.md here into each session; the stage skills and the reviewer read it too
RULE_SKELETONS = {
    'conventions.md': '''# Conventions

<!-- One rule = one small lesson, not a ban: what to do, why, and what to do instead. A flat "do not X" is often
     ignored; the reason and the alternative are what the model can apply to a case you did not list.
     Example:
     - Money is `BigDecimal` with an explicit scale. Why: a `double` rounded a refund by one cent in 2024.
       Instead of `double`, use `Money.of(amount, currency)`.
     Add `paths:` frontmatter (a list of globs) to load a rule only for those files. -->
''',
    'incidents.md': '''# Past incidents

<!-- One line each: what broke, and what the reviewer should flag so it does not break again.
     Example: Refund retried after a timeout paid twice -> flag any money call without an idempotency key. -->
''',
    'do-not-review.md': '''# Do not review

<!-- Paths the reviewer skips: generated code, vendored code, snapshots. One glob per line.
     Example: build/**, src/generated/**, **/*.snap -->
''',
}


PLUGIN_RULES = HERE.parent / 'rules'  # the plugin's own rules; a plugin has no rules component, so a project gets copies
RULE_PREFIX = 'aegisops-'  # the copies carry it, so `rules sync` never touches a file the team wrote


def _plugin_version():
    try:
        return json.loads((HERE.parent / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8')).get('version', '?')
    except (OSError, ValueError):
        return '?'


def _plugin_rule_copies():
    """{file name in .claude/rules/: text}: each rule of the plugin, with a line saying where it comes from."""
    copies = {}
    for path in sorted(PLUGIN_RULES.glob('*.md')):
        title, _, body = path.read_text(encoding='utf-8').partition('\n')
        note = (f'<!-- AegisOps-Harness {_plugin_version()}: a copy of the plugin\'s rule, refreshed by `aidlc rules sync`; '
                'write your own rules in other files. -->')
        copies[RULE_PREFIX + path.name] = f'{title}\n{note}\n{body}'
    return copies


def stale_plugin_rules(root):
    """Names of the plugin's rule copies that a project lacks or that differ from the plugin's current text."""
    folder = root / RULES_DIR
    stale = []
    for name, text in _plugin_rule_copies().items():
        try:
            if (folder / name).read_text(encoding='utf-8') != text:
                stale.append(name)
        except (OSError, ValueError):  # missing, unreadable or not UTF-8: it is not the plugin's text
            stale.append(name)
    return stale


def cmd_rules(args):
    """`rules init`: the skeleton of the project's own rules plus a copy of each plugin rule, in .claude/rules/ (Claude Code's
    own folder, loaded into every session); never overwrites a file that exists. `rules sync`: refresh the plugin's copies
    (the `aegisops-` files) to the plugin's current text; the team's own files are not touched."""
    root = repo_arg(args)
    folder = root / RULES_DIR
    folder.mkdir(parents=True, exist_ok=True)
    written, updated = [], []
    if args.action == 'init':
        for name, text in RULE_SKELETONS.items():
            if not (folder / name).exists():
                (folder / name).write_text(text, encoding='utf-8')
                written.append(name)
    for name, text in _plugin_rule_copies().items():
        target = folder / name
        if not target.exists():
            target.write_text(text, encoding='utf-8')
            (written if args.action == 'init' else updated).append(name)
        elif args.action == 'sync':
            try:
                current = target.read_text(encoding='utf-8')
            except (OSError, ValueError):
                current = None
            if current != text:
                try:
                    target.write_text(text, encoding='utf-8')
                except OSError as err:
                    raise UsageError(f'cannot write {RULES_DIR}/{name}: {err.strerror or err}') from err
                updated.append(name)
    lines = [f'OK wrote {RULES_DIR}/: {", ".join(written)}' if written else f'OK {RULES_DIR}/ has every file: nothing written']
    if updated:
        lines.append(f'OK refreshed from the plugin: {", ".join(updated)}')
    lines.append('Commit the folder. Claude Code loads it into every session; `specify`, `plan`, `execute` and the reviewer '
                 'hold the work to it. Your own rules go in `conventions.md` and `incidents.md`; `aidlc rules sync` refreshes '
                 f'the `{RULE_PREFIX}` files after a plugin update.')
    return 0, {'path': RULES_DIR, 'files': written, 'updated': updated}, lines


__all__ = [name for name in dir() if not name.startswith('__')]  # private names too: the layers above use them
