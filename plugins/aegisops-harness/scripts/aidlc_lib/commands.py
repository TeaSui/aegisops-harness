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
        findings = findings or (spec.missing(spec.tasks_name) if tasks is None
                                else plan_findings([], None, spec.label(spec.tasks_name)))
        return finding_result(findings, {'spec': spec.repo.rel(spec.dir), 'batches': []})
    groups = batches(tasks)
    lines = [f'batch {i}: ' + ', '.join(f'{t["id"]} ({t["owner"] or "no owner"}: {", ".join(t["files"]) or "files not declared, runs alone"})' for t in g)
             for i, g in enumerate(groups, 1)]
    if not groups:
        lines = ['all tasks are done'] if all(t['done'] for t in tasks) else ['no task is ready (open dependencies)']
    return 0, {'spec': spec.repo.rel(spec.dir), 'batches': groups}, lines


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


def _git_dir(repo):
    result = repo.git('rev-parse', '--absolute-git-dir') if repo.is_git else None
    if result is None or result.returncode != 0 or not result.stdout.strip():
        return None
    return pathlib.Path(result.stdout.strip())


def production_changes(repo, base):
    """[(status, path)] of the production source that differs between commit `base` and HEAD: A added, M modified,
    D deleted (a rename is a D and an A). Production source is code that is not a test (the TDD gate's rule)."""
    listing = repo._z('diff', '--name-status', '--no-renames', '-z', base, 'HEAD') or []
    return [(status[:1], path) for status, path in zip(listing[0::2], listing[1::2]) if _tdd.is_prod_code(path)]


class RevertRefused(Exception):
    """The revert check would touch work it cannot get back; nothing was changed."""


def _unsafe(repo, changes):
    """Why the revert check must not rewrite these files, or None: uncommitted work in them (docs/ and names such as license_*.py
    are not code to `code_dirty`, so it cannot see it), or a symbolic link."""
    paths = [path for _, path in changes]
    result = repo.git('status', '--porcelain', '--untracked-files=all', '--', *paths)
    if result is None or result.returncode != 0:
        return 'git status failed, so it is not known that these files are clean'
    dirty = [line[3:] for line in result.stdout.splitlines()]
    if dirty:
        return (f'uncommitted changes in {", ".join(dirty[:5])}: the revert check rewrites {"them" if len(dirty) > 1 else "it"}; '
                'commit or stash them first')
    for path in paths:
        probe = repo.root / path
        while probe != repo.root and probe != probe.parent:
            if probe.is_symlink():
                return f'{path} is, or sits behind, a symbolic link: the revert check does not write through links'
            probe = probe.parent
    return None


def _put_back(repo, changes):
    """Give the files a revert check rewrote the content HEAD holds. False when git could not restore them."""
    inside = [(status, path) for status, path in changes
              if repo.root in (repo.root / path).resolve().parents]  # never follow a path out of the repository
    for status, path in inside:  # first: on a case-insensitive filesystem a deleted `Foo.py` and an added `foo.py`
        if status == 'D':        # are one file, and unlinking it after the checkout would delete what was restored
            try:
                (repo.root / path).unlink()
            except OSError:
                pass
    at_head = [path for status, path in inside if status != 'D']
    restored = True
    if at_head:
        result = repo.git('checkout', 'HEAD', '--', *at_head)
        restored = result is not None and result.returncode == 0
    return restored


def heal_revert(root):
    """Finish the restore of a revert check that was killed mid-run; a note for the user, or None."""
    repo = Repo(root)
    folder = _git_dir(repo)
    marker = folder / REVERT_MARKER if folder else None
    if marker is None or not marker.is_file():
        return None
    try:
        data = json.loads(marker.read_text())
        changes = [(str(status), str(path)) for status, path in data['changes']]
        head = data.get('head')
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        changes, head = [], None
    now = repo.git('rev-parse', 'HEAD')
    now = now.stdout.strip() if now is not None and now.returncode == 0 else None
    if head and now != head:  # the work was moved on since: HEAD is no longer what the check was restoring to
        try:
            marker.unlink()
        except OSError:
            pass
        return ('aidlc: an interrupted revert check was found, but HEAD is not the commit it ran on: the files were '
                'not touched. Run `git status` and compare src with the branch before trusting the tree')
    if not _put_back(repo, changes):
        return ('aidlc: an interrupted revert check left production files at their base version and they could not be '
                'restored from HEAD (the marker is kept): run `git status`, then `git checkout HEAD -- <file>`')
    try:
        marker.unlink()
    except OSError:
        pass
    return (f'aidlc: an interrupted revert check had left {len(changes)} production file(s) at their base version; '
            'restored from HEAD')


def revert_check(spec, config, timeout):
    """Does any test depend on the production change? Put the production source of this branch back to the merge base
    with the trusted ref, run the pinned command (it must fail), restore HEAD. findings, nothing is written.
    The caller made sure the code is committed, so HEAD is the way back."""
    repo = Repo(spec.repo.root, base=spec.repo.base)
    before = repo.code_changes()

    def skipped(reason):
        return [warn(f'revert check skipped: {reason}')]

    trusted = repo.trusted_ref
    if not trusted:
        return skipped('no default branch to compare this branch with')
    merge = repo.git('merge-base', 'HEAD', trusted)
    base = merge.stdout.strip() if merge is not None and merge.returncode == 0 else ''
    if not base:
        return skipped(f'no merge base with {trusted} (a shallow clone? fetch the history)')
    changes = production_changes(repo, base)
    if not changes:
        return skipped(f'no production source changed since {trusted}')
    problem = _unsafe(repo, changes)
    if problem:
        raise RevertRefused(problem)
    folder = _git_dir(repo)
    marker = folder / REVERT_MARKER if folder else None
    head = repo.git('rev-parse', 'HEAD')
    head = head.stdout.strip() if head is not None and head.returncode == 0 else None
    if marker is not None:
        marker.write_text(json.dumps({'head': head, 'changes': changes}))
    started, junit, restored = time.time(), None, True
    previous = {}

    def terminate(signum, frame):
        raise SystemExit(128 + signum)  # the `finally` below puts the tree back

    try:
        for name in ('SIGTERM', 'SIGHUP'):
            if hasattr(signal, name):
                previous[getattr(signal, name)] = signal.signal(getattr(signal, name), terminate)
    except ValueError:  # not the main thread: no handler, the next command heals
        previous = {}
    try:
        for status, path in changes:  # added files go first (see _put_back): a case-only rename is a D and an A
            if status == 'A':
                try:
                    (repo.root / path).unlink()
                except OSError:
                    pass
        for status, path in changes:
            if status == 'A':
                continue
            data = repo.show(base, path)
            if data is None:
                raise OSError(f'cannot read {path} at {base[:12]}')
            target = repo.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        # No bytecode: a same-size edit within one second would leave a stale __pycache__ that outlives the restore.
        _clear_reports(config)
        code, _ = run_command(config['cmd'], config['dir'], timeout, env={'PYTHONDONTWRITEBYTECODE': '1'})
        if config['junit']:
            junit, _ = _junit_results(config['junit'], started, spec, repo, config['dir'])
    finally:
        restored = _put_back(repo, changes)
        if marker is not None and restored:
            try:
                marker.unlink()
            except OSError:
                pass
        for number, handler in previous.items():
            signal.signal(number, handler)
    usable = isinstance(junit, dict) and not junit.get('unreadable') and junit.get('cases')
    tested = _tested(spec)
    still = sorted(set(junit['req_pass']) & set(tested)) if usable else []
    findings = []
    if not restored or Repo(repo.root).code_changes() != before:
        findings.append(fail('the revert check could not restore the tree: run `git status`, then restore the '
                             'production files with `git checkout HEAD -- <file>` (the next aidlc command also tries)'))
    level, message = _revert_verdict(code, junit if usable else None, still, tested)
    findings.append((level, f'revert check ({len(changes)} production file(s) put back to {trusted}): {message}'))
    if level != 'FAIL' and still:
        findings.append(warn(f'{", ".join(still)}: the tests that name these criteria pass without the production change '
                             '(existing behaviour, or tests that prove nothing)'))
    return findings


def pinned_config(spec, args):
    """The usable config of a spec, or raise UsageError; (None, result) when the config itself has failures."""
    config = spec.config
    if config is None:
        raise UsageError(NO_CONFIG.format(name=CONFIG_NAME))
    if failed(config['findings']):
        return None, finding_result(config['findings'], {'spec': spec.repo.rel(spec.dir), 'command_exit': None})
    source = f'{config["label"]} on {config["ref"]}' if config['source'] == 'base' else config['label']
    given = getattr(args, 'cmd', None)
    if given is not None and not same_command(given, config['cmd']):
        raise UsageError(f'the verify command is pinned by {source}: {config["cmd"]!r}. Run `aidlc verify '
                         f'{args.spec}` without --cmd; another command is not gate evidence (change the pin in its '
                         'own change, read by a person)')
    given = getattr(args, 'junit', None)
    if given is not None and given != config['junit']:
        raise UsageError(f'the JUnit reports are pinned by {source}: {config["junit"] or "waived"}. Run `aidlc verify '
                         f'{args.spec}` without --junit')
    return config, None


def _ci_base(args):
    if args.base:
        return args.base
    for name in ('GITHUB_BASE_REF', 'BITBUCKET_PR_DESTINATION_BRANCH'):
        if os.environ.get(name):
            return 'origin/' + os.environ[name]
    return None


def _waivers(config):
    lines = []
    if config['source'] == 'onboarding':
        lines.append(f'ONBOARDING: the verify command comes from this change ({config["label"]} is not on '
                     f'{config["ref"] or "the default branch"} yet): read that file before approving')
    if config.get('junit_waiver'):
        lines.append(f'JUnit is waived ({config["junit_waiver"]}): criteria are traced by a text search, not by a test '
                     'that ran')
    if config.get('ci_waiver'):
        lines.append(f'CI is waived ({config["ci_waiver"]})')
    return lines


def _ci_summary(head, branch, trusted, rows, findings, reverted=False):
    bound = any(row['stage'] != '-' for row in rows)
    ran = (('The suite and the revert check were run' if reverted else 'The suite was run') +
           ' by this job; nothing was taken from a stored log.' if bound else
           'No spec is bound to this branch. Only the pinned suite was run by this job (no revert check, no stage '
           'required); nothing was taken from a stored log.')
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


def run_verification(spec, config, timeout, in_ci=False):
    """The proof, computed now: the revert check (red without the production change), then the pinned suite, then
    every `Verify: test` criterion must have a passing test in the JUnit reports. (findings, payload)."""
    notes = [f for f in config['findings'] if f[0] == 'WARN']
    blank = {'spec': spec.repo.rel(spec.dir), 'command_exit': None}
    if config['revert_check'] and not (in_ci and spec.repo.code_dirty):  # red first: reports end on the real code
        if spec.repo.code_dirty:
            return notes + [fail('commit the code first: the revert check puts production files back to their base '
                                 'version and restores them from HEAD, so nothing uncommitted may be in its way')], blank
        try:
            findings = revert_check(spec, config, timeout)
        except RevertRefused as refused:
            return notes + [fail(str(refused))], blank
        notes += findings
        if in_ci and any('no merge base' in m for _, m in findings):
            notes.append(fail('no merge base with the base ref (a shallow checkout): the revert check cannot run, so '
                              'this job cannot vouch for the tests; fetch the history (actions/checkout fetch-depth: 0)'))
        if failed(notes):
            return notes, blank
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
    """Run the proof now (pinned suite, JUnit per story; the revert check when enabled) and print it. Writes nothing."""
    spec = spec_arg(args)
    config, refused = pinned_config(spec, args)
    if refused:
        return refused
    findings, payload = run_verification(spec, config, args.timeout)
    ok = [('OK', f'verify: the pinned command exited {payload["command_exit"]}')] if not failed(findings) else []
    return finding_result(findings + ok, payload)


def cmd_status(args):
    root = repo_arg(args)
    items = status(root, fast=args.fast)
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
    if args.back:
        return _move_back(spec, current, target, args.reason, payload)
    if target == 'abandoned' and not args.reason:
        raise UsageError('abandoned needs --reason')
    if target in ('abandoned', 'superseded'):
        if current not in ACTIVE:
            raise UsageError(f'{target} applies to an active spec; this one is {current}')
        findings = [] if target == 'abandoned' or spec.meta.get('superseded_by') else [
            fail(f'{spec.label("README.md")}: superseded needs superseded_by: <slug>')]
    else:
        expected = STAGES[STAGES.index(target) - 1] if target in STAGES[1:] else None
        if expected != current:
            raise UsageError(f'{current} cannot advance to {target} (next: {next_stage(current) or "none"}; '
                             'use --back --reason to move backwards)')
        findings = [] if spec.key else [fail(f'{spec.label("README.md")}: no valid key: — add "key: <2-6 capitals>" '
                                             '(unique per repository) before advancing')]
        findings += _check(spec, target)
        if target == 'verified' and not failed(findings):  # stateless: the suite runs now, nothing stored is trusted
            config, refused = pinned_config(spec, args)
            if refused:
                return refused
            proof, payload_run = run_verification(spec, config, args.timeout)
            findings = [f for f in findings if f[0] != 'OK'] + proof
            payload['command_exit'] = payload_run['command_exit']
    if failed(findings):
        return finding_result(findings, payload)
    updates = {'status': target, 'updated': today()}
    if target == 'building':
        updates['branch'] = spec.repo.branch()
    set_frontmatter(spec.dir / 'README.md', updates)
    payload.update(advanced=True)
    return finding_result(findings + [('OK', f'{payload["spec"]}: {current} → {target}')], payload)


def _move_back(spec, current, target, reason, payload):
    if not reason:
        raise UsageError('--back needs --reason')
    if current not in STAGES or target not in STAGES or STAGES.index(target) >= STAGES.index(current):
        raise UsageError(f'--back moves to an earlier stage than {current}')
    updates = {'status': target, 'updated': today()}
    if STAGES.index(target) <= STAGES.index('accepted'):
        updates['plan_approved_by'] = ''  # the plan is reworked: it needs its own approval again
    if target == 'proposed':
        updates['approved_by'] = ''  # a spec sent back to proposed needs a fresh approval
    set_frontmatter(spec.dir / 'README.md', updates)
    payload.update(advanced=True, reason=reason)
    return 0, payload, [f'OK {payload["spec"]}: {current} → {target} (back: {reason})']


def cmd_task_done(args):
    """Set `Status: done` once every check is ticked. No test runs (the agent saw red, then green, on the unit
    command); --run runs the task's `Test:` (or --cmd) first and refuses done when it fails."""
    if args.cmd and not args.run:
        raise UsageError('--cmd needs --run: task-done runs no test unless asked')
    spec = spec_arg(args)
    tasks, problems = spec.tasks
    task = next((t for t in tasks or [] if t['id'] == args.task), None)
    if task is None:
        raise UsageError(f'{args.task} is not a task in {spec.label(spec.tasks_name)}')
    open_criteria = [fail(f'{spec.label(spec.tasks_name)}:{c["line"]}: {task["id"]} acceptance criterion not ticked: '
                          f'{c["text"][:80]}') for c in task.get('criteria', []) if not c['done']]
    if open_criteria:  # the implementer ticks each criterion once a test shows it; done means all of them
        return finding_result(open_criteria, {'spec': spec.repo.rel(spec.dir), 'task': task['id'],
                                              'command_exit': None, 'ticked': False, 'output_tail': ''})
    done = {t['id'] for t in tasks if t['done']}
    findings = [warn(f'{task["id"]} depends on open {d}') for d in task['depends'] if d not in done]
    code, tail = None, ''
    if args.run:
        cmd = args.cmd or task['test']
        if not cmd:
            raise UsageError(f'{args.task} has no "test:" field; pass --cmd')
        code, tail = run_command(cmd, spec.repo.root, args.timeout)
    payload = {'spec': spec.repo.rel(spec.dir), 'task': task['id'], 'command_exit': code, 'ticked': False,
               'output_tail': tail}
    if code:
        findings.append(fail(f'{task["id"]}: command exited {code}; {spec.tasks_name} unchanged\n{tail}'))
        return finding_result(findings, payload)
    with spec_lock(spec.dir):  # the plan may have changed while the command ran: re-read, tick by ID
        if not _tick(spec.dir / spec.tasks_name, task['id']):
            findings.append(fail(f'{task["id"]} is no longer in {spec.label(spec.tasks_name)}; nothing ticked'))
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
    """Record who approved the spec (or, with --plan, the plan) in the README. A person's act: hooks/ship-gate.py
    refuses it to the model unless the user typed it or the request delegated the decisions."""
    spec = spec_arg(args)
    name = 'plan.md' if args.plan else 'spec.md'
    inflight = args.plan and spec.tasks_name == 'tickets.md'  # a spec on 8.0.0's tickets.md has no plan.md
    if not (spec.dir / name).is_file() and not inflight:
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


CI_GATE = {'accepted': 'accepted', 'planned': 'planned', 'building': 'planned', 'verified': 'verified',
           'reviewed': 'reviewed', 'shipped': 'reviewed'}  # `shipped` itself waits for this check's result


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
             if branch and spec.meta.get('branch') == branch and spec.stage in ACTIVE]
    findings, rows, reverted = [], [], False
    if repo.code_dirty:
        findings.append(fail('the checkout has uncommitted code: this check judges a commit'))
    for spec in specs or [Unbound(repo)]:
        bound = isinstance(spec, Spec)
        name = repo.rel(spec.dir) if bound else f'(no spec bound to {branch or "this checkout"})'
        config = spec.config if bound else load_config(repo, [root])
        row = {'name': name, 'stage': spec.stage if bound else '-', 'config': None, 'claims': []}
        rows.append(row)
        if config is None:
            findings.append(fail(NO_CONFIG.format(name=CONFIG_NAME)))
            continue
        findings += config['findings']
        if failed(config['findings']):
            continue
        row.update(config=f'`{config["cmd"]}` ({config["label"]}, {config["source"]})',
                   claims=_claims(spec, config) if bound else _waivers(config))
        if bound:
            reverted = reverted or config['revert_check']
            proof, _ = run_verification(spec, config, args.timeout, in_ci=True)
        else:
            config = dict(config, revert_check=False)
            proof, _ = run_verification(spec, config, args.timeout, in_ci=True)
        findings += proof
        if not bound:
            findings.append(('OK', f'no spec is bound to {branch or "this checkout"}: only the pinned suite was run'))
            continue
        if args.require != 'none' and STAGES.index(spec.stage) < STAGES.index(args.require):
            findings.append(fail(f'{name}: the spec is at {spec.stage}; this check needs it at {args.require} '
                                 '(finish the stages, commit the spec folder and push)'))
        findings += _check(spec, CI_GATE[spec.stage]) if spec.stage in CI_GATE else []
    findings = unique(findings)
    summary = _ci_summary(head, branch, trusted, rows, findings, reverted)
    target = args.summary or os.environ.get('GITHUB_STEP_SUMMARY')
    if target:
        try:
            with open(target, 'a', encoding='utf-8') as handle:
                handle.write('\n'.join(summary) + '\n')
        except OSError:
            pass
    return finding_result(findings, {'base': trusted, 'branch': branch, 'head': head,
                                     'specs': [row['name'] for row in rows], 'summary': summary})


CONFIG_SKELETON = {'schema': SCHEMA, 'verify': {'cmd': '', 'junit': '', 'revert_check': False}}


def cmd_config(args):
    """init: write the repository config (never overwrites). show: the config the gates use here, and where from."""
    root = repo_arg(args)
    folder = (root / args.dir).resolve() if args.dir else root
    path = folder / CONFIG_NAME
    if args.action == 'init':
        if path.exists():
            raise UsageError(f'{path} already exists: edit it (in its own change, read by a person)')
        if not args.cmd or not args.junit:
            raise UsageError('config init needs --cmd "<full test suite>" and --junit "<report glob>" '
                             '(or --junit "none — <reason>")')
        data = json.loads(json.dumps(CONFIG_SKELETON))
        data['verify'].update(cmd=args.cmd, junit=args.junit, revert_check=args.revert_check)
        if args.unit:
            data['verify']['unit'] = args.unit
        text = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
        _, findings = parse_config(text, CONFIG_NAME)
        if failed(findings):
            raise UsageError('; '.join(m for level, m in findings if level == 'FAIL'))
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        rel = Repo(root).rel(path)
        return 0, {'path': rel, 'config': data}, [
            f'OK wrote {rel}', 'Keep the JUnit reports and build output git-ignored, protect this file '
            '(CODEOWNERS), and merge it to the default branch: until then the gates run in onboarding mode.']
    repo = Repo(root)
    config = load_config(repo, [folder] if folder == root else [folder, root])
    if config is None:
        return finding_result([fail(NO_CONFIG.format(name=CONFIG_NAME))], {'config': None})
    shown = {k: (str(v) if isinstance(v, pathlib.Path) else v) for k, v in config.items() if k != 'findings'}
    lines = [f'{config["label"]}: {config["source"]}' + (f' (read from {config["ref"]})' if config['source'] == 'base'
                                                         else ' (only on this branch)'),
             f'  verify.cmd: {config.get("cmd")}', f'  verify.unit: {config.get("unit") or "none"}',
             f'  verify.junit: {config.get("junit") or "none — " + str(config.get("junit_waiver"))}',
             f'  verify.revert_check: {config.get("revert_check")}',
             f'  ci: {"none — " + config["ci_waiver"] if config.get("ci_waiver") else "required"}']
    code, payload, found = finding_result(config['findings'], {'config': shown})
    return code, payload, lines + found


README_SKELETON = """---
status: proposed
key: {key}
branch:
security: required
contract: none
approved_by:
plan_approved_by:
updated: {today}
---
# {slug}

Spec: `spec.md`. Plan: `plan.md`, tasks: `tasks.md`. Handoff for a fresh session: `PROGRESS.md`.
"""
SPEC_SKELETON = """# SPEC: {slug}

<!-- Template: skills/spec/SKILL.md. Criterion n is requirement {key}-n; tests reference it as {key}-n.
     One to three pages. No technology choices, file paths or code except what a contract fixes. -->

## Goal
<!-- 1-2 sentences: what we build and why. -->

## Context
<!-- Short bullets about the existing system. Every assumption: `Assumption: <it> (source: <where> | no source)`. -->

## Constraints
<!-- What must not break. A trust boundary adds `### Security`: assets, threats, numbered controls. -->

## Contracts
<!-- Only for `contract: external`: each interface once, with its source page or path; the API's result rules in one place. -->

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
What to build: <end-to-end behaviour, from the user's side>
- [ ] <done check: an objective result>
Test: <a test or command>      (the unit command for red and green; `task-done --run` runs it)
Files: <glob>, <glob>          (optional: needed to run tasks in parallel; at most 3 files across layers)
-->
"""
PROGRESS_SKELETON = """# Progress — {slug}

A fresh session resumes from this file and the spec folder, not from the conversation.

## Decided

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
    return 0, {'path': rel, 'files': written}, [f'OK created {rel}: {", ".join(written)}']


__all__ = [name for name in dir() if not name.startswith('__')]  # private names too: the layers above use them
