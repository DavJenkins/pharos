# Codex punch list

## 2026-12-11 — Blocked publisher update action

The recovery field guide's HUD URL returned an empty HTML response to the Ark. The saved PDF remained intact, but the dialog offered an ineligible update action. Source projections now expose eligibility using the same verified-candidate predicate as the updater; the dialog explains blocked checks and offers Source settings instead of an update that the backend will reject. A prepared verified candidate remains installable. Isolated verification: 986 Python tests and 347 subtests pass (one existing skip), plus all seven publisher-dialog JavaScript tests.

The original co-publisher's official download supplies the September 2019 revised *A Field Guide for Flooded Home Cleanup*. Its PDF structure and SHA-256 were verified, and the existing updater installed it while retaining the previous file and source provenance. Catalogue title and edition metadata identify the revised guide; other resources and private integration settings are unchanged.

## 2026-12-08 — Home Assistant caretaker controls

Implemented: existing private integration can be configured and disabled from the System Connectivity group, with an explicit read-only connection test. Disabling preserves credentials and delivery queues; no changes to ordinary Ark functions or public health data. Legacy configuration remains enabled by default. Saved credentials are never returned. Current HA package templates gate their actions on the switch; independently installed older HA packages require updating or disabling on HA. No live HA configuration is changed by saving Ark settings.

Tested and deployed on 2026-12-08: 985 Python tests and 347 subtests pass (one existing skip); phone/desktop HA dialog tests pass, including explicit-only writes/tests, offline behavior and credential cleanup on lock. Live caretaker GET and read-only connection-test responses pass; the System Connectivity button and local guide are available. API health is `ok`, problem count is zero, and no services are failed. The private HA file is byte-for-byte unchanged by deployment. Rollback copies: `/home/admin/ark-ha-backup-bzat9qmb`. No Pi reboot or HA-server configuration change was performed.

A broader Node run passes 64 of 70 tests. All six failures reproduce from the pre-change commit: five stale `library-auth.test.js` DOM/timer harness failures and one `ark-connectivity.test.js` missing mocked dataset. They are not reported as passing or attributed to this increment. Test evidence: `output/ark-ha-full-tests.log`, `output/ark-ha-node-tests.log`, `output/ark-ha-node-baseline.log`, `output/ha-settings-live.png` in the development workspace.

Outstanding: current HA-side package templates must be installed/validated on HA before their persistent enable/disable preference gates notifications. Older independent HA polling remains unchanged; Ark-side delivery and HA-token commands already obey the switch. Browser installers and family-backup encryption are separate outstanding work.

Consolidated implementation ledger, reconciled 2026-11-29. Source: the requirements in this chat and the existing repository. The original consolidated handoff was recovered on 2026-11-29 from the related “Chat Usage Status” chat. The earlier reconciliation missed its additional workstreams; sections 8–14 are preserved in [Software & Utilities requirements](SoftwareUtilitiesRequirements.md). Those requirements are not complete merely because the DEJ bundles are installed. A recorded requirement is not a completed implementation. Tests and runtime evidence are required for completion.

Current open work is consolidated in [Remaining punch list](RemainingPunchList.md), with [compatibility evidence](CompatibilityAcceptance.md) and [configuration contract audit](ConfigurationAudit.md).

## Consolidated active workstreams

| Workstream | Current state | Remaining acceptance |
| --- | --- | --- |
| System controls and dialog layout | Eight controls grouped; Remote access/Logs/Power stay visible during forced refresh; actual log wrap/resize and clear-on-close passed | Physical-browser ergonomics across additional devices |
| Automatic library maintenance and moved URLs | Three links repaired; strict official-page relocation deployed and live-verified; application snapshot replacement prevented | No known software blocker |
| Quiet maintenance and activity | Daily checks staggered 03:00/04:00/05:00; idle 60-second/active three-second polling deployed for activity/dashboard/library | Explicit user refresh settings remain respected; additional physical-device observation |
| Lightweight network totals | Existing minute collector now records persistent physical/Tailscale/hotspot-forwarding bytes; 21 Linux tests passed | Live UI at 390/1280 and isolated reboot/reset accumulation pass; physical reset/reboot observation remains supplementary. No extra daemon or packet history |
| Credits and practical help | Official Tailscale icon, credits, original notices for 27 installed Python packages and publisher log commands deployed | No known software blocker |
| Source, release and documentation consistency | Changes retained in local Ark checkout and deployed selectively with backups | Reconcile exact deployed-source differences, update signed-package allowlists and API/docs, run appropriate regression suites; report commit/push separately; do not silently reset Git history or unrelated edits |
| DEJ Software local distribution | Registry-driven complete bundles and local launchers deployed; published app restored and protected from document conversion | Physical disconnected-Ark/client check; HTTP service-worker restriction explicitly documented |

### Boundaries

Preserve unrelated uncommitted work. New public application releases require explicit release approval; use the already-approved published Communicate build for local distribution. Reuse approved published releases for Ark distribution; Ark-specific build transformations must be explicit and tested. Local application distribution does not authorize store entitlement bypasses or private signing-key distribution. Physical fresh-client, audible speech and disconnected-Ark tests are distinct from automated simulated tests and must not be marked passed without evidence.

## 7. DEJ Software offerings — local availability

**Status: implemented and deployed on the prototype; automated and fresh-profile live acceptance passed. A separate physical-device test with the Ark disconnected remains outstanding.** Added 2026-11-28. This entry does not renumber or replace any earlier punch-list items.

The Data Ark is a distribution point for DEJ Software, not a directory of links to its website. All DEJ Software offerings must be served through the Ark's centralized DEJ Software configuration. This requirement applies to future offerings as well as the current inventory.

- [ ] Make Communicate directly launchable from a previously unused client while the Ark has no Internet connection, without prior browser caching.
- [x] Package every runtime asset and dependency locally, including dictionaries, medication vocabulary, icons, manifests, workers, documentation and applicable notices. Audit the actual release artifact, including embedded resources; filenames alone do not establish completeness.
- [x] Extend the existing `deploy/reference/communication.json` catalogue and `tools/install_communication.py` mechanism into a centralized, extensible offering registry. Avoid scattered product-specific logic. Define stable identity, version/channel, complete hashed file inventory, local launch/install paths, documentation, distribution permission, update recipe and optional external resources.
- [x] Host installation packages locally wherever distribution permits. Clearly report unavailable packages or distribution restrictions; an external store link does not satisfy local availability.
- [x] Include version information, installation instructions and offline limitations for each offering.
- [x] Integrate complete offering bundles with existing content maintenance, verified updates, earlier-edition retention, backup, external-drive handover and recovery. Supporting assets must travel with the application, not merely its entry page.
- [x] Distinguish installed local offerings, missing local offerings and optional off-Ark resources. Generate launchers from the central registry.
- [x] Preserve application privacy guarantees. Communicate must work without PING, telemetry or external services; when explicitly requested and connected, PING must reach the canonical DEJ HTTPS receiver from any origin. Never send an acknowledgment as an installation, update or acceptance-test side effect. Keep PING explicit-only; offline failure must not silently authorize a later transmission.
- [ ] Test a fresh browser/device against an Internet-disconnected Ark: launch, typing, suggestions, all vocabulary groups including medication terms, Favorites, History, settings, reload and locally available documentation. Record requests and assert that core use needs only the Ark; do not log user messages.
- [ ] Separately test speech, worker registration, caching, update behavior and installation under ordinary LAN HTTP and supported trusted HTTPS. Record browser/OS, secure-context status, voice availability and actual audible offline output. No insecure-origin flags or localhost substitutions may count as LAN-HTTP acceptance.
- [ ] Test package integrity, permitted installation, signing identity compatibility and instructions for installable offerings; verify backup/restore on an isolated target without altering the taped KZ1O card.

### Initial inventory and gaps

Source inspection on 2026-11-28; these findings are not runtime acceptance results.

| Offering | Existing Ark provision | Missing components / constraints to resolve |
| --- | --- | --- |
| Communicate browser app | Pinned entry page, worker, manifest and artwork in `deploy/reference/communication.json`; local launch path declared as `/library-files/communication/communicate/index.html` | Actual installed launcher/availability must be inspected. Refresh the pinned release; audit every runtime dependency and embedded dictionary/medication vocabulary against the distributed artifact. Do not assume current developer files equal the published release. Fresh-client disconnected test, local HTTP speech and worker behavior remain outstanding. |
| Communicate Keyboard for Android | Development build `0.2.1-dev.13`, APK hash and certificate fingerprint recorded in that catalogue | Check current approved distributable release. The development signing identity is explicitly distinct from Play; do not promise interchangeable upgrades. Include setup/help and offline voice requirements. Do not copy private signing keys or assume a Play download grants redistribution permission. |
| vCard Bridge for Android | Excluded by owner direction on 2026-11-28 | No implementation or distribution work required. |
| Pharos Data Ark | Pinned bootstrap kit `2026.10.30-preview.2.1`, separate existing recovery/bootstrap/documentation mechanisms | Inventory current approved bootstrap, Linux and container distributions and their dependencies; synchronize catalogue versions. A bootstrap kit requiring online OS/package downloads must not be described as a fully offline installer. Preserve unique setup identities and exclude credentials, private keys and personal content. |

The website presently presents these product families (vCard Bridge explicitly excluded). Repeat the inventory when products/releases change; this is not a permanently closed list. Optional support, store, feedback and PING services are not core runtime dependencies.

### Browser constraints and required evidence

Ordinary `http://dataark/` or LAN-IP HTTP is not a secure context merely because it is local. Service-worker registration requires a secure context; localhost development exceptions do not apply to another device reaching the Ark. Consequently, serving all application files locally can allow use while the Ark is reachable without providing browser caching, PWA installation or use after leaving the Ark. Keep these distinct in interface wording and acceptance results.

Speech must be tested independently. The browser exposes whether a voice uses a local synthesizer through `SpeechSynthesisVoice.localService`; enumeration alone is not proof that an installed voice actually speaks offline. Test audible output with external connectivity absent. Do not require English or bundle proprietary system voices without permission. Typing remains usable if no suitable local voice exists.

Primary references: [Service Workers specification](https://www.w3.org/TR/service-workers/#secure-context), [secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts), [local speech service indicator](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService).

### Packaging assessment

Prefer extending the existing content catalogue/verified installer and recovery contracts over adding a parallel synchronization daemon. Treat an offering as a versioned, complete bundle: stage and verify its full inventory, then activate it together so an old worker cannot be paired accidentally with new application assets. Preserve the application's published behavior and origin-relative paths; any Ark-specific build/profile needs explicit versioning and privacy regression checks. Reuse existing maintenance scheduling. Complete hashed bundles now use the centralized offering registry, verified acquisition and staged activation, with existing maintenance and recovery integration.


## Acceptance evidence — consolidated work, 2026-11-28

- Linux isolated review: **165 tests, zero failures/errors, one host-only skip**. Includes document application protection, verified offering installation/rollback, source repair transactions, service-log authorization/redaction, manifest behavior and signed software update transactions. The skipped published-app profile fixture passes on Windows.
- Browser fixtures at 390/1280: fresh local-HTTP app launch, key entry, medication suggestions, dictionary switches and settings persistence pass. No external requests occur before an explicit PING. One explicit mock acknowledgment per fixture passes. These are not physical-device disconnected acceptance.
- Receiver: nine tests pass, including malformed/probe rejection, aggregate-only schema, calendar boundaries, authentication and public-only CORS. Real browser sends to preproduction passed for both categories; production received no valid test sends. CORS-only Worker versions: production `ea0aff59-5dbb-4208-8507-bbff232f2927`, preproduction `3fcafcc2-dc1e-4421-b47b-68167f4aaffb`; preproduction receiving is disabled again. GET/HEAD return 405, OPTIONS 204 and invalid POST 400 from a browser. Some non-browser requests encounter upstream HTTP 403; do not mistake that for application request validation.
- Service Logs fixtures pass authorization, bounded output, wrap toggle and continuation indentation. Shared dialog movement, keyboard movement and resize controls pass browser tests. Grouped System controls passed live repeated-refresh verification. The real caretaker Logs dialog passed authorization, wrapping, native resizing and clearing on close.
- Prototype deployment was explicitly approved after automatic review blocked the combined write. The approved source, local offerings, grouped controls, credits and help are installed; API restart completed without rebooting the Pi. The app is the already-published release with documented Ark PING and explicit-entry-path profiles. The pending public Communicate website source was not published.
- vCard Bridge is excluded by the owner's later direction. PING must remain optional and explicit-only but work through the canonical public DEJ receiver from any connected origin; the earlier staged no-PING Ark profile is superseded.
- Live acceptance passed: local offerings launch from a fresh browser profile, medication suggestions, settings persistence, real local speech start/end, History/Favorites persistence, zero external requests during core use, corrected manifest start URL, stable grouped controls and actual log resizing. Complete cache restore passed for three offerings/13 files with zero network calls. Recovery export and mirror succeeded. Native speech completed; human audible quality confirmation is separate.
- Trusted HTTPS is disabled on the prototype. Ordinary LAN HTTP correctly reports an insecure context and no service-worker API. Do not claim PWA installation or use after leaving the Ark over HTTP. No certificate/security bypass was used.
- The remaining hands-on acceptance is a genuinely different/unused client with the Ark disconnected from upstream Internet. External-client-request blocking and fresh profiles provide automated evidence but are not represented as physical disconnection.
- Source changes and original notices are saved in the Ark checkout; unrelated uncommitted work is retained. No Git history reset, automatic branch pull, blanket commit or source push was performed.


### Validation of PING requests

Ordinary GET/HEAD/OPTIONS probes do not increment counts. The receiver requires the exact configured public endpoint, POST, JSON content type, at most 64 bytes and exactly one category field with an approved value. Extra/duplicate fields and malformed bodies fail validation. This validates protocol shape, not sender identity. No individual submission record or identifying token was added.

## Recovered Software & Utilities scope — 2026-11-29

### Cross-cutting acceptance requirements

- Configuration is a documented, self-documenting product interface. Every maintained format needs purpose, ownership, active location, field semantics, types, units, defaults, validation, privacy boundaries and update/recovery behavior. Use comments where supported and bundled schemas plus adjacent documentation otherwise. Generated state identifies its producer and is distinguished from editable configuration. Documentation and validation change together.
- The Data Ark is an automated appliance. After initial setup and resource/policy approval, routine acquisition, verification, updates, retries and recovery preparation require no regular caretaker action. Preserve browsing, meaningful progress, privacy and rollback. Ask for intervention only when a concrete unresolved or unsafe action requires it.
- [x] Add both principles to Architecture, Engineering and the administration configuration guide.
- [x] Apply them to the Personal Reference implementation: bundled descriptive schema, strict import validation, configuration export descriptions and automatic managed acquisition after approved import. Isolated regression run: 140 tests and 46 subtests passed; this is not live deployment acceptance.
- [ ] Audit existing configuration families against the full contract; a file inventory alone does not satisfy self-documentation. Reconcile field documentation with consumers before claiming universal compliance.
- [x] Verify private references on the prototype: 11 products, 10 configured PDFs installed, real manual validation, automatic acquisition, authenticated backup and hash-matching isolated restore with zero network calls. Household imports stay outside public packages. The KZ1O card has shipped; do not request physical access to it.

- [x] Move the existing Windows Kiwix reader from Technical Q&A into a distinct Software & Utilities collection; keep DEJ Software separate.
- [x] Implement OpenPGP client distribution and documentation with full installers, source/signature/key companions and mandatory host cryptography independent of selected reference content. Algorithm-specific/native-device acceptance gaps remain listed below.
- [x] Assess the exact candidate software and host-tool inventory from the recovered handoff before downloading optional collections. See [assessment](../20-Administration/SoftwareUtilities.md); candidates remain labelled, not represented as installed packages.
- [x] Assess platform/dependency metadata and reader/content relationships, plus a separate System Recovery collection; see SoftwareUtilities.md.
- [x] Review and propose the smallest Personal Reference Library extension using existing acquisition, version and backup mechanisms. The private implementation is deployed and tested on the prototype.
- [x] Implement and deploy shared dependency warnings and the private Personal Reference Library schema/import workflow; live authorization, import, acquisition, layouts and offline private restore pass.

Live inventory: GnuPG, gpgv, OpenSSL, SHA-256, tcpdump, rsync, curl, wget, tar, unzip, zstd, 7z, jq, lsof, strace, htop, file and Poppler are present. smartmontools, nvme-cli, lm-sensors, dig, traceroute, iperf3, ddrescue and SQLite CLI were not found. This is an inventory, not authorization to mark all candidate capabilities supported.

### Software collection implementation evidence

Gpg4win 5.1.2 full installer, corresponding source archive, detached signatures, publisher public keys, license notices, GNU Privacy Handbook with its illustration and GnuPG manual are locally packaged. Installer/source publisher SHA-256 values match; both OpenPGP signatures match the published fingerprint and Windows Authenticode is valid. Isolated disposable-key tests passed generation, encryption/decryption, signature/gpgv verification, private backup/restore and revocation. No real user keys were accessed and network key retrieval was disabled; this was not a physical upstream-disconnection test.

Mandatory cryptographic packages are included in stock profiles, the Debian provisioning adapter and the container definition independently of content selection. The prototype already has them installed. The missing Debian and Raspberry Pi OS repositories were restored on 2026-11-29 with official archives and installed scoped signing keys. Authenticated package-index refresh passed; no OS packages were upgraded. Linux bundle acquisition succeeded using isolated authenticated Debian sources and an empty package status; it did not change host repositories. No repository settings or OS packages were changed during the earlier collection deployment. The later source-only repair is recorded separately below.

Remaining acceptance/distribution gaps: The ordinary unprotected Curve25519 export edge case, macOS review, Android physical-device/full backup acceptance, dedicated bootable System Recovery selection and physical fresh-client disconnected acceptance. The implementation does not claim these passed. The reviewed catalogue is integrated with the existing maintenance, clone and recovery mechanisms.

### Additional platform evidence — 2026-11-29

Debian 13 ARM64 and AMD64 each passed clean offline installation and disposable signing/verification with Docker networking disabled. Complete 68-package snapshots include matching sources and signed metadata. The packaged ARM64 check/install script also passed on a clean network-disabled container. Archives were approved for publication and are published under `ark-debian13-openpgp-20261129`, with SHA-256 pins, matching sources and existing recovery integration.

OpenKeychain 6.0.4 passed APK and F-Droid publisher verification, clean Android 15 emulator installation, offline launch and disposable key generation with airplane mode enabled. The test emulator was stopped; no real user keys were used. Its upstream maintenance limitation is disclosed. Windows full installation, RSA-3072 generation/signing/encryption/decryption and exported-private-key restoration pass in a network-disabled sandbox. Follow-up testing narrowed that failure to ordinary exports of unprotected Curve25519 keys. Protected keys restore successfully; GnuPG mode1003 restores both protected and unprotected keys. The ordinary unprotected export failure remains a vendor-format limitation, with a tested documented backup path.

### Private references and configuration acceptance — 2026-11-29

Prototype source deployment backed up 40 selected source/test/document files under `/home/admin/personal-reference-deploy-backup-20261129-100217`; private references use admin-owned directory mode 0700 and database mode 0600. API restart succeeded, unauthenticated reads return 401, and 390/1280 live browser checks pass without script errors or overflow. Clearing caretaker access empties the private DOM. Ten configured document entries are installed; uncertain equipment identities remain explicitly unconfirmed. No private household records were added to public source/configuration packages.

The private backup restored 11 products/10 documents and all installed hashes to isolated storage with zero network calls. The resulting ZIP was 94,224,281 bytes. This supplements the isolated 140-test/46-subtest regression pass; it does not establish physical disconnected-client or shipped-card upgrade acceptance. Two initial Fujitsu failures were repaired only after checking exact-model provenance and publication/model identity, without bypassing PDF validation.

Configuration source ownership indexes now distinguish authoring input, generated state, release metadata, observed service examples and private state. Community policy field semantics and units are documented. Full legacy field-by-field schema/validation compliance remains an audit task; the existence of an index is not represented as completing it.

### Appliance maintenance corrections — 2026-11-29

The prototype had an empty `/etc/apt/sources.list` and only the Tailscale vendor source. Added documented Debian trixie/trixie-updates/security and Raspberry Pi trixie source definitions, scoped to the existing distribution signing keys. Original `/etc/apt` is backed up at `/var/backups/dataark-package-sources-20261129-132113`. `apt-get update` fetched authenticated indexes successfully. No package installation, upgrade, reboot, router change or networking-service restart was performed. This restores update discovery; it does not introduce unattended OS upgrades.

Daily private snapshot and retention passed on the prototype; the personal-reference ZIP is mode 0600 and approximately 90 MiB. Disabled-board backup-policy regression: 32 tests and 22 subtests passed. Configuration syntax audit parsed 149 JSON/YAML files under config, deploy/reference and deploy/platforms with zero failures. Syntax validity is not field-level contract compliance.

Generated-profile ownership regression: 42 tests and 16 subtests passed, including preservation after a failed export and refusal to follow symlinks. Live root export, subsequent normal-account export and public mirror all passed, each recording 1,409 assets and 174 map files. The known unregistered WikiMed archive remains a separate decision; it was not removed or silently registered. A first test invocation used the small RAM-backed `/tmp` and correctly hit the update staging-reserve guard; rerunning with the documented disk-backed test directory passed without changing product reserve checks.

Platform-profile documentation now defines every field against `deploy/bootstrap_platform.py`; JSON schemas are not inferred solely from supplied example values. Full legacy semantic validation remains distinct from syntax and ownership documentation.

## Additional related-chat reconciliation — November 29, 2026

Reviewed available recent messages from “Create Data Ark Compatibility Page”, “Chat Usage Status” and the separate appliance-shopping chat, plus the current Hardware & Deployment Compatibility Page. Chat/Page assertions are evidence to reconcile, not replacements for test records or new support commitments.

- [x] Recover the additional request for a hardware/OS/storage/distribution compatibility matrix and an evidence-based acceptance checklist.
- [x] Check existing VM evidence before scheduling another deployment. `Emulator.md` records an actual ARM64 QEMU guest with read-only real media, local article/map-range access and reboot checks. `FrozenBootstrapReplay.json` records the passed October 29 generic ARM64 software-phase replay, source `5b15cc6656d623e738ca9e143ecfb4e07c6e2024`, one invocation, zero manual installer corrections. This establishes bounded VM results, not Pi-radio/USB/power or native amd64 VM qualification.
- [x] Reconcile the physical clean-card/external-drive history: `PhysicalRecoveryReplay.md` records a fresh stock-OS bootstrap at `2245a6c` and a separate verified copy/switch/reboot on the external spare. `ReleaseAudit.md` identifies the recipient's original receipt as that same source and records later signed online updates and rollback acceptance. These records do not by themselves establish an untouched, entirely offline reconstruction of a boot card from only the surviving SSD.
- [x] Correct the compatibility Page against these records. Its “VM proposed”, “application updates unresolved”, “SD-only not baseline” and broad unverified-storage descriptions omit later evidence. Preserve the distinction between application, deployment and physical recovery acceptance. Its Pi-only opening and four-product test language also need reconciliation with Linux/server support and the owner's exclusion of vCard Bridge.
- [x] Map its 15 acceptance checks to existing evidence before proposing repeats: configuration divergence/conflict preservation; interrupted mirror publication; both replacement-media directions; seed-only recovery; preset/capacity/order/cancel/resume; update rollback/power loss; artifact/first-boot/CPU checks; further platform qualification; fresh-client offline use; and private equipment-document lifecycle. Record pass/fail/partial/not applicable by exact build and platform. Existing test results are not blanket support certification.
- [x] The equipment inventory in the retrieved appliance handoff matches the 11 imported product records. Purchasing candidates in the separate shopping conversation are not confirmed owned equipment and create no new Ark inventory or acquisition requirement.

Primary local evidence: [VM](../20-Administration/Emulator.md), [frozen replay](../20-Administration/FrozenBootstrapReplay.md), [physical replay](../20-Administration/PhysicalRecoveryReplay.md), [signed update/rollback](../20-Administration/ReleaseAudit.md). No new hardware support is promised by this reconciliation.

## Independent implementation and acceptance pass — November 29, 2026

The compatibility Page was corrected in place and read back; its hardware/OS/storage claims now distinguish actual generic ARM64 VM, clean-Pi, external-drive and signed-update results from unqualified combinations. All 15 acceptance checks are mapped in CompatibilityAcceptance.md.

Strict community/platform contracts, two bundled schemas and actionable malformed-input errors are installed on the prototype, preserving live policy values. The final fixed-destination allowlist regression exposed and corrected a README ordering error; 26 tests/29 subtests then passed. The wider isolated configuration/recovery/transaction/emulator/container/counter run passed 152 tests/103 subtests. Prototype source/helper hashes match, the board API remains healthy, and the missing software dashboard-publication helper is now present. Deployment backups are under `/home/admin/contract-deploy-backup-20261129-145458`.

A new COW ARM64 VM overlay verified current API/authentication/read-only guards and a changed boot ID. Real-service signed update, failed-health rollback, abrupt worker exit, recovery and preservation of configuration/credentials/network profiles all passed with ephemeral fixture signing keys removed. A current AMD64 image built successfully and passed actual offline HTTP/private-reference operations and recreation persistence with all capabilities dropped and no networking. The approximately 551 MiB image is a local acceptance build, not a public release.

Windows Sandbox follow-up distinguished unprotected ordinary Curve25519 export failure from protected-key success. All four protected export/import variants passed; mode1003 also restored the unprotected test key. Original key storage was unavailable during restore. Documentation and catalogue instructions now describe the tested GnuPG path and its version/interchange boundary; publisher binaries were not modified.

Usage JavaScript was re-encoded from Windows-1252 to UTF-8 without character/logic changes. Cache references were updated with backups; live 390/1280 network totals show valid labels without overflow or script errors. The syntax audit now covers 151 JSON/YAML files; full legacy semantic schema compliance remains explicitly incomplete.

## Caretaker appliance workflow — November 29

Ordinary equipment/manual management now uses forms rather than JSON: add/edit, upload/replace PDF, publisher source correction, manufacturer-page PDF discovery and explicit first-20-page model text inspection. Label photos normalize to metadata-stripped private PDFs in the existing versioned backup store. Tesseract reads labels locally with a 25-second, single-thread bound; extracted text is transient and the model needs explicit caretaker save. Five OCR packages installed on the prototype (24.5 MB; no upgrades/removals). Stock Pi and container package lists include OCR for new builds. Missing OCR leaves manual entry available.

23 reference backend tests passed, including private endpoint/origin checks, malformed inputs, discovery without link-following, failed OCR retaining the photo, and zero-network photo backup/restore. Real Tesseract plus Poppler passed a synthetic ABC1234 label and backup restoration. Full browser flow at 390/1280 covers equipment, manual upload, publisher source, PDF discovery/inspection, model review and clearing private text on lock. A physical novice walkthrough and arbitrary vendor catalogs are not certified by these results.

## Resumed checkpoint and subsequent encryption handoff

Completed the interrupted checkpoint first: `91fcb48` committed/pushed; 928 Python tests plus 343 subtests passed, one skipped; 37 JavaScript tests and the mocked 390/1280 personal-reference flow passed. Other repositories have local private working-file checkpoints and were not mixed into the Ark commit.

The subsequently accepted [family backup encryption/retrieval design](FamilyBackupEncryption.md) is now reconciled into Architecture, Bugout, Personal References, portable-drive requirements and the remaining list. Its FB01–FB14 acceptance matrix is pending. Current gaps include all-private manual management versus ordinary public reference access, legacy publicly accessible snapshot paths versus private family data, missing recipient/failure-policy UI, session-only decryption, explicit **Download as stored**, and independent private-content propagation choices. Do not mark these completed by the existing encryption worker or source-checkpoint tests.

## Public content clarification and first implementation slice

Owner clarified that appliance photos are not sensitive and that content on the Ark is public; anything confidential must be encrypted. Public reference GET routes no longer require caretaker credentials; changes still do. One-action registration of publisher manuals, supplied PDFs and label photos feeds the existing public library publisher, rejects stale data and preserves existing editions. Confidential backup declarations now require OpenPGP before copying. No password-only private folder migration was performed. Actual encryption of the legacy snapshot is waiting for a recipient public key. Focused backend/UI acceptance and remaining encryption work are recorded separately from the prior 928-test baseline.

Acceptance of the public-or-encrypted implementation: 939 Python tests plus 343 subtests passed (one skipped); 37 JavaScript tests and phone/desktop reference UI flows passed. Final clone/shebang/recovery checks passed 28 tests/6 subtests. On the prototype, anonymous reference inventory/PDF reads and rejected anonymous writes were verified; a GE dishwasher manual was registered by the existing publisher, exact public-file hashes matched, and its desired recovery record was mirrored. The existing 372,879,360-byte manuals snapshot remained unchanged and recipient key count stayed zero. No password-only private migration, default key or signed software release was introduced.


### Operational reliability — 2026-12-08

- [x] Diagnose and complete the failed map retry: installed December 8 map, retained predecessor, real HTTP 206 PMTiles header, zero failed systemd units.
- [x] Implement and isolate-test source failure continuation, persistent bounded retry cadence, worker restart detection, caretaker retention, journalled cleanup, storage/incident reporting and critical-operation restart guards. See [acceptance evidence](OperationalReliability.md).
- [x] Make the activity notice collapsible without bypassing mutation locks.
- [ ] Complete legacy retention classification, unified appliance-cycle reporting, policy approval for unattended software/OS/reboots, and physical cold-boot/soak acceptance. No encryption implementation was begun.

- [x] Final warning resolution: SS-4 pair and six 2026 tax editions installed with previous years retained; truthful source identification restores five CDC checks; obsolete source/job observations retained as history; zero live health warnings. Final regression: 962 tests/347 subtests, plus browser/Node checks. Approved large-ZIM retirement policy preserved.
