"""Public API (hooks call it) and the helpers every command shares."""
from aidlc_lib.core import *  # noqa: F401,F403
from aidlc_lib.parsers import *  # noqa: F401,F403
from aidlc_lib.graph import *  # noqa: F401,F403
from aidlc_lib.model import *  # noqa: F401,F403
from aidlc_lib.gates import *  # noqa: F401,F403

# ------------------------------------------------------------------------------------------------------ public API

def resolve_spec(repo, ref):
    """(path, None) or (None, error): a path when ref contains '/', else a slug under any docs/specs/ folder."""
    repo = pathlib.Path(repo).resolve()
    ref = str(ref)
    if '/' in ref or os.sep in ref:
        for candidate in (pathlib.Path(ref), repo / ref):
            if candidate.is_dir():
                return candidate.resolve(), None
        return None, f'{ref} is not a folder'
    matches = [d for d in Repo(repo).spec_dirs() if d.name == ref]
    if len(matches) > 1:
        return None, f'{ref} is ambiguous: {", ".join(Repo(repo).rel(m) for m in matches)} (pass the path)'
    if not matches:
        return None, f'no spec named {ref} under a docs/specs/ folder in {repo}'
    return matches[0], None


def stage(path):
    return Spec(path).stage


def check(path, target=None):
    return _check(Spec(path), target)


def specs_for_branch(repo, branch):
    root = Repo(repo)
    return [d for d in root.spec_dirs() if branch and Spec(d, root).meta.get('branch') == branch]


def status(repo):
    root, items = Repo(repo), []
    for folder in root.spec_dirs():
        spec = Spec(folder, root)
        nxt = next_stage(spec.stage)
        item = {'path': root.rel(folder), 'slug': spec.slug, 'stage': spec.stage, 'next': nxt, 'passes': None,
                'blockers': []}
        if spec.stage not in STAGES:
            item['passes'] = False
            item['blockers'] = [f'{root.rel(folder)}/README.md: {stage_problem(spec.stage)}']
        elif nxt:
            findings = _check(spec, nxt)
            item['passes'] = not failed(findings)
            item['blockers'] = [m for level, m in findings if level == 'FAIL']
        items.append(item)
    return items


# ------------------------------------------------------------------------------------------------------------- CLI

def repo_arg(args):
    """--repo (any folder inside the repository) or the current folder, normalized to the git top level."""
    return repo_root(pathlib.Path(args.repo) if args.repo else pathlib.Path.cwd())


def spec_arg(args):
    path, error = resolve_spec(repo_arg(args), args.spec)
    if error:
        raise UsageError(error)
    return Spec(path, Repo(repo_arg(args)) if args.repo else None)


def finding_result(findings, payload):
    payload['findings'] = [{'level': level, 'message': message} for level, message in findings]
    payload['passes'] = not failed(findings)
    return (1 if failed(findings) else 0), payload, [f'{level} {message}' for level, message in findings]


__all__ = [name for name in dir() if not name.startswith('__')]  # private names too: the layers above use them
