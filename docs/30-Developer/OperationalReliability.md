# Operational reliability acceptance — December 8, 2026

Baseline: aa02df8. This pass preserves ordinary public content and the outstanding optional family encryption/decryption requirements. No encryption implementation or unattended reboot policy is introduced.

## Implemented and isolated-tested

- Publisher maintenance processes up to 32 resources per pass, persists outcome and last successful publisher-pass time, and continues after individual worker failures. Auxiliary offering failures do not prevent ordinary source selection.
- Publisher and Kiwix archive failures persist retry deadlines and attempts. Temporary failures back off and eventually use daily retries, honoring bounded Retry-After. Invalid replacements are blocked at the same source fingerprint. Archive activation journals remain a global recovery boundary: uncertain activation is recovered before other changes.
- Worker PID, process birth and boot identity distinguish interrupted jobs from a currently running replacement service. Existing staging/download resume and transaction recovery are retained.
- Caretaker retention controls use a described schema and the existing privileged library helper. Defaults: two recorded completed rollback editions, two resumable map cache editions, seven-day terminal staging age, 20 GiB map reserve. Installed copies, registered historical documents, ready candidates, recovery journals and unclassified legacy directories are preserved. New rollback deletion uses a durable pending list and safely repeats after interruption.
- Source metadata is checked before the expensive installed-file hash. The hash reports phase/bytes/percentage. Map extraction records conservative temporary-space requirements before starting.
- Manage Library reports pass scope/outcome, last success, outstanding publisher incidents and retries, category storage measurements, known policy-eligible reclaimable bytes and retention counters. Storage sizing is metadata-only and at most daily. Home Assistant receives the existing lifecycle feed and `/api/health` projection; it is not a dependency.
- Software installation and requested power actions check additional critical services; backup-state verification failures defer power actions. Signed verification, preservation, health rollback and interrupted-update recovery remain the existing mechanism. Unattended rebooting remains disabled.
- The running-library notice is collapsed by default, expands on request and remembers that choice in the browser tab session. Collapse does not unlock conflicting changes or stop work.

## Evidence

| Acceptance | Evidence and scope |
| --- | --- |
| Missing/unavailable publisher does not stop other sources | Induced timeout in publisher and archive passes; later resource checked/processed. |
| Persistent bounded backoff and Retry-After | Unit coverage of serialized deadlines, escalating cadence and invalid-data classification. |
| Interrupted downloads | Existing archive resume/partial-transfer tests; installed archive remains intact. |
| Insufficient staging space | Existing no-download/no-removal tests and conservative map preflight; not a live disk-exhaustion test. |
| Invalid replacement | Existing size, format, checksum and publication-rollback tests; unchanged invalid fingerprint does not reacquire. |
| Interrupted cleanup | Injected removal failure leaves pending journal; replay completes and preserves installed/current retained files. |
| Restart during maintenance | Interrupted cycle and dead-worker identity tests; historical actual ARM64 worker-exit/boot recovery remains build-scoped. |
| Failed software update | Existing signed transaction, wrong signature/platform, failed-health rollback, interruption, preserved state and verifier transition tests. No destructive live update test in this pass. |
| HA unavailable | Isolated test network disabled; lifecycle writes are optional and local. Existing integration failure tests remain in the suite. |
| Caretaker control boundaries | Unauthorized retention mutation rejected; invalid bounds rejected; grouped incident resource reporting tested. |
| Browser notice and maintenance UI | Phone 390px and desktop 1280px; expand/collapse preserves mutation lock; retention form authorization/save tested. |
| Full Python regression | 956 passed, 346 subtests passed, one existing skip; three existing warnings. |
| JavaScript regression | 36 Node tests passed, plus the two browser acceptance scripts. |

## Live retry acceptance

Today's failed map attempt was traced to publisher metadata already stale before preparation. A fresh official candidate was checked, and the retry completed at 10:50:57 Eastern. The December 8 archive is installed, previous edition retained, systemd reports zero failed units, and the real reader URL returns HTTP 206 with a PMTiles v3 header. Installed bytes: 21,060,023,390; SHA-256: 93b4760f6243edb606215e76d96284409209b606d3ac0c64a0caab3a39f9c0fa. The updater already verified the full candidate; no redundant full rehash was performed. Post-install free content space was 199 GiB (80% used); the system card returned to 55 GiB free.

The live source checker currently records 16 failed checks across five publishers. Successful installation of this map is not a claim that all publisher checks succeeded. Historical failures are retained separately from the successful retry.

## Outstanding boundaries

- Newly recorded rollback editions are bounded; older unclassified rollback/staging directories remain preserved until provenance and recovery references are established. Do not delete them based on age alone.
- A publisher pass and an archive pass have separate durable outcomes. There is not yet a single last-success timestamp proving every appliance maintenance component succeeded together.
- The reporting distinguishes installed/other content from operational directories; it does not inspect document contents to infer ownership or confidentiality.
- Owner approval of an unattended software/OS release channel, maintenance window and reboot permission is still required before enabling that behavior. No unconditional reboot service or automatic OS installation was added.
- Physical media/power-loss, cold reboot with the entire new increment, and extended unattended soak remain separate acceptance work. Current isolated tests do not certify those.
- Family recipient management and session-only decryption remain outstanding and were excluded from this pass.
