# Test-driven development: edge cases

## Implementation already written

Keep it. Write the test from the requirement and show it failing against the pre-change behavior: in an isolated copy or worktree, or by temporarily reversing only your own known patch (keep a recoverable copy including untracked files; restore it after). Never recover with a blanket delete, reset or checkout. With interleaved edits or unclear provenance use an isolated reproduction; if red cannot be established safely, report that, and never present a passing-only test as a red-green cycle.

## Mocks

Assert real behavior, never that a mock was called; mock only the slow or external layer, with data that mirrors the real schema. Mock setup that outweighs the test means an integration test fits better.
