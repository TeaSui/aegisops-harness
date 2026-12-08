# Stop and ask
- Stop and ask the user, with the diff, when: the same failure happened three times; a change deletes data or needs a migration; code contradicts the spec; a diff touches migrations, auth, payments, infra, CI files or destructive SQL. Why: each is hard to undo or someone else's decision.
- A trust boundary is PII, auth, money, a new external surface or vendor, or a secret path. A new decision there is a feature (`/aegisops-harness:aidlc`), not a fix.
- An interface with no source contract: ask until you know its source and every field. Never assume an endpoint, path, topic or field.
