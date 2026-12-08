"""The task graph: dependencies and the ready tasks."""
from aidlc_lib.core import *  # noqa: F401,F403
from aidlc_lib.parsers import *  # noqa: F401,F403

# ------------------------------------------------------------------------------------------------------- plan graph

def _graph(tasks):
    ids = {t['id'] for t in tasks}
    graph = {}
    for task in tasks:
        graph.setdefault(task['id'], [d for d in task['depends'] if d in ids])
    return graph


def _cycles(graph):
    state, stack, found = {}, [], []

    def visit(node):
        state[node] = 1
        stack.append(node)
        for dep in graph[node]:
            if state.get(dep) == 1:
                cycle = stack[stack.index(dep):] + [dep]
                if not any(set(cycle) == set(c) for c in found):
                    found.append(cycle)
            elif dep not in state:
                visit(dep)
        stack.pop()
        state[node] = 2

    for node in graph:
        if node not in state:
            visit(node)
    return found


def plan_findings(tasks, req_ids, label):
    """The planned gate on parsed tasks; req_ids None skips the coverage checks."""
    findings, seen = [], {}
    if not tasks:
        return [fail(f'{label}: defines no task ("## T1: <title>" with Blocked by:, Covers:, a done check)')]
    for task in tasks:
        where, tid = f'{label}:{task["line"]}', task['id']
        if tid in seen:
            findings.append(fail(f'{where}: duplicate task {tid} (also line {seen[tid]})'))
        seen.setdefault(tid, task['line'])
        if not task.get('criteria'):
            findings.append(fail(f'{where}: {tid} has no done check (a `- [ ]` line a test proves)'))
        if not task['covers_given']:
            findings.append(fail(f'{where}: {tid} covers nothing (add "covers: <IDs>" or "covers: none — <reason>")'))
        elif task['covers_none'] == '':
            findings.append(fail(f'{where}: {tid} "covers: none" needs a reason'))
        elif task['covers_none'] is None and not task['covers']:
            findings.append(fail(f'{where}: {tid} covers lists no requirement ID'))
        for rid in task['covers']:
            if req_ids is not None and rid not in req_ids:
                findings.append(fail(f'{where}: {tid} covers unknown requirement {rid}'))
        for dep in task['depends']:
            if dep not in seen and dep not in {t['id'] for t in tasks}:
                findings.append(fail(f'{where}: {tid} depends on unknown {dep}'))
    covered = {rid for task in tasks for rid in task['covers']}
    for rid in req_ids or []:
        if rid not in covered:
            findings.append(fail(f'{label}: requirement {rid} is not covered by any task'))
    graph = _graph(tasks)
    for cycle in _cycles(graph):
        findings.append(fail(f'{label}: dependency cycle {" → ".join(cycle)}'))
    return findings + _split_warnings(tasks, label)


def _split_warnings(tasks, label):
    """The split rule: one task is one agent session. WARN for more than 3 files across directories (layers), or
    more than one "and" in its title or one done check."""
    found = []
    for task in tasks:
        where, tid = f'{label}:{task["line"]}', task['id']
        files = task['files']
        if len(files) > 3 and len({f.rsplit('/', 1)[0] if '/' in f else '' for f in files}) > 1:
            found.append(warn(f'{where}: {tid} touches {len(files)} files across layers: split it (one task, one agent session)'))
        wordy = [text for text in [task['title']] + [c['text'] for c in task.get('criteria', [])]
                 if len(re.findall(r'\band\b', text, re.I)) > 1]
        if wordy:
            found.append(warn(f'{where}: {tid} has more than one "and" in its title or a done check ({wordy[0][:60]}): '
                              'split it'))
    return found


def ready_tasks(tasks):
    """Open tasks whose dependencies are all done, in the order of tasks.md."""
    done = {t['id'] for t in tasks if t['done']}
    return [t for t in tasks if not t['done'] and all(d in done for d in t['depends'])]


__all__ = [name for name in dir() if not name.startswith('__')]  # private names too: the layers above use them
