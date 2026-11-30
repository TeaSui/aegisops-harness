#!/usr/bin/env python3
"""AIDLC lifecycle engine: the stages, artifacts and gates (formats: the stage skills) (stdlib only, Python 3.9+).

CLI: python3 scripts/aidlc.py <command> [--json] [--repo DIR]   exit 0 pass, 1 gate findings, 2 usage or input error
  status [--fast]                          every spec: stage, next stage, whether its gate passes, blockers
  check SPEC [--to STAGE]                  run a gate (default: the next stage's), also for a stage already reached
  advance SPEC STAGE [--back] [--reason T] move forward one stage when its gate passes (`verified` runs the pinned
                                           suite itself); --back --reason moves back; abandoned (--reason), superseded
  next SPEC                                ready tasks in conflict-free parallel batches
  task-done SPEC T<n> [--run [--cmd CMD]]  mark the task done once its checks are ticked; --run first runs CMD
                                           (default: the task's `test:` field) and needs exit 0
  verify SPEC                              run the command pinned in .aidlc.json now: suite (revert check if enabled), JUnit per criterion
  approve SPEC [--plan] [--by NAME] [--delegated]
                                           record approved_by (spec) or plan_approved_by (plan) in the README; a person's
                                           act (hooks/ship-gate.py refuses it to the model unless the user typed it)
  config init|show                         write .aidlc.json (never overwrites) / show the config the gates use
  ci [--base REF] [--branch B] [--require reviewed|verified|none]  recompute the proof on the checked-out head
  init SPEC --key KEY                      create the spec folder with skeletons
SPEC is a folder path (contains '/') or a slug found under any docs/specs/ folder (init: <repo>/docs/specs/<slug>).
--repo may be any folder of the repository (normalized to the git top level). task-done, verify, advance and ci accept
--timeout SECONDS (default 1800). JSON: `exit` is always the CLI exit code; `command_exit` is the run command's.
State is plain files: README frontmatter (status, approved_by, plan_approved_by, branch), spec.md, plan.md, tasks.md,
review.md, ship.md, PROGRESS.md. Nothing is stored about a past run.

Python API (load with importlib.util.spec_from_file_location; hooks call it; names and signatures are stable):
  find_spec(repo, ref) -> Path | None          spec folder for a path or slug; None when missing or ambiguous
  load_spec(path) -> dict                      path, slug, repo, stage, readme, requirements, tasks, review, ship, errors
  stage(path) -> str                           README status: (default proposed)
  check(path, target=None) -> [(level, msg)]   level FAIL | WARN | OK; target defaults to the next stage
  active_specs(repo) -> [Path]                 specs whose status is proposed..shipped
  specs_for_branch(repo, branch) -> [Path]     specs of ANY status whose README branch: is `branch`
  status(repo, fast=False) -> [dict]           path, slug, stage, next, passes (None = not evaluated), blockers [str]
  next_batches(path) -> [[task dict]]          the frontier; tasks in one batch share no file
Environment: AIDLC_GH = the gh executable for the shipped gate's CI check (tests point it at a fake).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # aidlc_lib/ sits next to this file
from aidlc_lib.core import *  # noqa: F401,F403
from aidlc_lib.parsers import *  # noqa: F401,F403
from aidlc_lib.graph import *  # noqa: F401,F403
from aidlc_lib.model import *  # noqa: F401,F403
from aidlc_lib.gates import *  # noqa: F401,F403
from aidlc_lib.api import *  # noqa: F401,F403
from aidlc_lib.commands import *  # noqa: F401,F403

def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--json', action='store_true', help='print one JSON object')
    common.add_argument('--repo', help='repository root (default: the git top level of the current folder)')
    parser = argparse.ArgumentParser(prog='aidlc', description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)

    def add(name, func, *spec_args):
        command = sub.add_parser(name, parents=[common])
        command.set_defaults(func=func)
        for arg in spec_args:
            command.add_argument(arg)
        return command

    add('status', cmd_status).add_argument('--fast', action='store_true', help='no gh, no contract gate')
    add('check', cmd_check, 'spec').add_argument('--to', choices=list(GATES))
    advance = add('advance', cmd_advance, 'spec')
    advance.add_argument('stage', choices=list(STAGES + SIDE))
    advance.add_argument('--back', action='store_true')
    advance.add_argument('--reason')
    advance.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT)
    add('next', cmd_next, 'spec')
    task_done = add('task-done', cmd_task_done, 'spec', 'task')
    task_done.add_argument('--run', action='store_true', help='run the Test: command (or --cmd) first')
    task_done.add_argument('--cmd', help='with --run: run this instead of the Test: field')
    task_done.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT)
    verify = add('verify', cmd_verify, 'spec')
    verify.add_argument('--cmd', help='accepted only when it is the pinned command')
    verify.add_argument('--junit', help='accepted only when it is the pinned glob')
    verify.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT)
    ci = add('ci', cmd_ci)
    ci.add_argument('--base', help='the ref the config is read from and the head is compared with (default: '
                                   'origin/$GITHUB_BASE_REF, origin/$BITBUCKET_PR_DESTINATION_BRANCH, else the default branch)')
    ci.add_argument('--branch', help='the branch the specs are bound to (default: $GITHUB_HEAD_REF, $BITBUCKET_BRANCH, '
                                     'else the checked-out branch)')
    ci.add_argument('--require', choices=['reviewed', 'verified', 'none'], default='reviewed',
                    help='the stage a bound spec must have reached (default: reviewed)')
    ci.add_argument('--timeout', type=float, default=DEFAULT_TIMEOUT)
    ci.add_argument('--summary', help='append a Markdown summary to this file (default: $GITHUB_STEP_SUMMARY)')
    config = add('config', cmd_config)
    config.add_argument('action', choices=['init', 'show'])
    config.add_argument('--cmd')
    config.add_argument('--junit')
    config.add_argument('--unit', help='the fast unit-test command of the task loop (red, green)')
    config.add_argument('--revert-check', action='store_true', help='turn the optional extra revert-check run on')
    config.add_argument('--dir', help='a service folder with its own docs/specs/ (default: the repository root)')
    approve = add('approve', cmd_approve, 'spec')
    approve.add_argument('--by', help='the approver (default: git user.name)')
    approve.add_argument('--plan', action='store_true', help='approve the plan (plan.md) instead of the spec')
    approve.add_argument('--delegated', action='store_true', help='the request handed the decisions over: nobody read it')
    add('init', cmd_init, 'spec').add_argument('--key', required=True)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # command output may not be UTF-8; never crash printing it
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(errors='replace')
            except (ValueError, OSError):
                pass
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exit_:  # argparse already printed the usage error (or --help)
        return exit_.code if isinstance(exit_.code, int) else 2
    try:  # a revert check that was killed left production files at their base version: put them back first
        note = heal_revert(repo_root(pathlib.Path(getattr(args, 'repo', None) or pathlib.Path.cwd())))
        if note:
            print(note, file=sys.stderr)
    except Exception:
        pass
    try:
        code, payload, lines = args.func(args)
    except UsageError as err:
        code, payload, lines = 2, {'error': str(err)}, [f'aidlc: {err}']
    except Exception as err:  # never a traceback
        code, payload, lines = 2, {'error': f'internal error: {err.__class__.__name__}: {err}'}, \
            [f'aidlc: internal error: {err.__class__.__name__}: {err}']
    if args.json:
        print(json.dumps({'command': args.command, 'exit': code, **payload}, indent=2, default=list, ensure_ascii=False))
    else:
        print('\n'.join(lines), file=sys.stderr if code == 2 else sys.stdout)
    return code


if __name__ == '__main__':
    sys.exit(main())
