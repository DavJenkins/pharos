# Remaining punch list

## Live publisher-capture acceptance — December 12, 2026

OSHA direct Chrome download passed PDF identity and SHA-256 checks, but exposed a direct-script import-path failure in `publish_content.py` while publishing the DEJ offerings. Fixed the import context; publication now records current only after all commands succeed, retains a bounded redacted failure log and lifecycle events, and reports retry instructions. Recognized legacy garbled em dashes/ellipses corrected in public capture titles/messages. Both completed through the real paired Chrome extension: OSHA retry published successfully (2 pages, 196,143 bytes, SHA-256 `7e2c91e1984cdf06f86a61de4735c1e9c559bf11f9182ae93f933875147e8663`); Colorado published successfully (770 pages, 25,130,941 bytes, SHA-256 `eed50097dcac68ce8543e42e04aa692ae323b79d93de6601fa23ea0faf3924b3`). Both candidates match their installed hashes; neither PDF needed replacement. Final API health is `ok` with no problems. Source regression: 1,026 tests and 354 subtests pass, one existing skip; 28 JavaScript tests plus capture classification checks pass. Rollback: `/home/admin/capture-publication-fix-5oqr4kla`. Corrected selected-reference counting so a current document is not counted as needing review, and continuation preserves the fragment selection. Adobe viewer saves using temporary URLs remain a documented capture limitation; direct Chrome comparison reached the paired importer.


## Capture detection correction — December 12, 2026

Found a real acceptance gap: extension 1.4.0's exact capture/library URL patterns omitted query strings, including the selected-document setup link supplied to the caretaker. Implemented an early same-origin canonical redirect from `?asset=` to fragment selection, retaining the target and connecting existing installations without reinstalling. Extension 1.4.1 also explicitly covers parameterized URLs on the same hosts/pages. Regression checks cover selected/filtered URLs, unrelated-host/path rejection, preserved selection, no redirect loop, and an isolated browser using the old matcher and mocked native helper. Deployed without restart or content/pairing changes; rollback `/home/admin/capture-address-fix-bkk8x9u7`. Focused acceptance: 25 Python tests and three subtests, 28 JavaScript tests plus the existing capture/classification checks pass. Live browser routing preserves the selected OSHA reference. Caretaker refreshed the existing Chrome tab and confirmed **Connected — ready to capture**, without reinstalling. The previously installed extension and native helper are now detected.

## Guided browser-capture setup — December 12, 2026

Implemented: per-browser extension/helper/pairing/readiness diagnostics; explicit recheck preserving the selected reference; capture gates until connected; a bundled Windows setup download with no manual ZIP extraction, current-user helper registration and preservation of existing pairing. Chrome still requires Load unpacked/reload. This is not Chrome Web Store distribution. A fresh computer still needs Python/OpenSSH and established SSH authorization; secure self-service pairing is outstanding and must not be replaced with silent root-key grants. Prototype deployed without restart or content/pairing changes; rollback backup `/home/admin/guided-capture-setup-8dycf476`. Acceptance: 1,023 Python tests and 354 subtests pass (one existing skip); 27 JavaScript tests plus existing capture/classification checks pass. Actual Windows PowerShell setup/repair and damaged-download rejection pass in an isolated profile with native-host registry writes mocked; existing pairing remains byte-identical. Isolated browser tests cover readiness gates, older extension attempts to re-enable controls, pairing diagnostics, selected-reference continuation and desktop/phone widths. Live page, installer bytes, selected OSHA reference and healthy status/health endpoints verified. The signed updater now includes a fixed public capture-package allowlist while excluding local config and keys. Chrome Web Store publication and fresh-computer secure pairing remain outstanding.


## Human-maintainable failure reporting — December 12, 2026

Reporting failures now have durable, deduplicated incident/recovery records in the existing bounded lifecycle journal; status-route failure handling; explicit dashboard failure indication; Events/diagnostic links; an unprivileged five-minute probe; and offline repair procedures. Implemented, tested and deployed on the prototype: 1,019 Python tests and 354 subtests pass (one existing skip), plus 26 JavaScript tests. Isolated tests cover failure/recovery persistence, deduplication, bounded history, journal failure, safe error output, independent probing and planned-operation deferral. Live verification: status, health, maintenance and independent incident endpoints return 200; the timer is enabled/active, its admin-account probe succeeds, and the offline repair link renders. Existing browser-policy owner/mode remain admin:admin/0600. Exact-file rollback backup: `/home/admin/reporting-reliability-owz0zsre`. No content was changed. Home Assistant notification example recognizes the new event kinds; no live HA configuration was changed. This covers status/health/maintenance reporting and browser-review policy failures. Extend the same contract to other component failures as they are audited; do not claim every possible OS or storage failure is now automatically diagnosed.

## 2026-12-11 — Approved browser collection intake

Registered Publisher-link capture is implemented and deployed on the prototype. Extension 1.3.0 arms exact approved URLs, reuses matching recent downloads, offers explicit older-download selection, and distinguishes missing extension/helper support. Acceptance: 989 Python tests, 347 subtests, one existing skip; JavaScript capture tests pass. Existing paired Windows native helper ping passes. Prototype rollback files: `/home/admin/capture-handoff-kzpauau_`. Chrome extension 1.4.0 is now loaded and its general intake popup and authenticated prototype intake page are verified. The two publisher-download comparisons remain separate outstanding checks; neither blocked reference was falsely marked verified.

General PDF intake is implemented: extension toolbar selection, bounded staging, captured source/title/retrieval time, caretaker file review, collection selection and explicit publication through the existing configuration queue. Published files use local-only content recovery recipes and do not infer an automatic updater. No new browser permissions. Unsupported formats (web pages, video, software packages) need dedicated validation/packaging mechanisms rather than an arbitrary-file importer. Acceptance: 1,006 Python tests and 352 subtests pass (one existing skip); popup selection tests and desktop/phone-width review, confirmation and lock-clearing browser tests pass. Real paired native transport, PDF parser, checksum, staging and test-only discard pass without publication. Prototype deployed with healthy API restart and rollback backup `/home/admin/general-intake-cot54cq0`; Chrome 1.4.0 popup and live authenticated intake page verified. Live end-to-end acceptance passed December 11, 2026: W3C sample PDF downloaded in Chrome, explicitly captured, reviewed and published into Software & Utilities; configuration publication 694b7c33fa3e4d02a32704cc9e14c7c6 finished ready. Local PDF opened in Chrome and its 13,264 bytes matched the browser download, SHA-256 3df79d34abbca99308e79cb94461c1893582604d68329a41fd4bec1885e6adb4. Adobe supplied a blob URL, so the original W3C HTTPS URL was entered manually before capture. Follow-up usability findings: explain temporary viewer URLs, fix the wide confirmation checkbox and encoding artifact in the retrieval separator, and avoid a second authorization prompt solely for refreshing the list after publication. Full network-disconnected client testing remains distinct from this local HTTP/readback check.


## 2026-12-08 integration follow-up

Home Assistant caretaker configuration, disable controls and explicit connection testing are implemented, tested and deployed on the prototype. Current private settings and credentials were preserved. To make existing HA-originated notifications follow the same switch, validate and install the updated Data Ark HA package set; existing unrelated HA configuration is unchanged. The main package persists the last known enable choice so an offline Ark does not suppress an enabled loss-of-contact alert.

Six older JavaScript harness failures reproduce on the pre-change checkpoint and need a separate harness repair; the full current Python suite passes. Browser distribution remains a separate inventory/licensing decision, and family encryption/decryption remains outside the reliability pass.

Reconciled November 29, 2026 after the independent implementation/test pass. This is the current open list; historical failures and completed work remain in CodexPunchList.md and the dated acceptance reports.

## Software and release work

1. **Finish legacy configuration contracts.** Community, platform and private-reference contracts are implemented. Complete desktop and remaining provisioning/collection field schemas, defaults, extension rules and malformed-input coverage. See [configuration audit](ConfigurationAudit.md).
2. **Complete whole-mirror conflict and interruption handling.** Source-editor protection and ordinary public mirroring pass. Preserve independently edited SSD configuration, provide its resolution workflow and establish recovery from an interrupted mirror generation. Per-file atomic writes are not a whole-mirror transaction.
3. **Package the reviewed source checkpoint.** Source checkpoint `91fcb48` is committed and pushed to GitHub with 928 Python tests/343 subtests and 37 JavaScript tests passing (one Python test skipped). Build/sign the next software package, refresh its source/recovery kits and publish matching handbook/site documentation after release review. A Git checkpoint and prototype test image are not a new signed public release.
4. **Finish clean-installer and seed-only acceptance against that exact release.** Existing frozen clean-Pi and generic ARM64 replay results remain valid for their builds. Complete current full installer repetition/idempotence, minimal-media/seed-only recovery and any promised full offline dependency cache. Source-only recovery is not a complete offline installer.
5. **Review OS maintenance policy.** Official package sources are repaired; 159 cached OS package updates were reported. No OS upgrades, unattended-upgrade policy or reboot was introduced. Choose a suitable verified backup/maintenance window before changing the host OS.

## Hardware or client access needed

6. **Physical recovery matrix.** Complete both blank replacement-media directions, wrong/delayed/enumeration/corruption cases, interruption at download/verification/publication and post-reboot checks on expendable media. The earlier verified copy/migration is not full selected-library reconstruction.
7. **Genuinely unused client, no Ark upstream.** Confirm local application/content access, audible speech, device-specific installability and hotspot/portal reconnect behavior. Ordinary LAN HTTP cannot provide a service-worker secure context. Browser simulations and network-disabled container tests do not replace this.
8. **Additional platform qualification.** Pi 5/other SBCs, native AMD64 full VM and further Linux distributions remain unqualified. The current generic ARM64 VM and AMD64 container results do not certify their physical hardware.
9. **Native client software acceptance.** macOS needs an appropriate reviewed distributable and native testing. Finish OpenKeychain physical-device/full backup restoration and Kleopatra's interactive workflow where applicable. Windows protected Curve25519 backups now pass; ordinary unprotected exports still require the documented tested GnuPG backup path.
10. **Remaining equipment identity and documentation.** Confirm the unresolved appliance/indoor-unit/generator/engine/snowblower labels, then acquire all applicable freely obtainable manuals, service/parts/wiring/specification material. A candidate guide is not proof of a model match. Continue supplementing confirmed products where further applicable material is available.

## Completed in the independent pass

- Compatibility Page corrected and all 15 checks mapped to evidence and remaining boundaries.
- Community/platform schemas and actionable validation added; live owner policy values retained.
- Exact schema/profile/README destinations added to signed update allowlists and verified; missing publication helper installed.
- Current API verified in an isolated ARM64 VM before/after reboot; real update, rollback, abrupt worker-exit recovery and state preservation passed.
- Local AMD64 image built (about 551 MiB), tested without networking and recreated with preserved private references, authorization and board state; media remained read-only and host actions were refused.
- Protected Windows Curve25519 restore and GnuPG mode1003 workaround verified; guidance corrected without changing publisher binaries.
- Usage encoding repaired and real network totals verified at phone/desktop widths without overflow or script errors.

See [compatibility acceptance](CompatibilityAcceptance.md) for exact test boundaries. Additional GUI ergonomics and physical network-counter reboot observations are supplementary checks, not reasons to increase routine sampling or install extra monitoring services.

## Caretaker reference workflow

Equipment add/edit, per-equipment PDF upload and publisher-source forms are implemented and browser-tested at 390/1280 pixels. Private label-photo storage, local bounded OCR and explicit publisher-PDF text inspection are implemented. Selected manufacturer pages now yield bounded direct-PDF candidates for review. Remaining: broad manufacturer-catalog integration and physical novice-user acceptance. Label recognition requires caretaker confirmation; the explicit search and text match do not establish model applicability.

The optional OCR package installation reported missing pre-existing dpkg file-list metadata for several unrelated packages. OCR installation completed without upgrades/removals; audit that package metadata during the planned OS-maintenance work rather than treating the warning as an OCR failure.

## Portable-drive evacuation

Qualify software-host/physical-drive → prepared Pi → original host, offline and without redownloading verified content. Include safe ejection, busy/interrupted writes, filesystem/architecture boundaries, configuration divergence and independent host credentials. Personal References currently reside on host-private storage; include an explicit protected backup/restore if those manuals must travel. See [portable content drive](../20-Administration/PortableContentDrive.md).

## Approved family-backup and retrieval handoff

Implement [the bounded optional encryption/decryption design](FamilyBackupEncryption.md), including ordinary public appliance-reference access, public appliance references and encrypted confidential family data, public-recipient approval and require/prefer/ask failure policies, session-only private keys/passphrases, intelligent retrieval plus independent **Download as stored**, and key-independent ciphertext retrieval. Mirror approved configuration; ask separately before propagating personal backup files. Reconcile legacy public snapshots before activation. Acceptance FB01–FB14 is pending; the baseline checkpoint tests are not acceptance of this new feature.

## Owner clarification: public or encrypted

Supersedes the earlier private-appliance/private-plaintext proposal: all library content is publicly accessible; confidential material must be encrypted before storage. Appliance photos/manuals need no privacy questionnaire. Public appliance reading and ordinary-library registration, plus rejection of unencrypted confidential backup jobs, are implemented with focused tests. There is deliberately no default recipient key. Actual confidential encryption/migration requires an owner-selected public key; ordinary public content needs none. Session decryption, recipient/policy UI, full encryption acceptance and physical checks remain open.


## Autonomous-operation assessment — December 8, 2026

Live prototype: daily source checks, automatic verified publisher updates and archive updates are enabled; 11-day uptime. SSD was 819 GiB used / 136 GiB available, with 124 GiB in six dated disposable map range caches plus 40 GiB review payloads, 41 GiB retained review backups and 23 GiB original map-source cache. The daily publisher worker failed after extraction because its observed metadata was already stale. Early metadata validation and bounded range-cache retention are implemented; 39 focused tests and four subtests pass.

Next autonomy work: bound review payload/retained-edition storage while preserving rollback and historical-document access; recover stale observations without waiting for a daily cycle; isolate per-source failures so one source cannot abort a maintenance pass; choose and qualify signed application/OS maintenance and reboot policies. A signed public release and the physical recovery matrix remain open. Existing monitoring reports OS updates but does not install them.

Prototype acceptance: cleanup removed four recognized obsolete cache editions, reclaimed 82.43 GiB and reduced SSD use from 86% to 78% (219 GiB free). Dashboard HTTP 200 and API/web services active afterward. Fixed deployed shell-help CRLF shebang separately, preserving its original in the deployment backup. Installed content, review payloads and retained editions were not deleted.


## Reliability pass — December 8, 2026

See [Operational reliability acceptance](OperationalReliability.md) for implemented, tested and live retry evidence. December 8 map retry installed successfully at 10:50:57 Eastern; its real range endpoint passed and no systemd units failed. The new scheduler/retention/reporting increment passed 956 tests and 346 subtests, plus 36 Node tests and browser checks. Deployment verification is recorded with the source checkpoint. Outstanding: classification of legacy retained/staged files, a unified all-component cycle timestamp, unattended software/OS/reboot policy approval, physical cold-boot/soak acceptance. Family encryption and session decryption remain open and excluded from this work.

Final warning resolution: all eight pending document updates installed; the prior tax years remain accessible, `/api/health` has no problems and no pending changes, and seven current browser-review exceptions remain informational. Final source regression: 962 tests and 347 subtests passed, one existing skip. Approved large-archive policy is recorded explicitly as retire-after-verified-activation (`archive_previous_editions: 0`). Two identified abandoned map builds reclaimed another 39.1 GiB; free content space is 238 GiB.
