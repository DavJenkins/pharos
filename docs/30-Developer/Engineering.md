# Engineering behind the Ark

*Companion to [What the Ark can do](../10-User/FeatureCatalogue.md) · Architecture and design*

The collection tells you what the Ark holds. The feature catalogue tells you what people can do with it. This chapter describes the less visible engineering that makes those capabilities possible: how the Ark represents intent, protects working content, handles interruptions, preserves open access and prepares to reproduce itself.

These are distinctive combinations and design decisions in this project, rather than claims that the underlying algorithms or techniques were invented here. Recovery validation and its acceptance criteria are documented separately in [Recovery validation](../20-Administration/RecoveryValidation.md).

## Architectural principles

**A human must be able to maintain the appliance without AI.** Failures must be discoverable, retained in bounded local history and described in terms of the affected function, known cause, impact, automatic recovery and specific caretaker action. Link warnings to offline troubleshooting and the relevant logs. Distinguish failure of reporting from health of the appliance itself; do not hide an exception as healthy, endlessly connecting or unexplained stale data. Keep diagnostic reporting independent enough to expose a broken status endpoint. Record transitions and recovery without flooding repeated polls. Home Assistant is optional, not the only place a failure can be discovered. A repair is incomplete until its permissions, functional checks, recovery instructions and regression evidence are recorded. AI may assist development; it must never be an operational dependency.


**Configuration is a documented product interface.** Every maintained configuration format must explain its purpose, scope, owner, active location, version, fields, types, units, allowed values, defaults, validation, privacy handling and update/recovery lifecycle. Provide meaningful names, descriptions and examples where the format permits them; use a bundled schema and adjacent documentation where comments are unavailable. Generated state must identify its owning process and must not be presented as a file the caretaker should routinely edit. Unknown fields and invalid values must produce actionable errors, not hidden behavior. Adding or changing a configuration contract requires updating its documentation and validation together.

**The Data Ark operates as an automated appliance.** After initial owner setup and explicit resource/policy approval, routine acquisition, verification, maintenance, safe activation, retries, version retention and recovery preparation should run without recurring caretaker work. Show meaningful activity and preserve browsing while work runs. Request intervention for unresolved identity, blocked sources, unsafe/conflicting changes or destructive actions, with a concrete way to resolve them. Do not add approval screens or manual steps where existing authorization and verification already suffice. Automation must preserve privacy, access boundaries, rollback and validation; it does not authorize unverified replacements or sharing household configuration.


## 1. Configuration describes the appliance, not just its settings

The public authoring project describes collections, their presentation, sources and acquisition policy. A card's existence, artwork, links and registered assets derive from that configuration. The community card has its own visibility option. Personalization can describe vehicles, jurisdictions and destinations without putting those choices into application code.

The authoring project is split into readable files and folders rather than requiring a person to maintain one enormous YAML document. The runtime compatibility manifest is assembled from that project; private household tasks are excluded from public exports. Generated pages and indexes are outputs of the configuration, rather than a second independently maintained inventory.

**Why it matters:** a replacement drive can inherit the intended library even when the files themselves are absent. The same description supports presentation, management and restoration.

See [Modular configuration](../20-Administration/ModularConfiguration.md) and [Configuration reference](../20-Administration/Configuration.md).

## 2. Extension types use a documented contract

Content types are registered through a shared type registry. Built-in and additional types use the same defined interface for their handlers; a new kind of resource does not require another special case scattered through the dashboard.

The public configuration selects supported handlers and supplies data. It does not become an unrestricted container for executable Python. Adding executable behavior remains a deliberate software installation and review step.

**Why it matters:** extensibility remains understandable without giving a public configuration editor arbitrary command execution.

See [Architecture](Architecture.md) and [Configuration reference](../20-Administration/Configuration.md).

## 3. Configuration editing is a publication transaction

The browser editor separates public reading from authorized writing. File and section selection, syntax coloring and validation make the authoring project inspectable without a caretaker password.

Publishing uses revision checks, validation, worker coordination and retained snapshots. A stale editor cannot silently replace newer configuration; concurrent maintenance and unexpected source edits are handled as conflicts rather than overwritten. Private rollback material stays outside public downloads.

Portable recovery projects are fresh projections of the saved public configuration. Each export builds its generated snapshot in temporary storage, consumes it while it exists and removes it afterward. An old generated snapshot cannot block a later policy change or recovery export. Hand-edited authoring files retain their separate revision and manual-edit checks. Export failures return their underlying cause, and source-policy changes roll back rather than reporting a successful save without its recovery copy.

**Why it matters:** configuration is operational state. Saving it must preserve a working appliance, not merely write a text file.

See [Modular configuration](../20-Administration/ModularConfiguration.md).

## 4. Updates protect the last usable copy

Acquisition is a staged operation: queue, download or resume, verify, activate, refresh the reader and finish. Worker locks serialize conflicting work. Activation checks the reader catalogue before retiring the prior archive; configuration changes during a worker's snapshot can prevent unsafe activation.

Removal uses the same coordination and a journal: stage the registered file, update its selection and catalogue, then complete deletion after commit. Retained source records distinguish deliberately removed content from content that should simply be fetched again. Interruption recovery examines the removal journal before ordinary work resumes.

**Why it matters:** a failed transfer, failed publisher check or interrupted removal should not casually destroy the last working library.

See [Library management](../20-Administration/Library.md) and [Architecture](Architecture.md).

## 5. Publisher checks distinguish freshness from availability

Check intervals mean “look for a publisher change,” not “a new edition will exist.” The system records last checks, next due times, changed sources and failures separately. Reviewed discovery rules can follow predictable dates, years and filename patterns rather than assuming every publication has a permanent URL.

A failing source does not invalidate the saved copy. Human-captured files establish their own identity, edition and checksum baseline, so a successful import can resolve an acquisition gap without pretending future automatic updates are guaranteed.

Publisher warnings lead to actions in Manage Library. A caretaker can prepare a candidate on the Ark, inspect its verified identity and comparison, then install it or keep the installed edition. Preparation does not replace the working copy. Requests name registered assets and a fixed decision; the privileged worker resolves publisher locations from configuration rather than accepting a caller-supplied URL or command.

Adapters handle regional map extraction, the paired FCC source/database build, supported PDF publications and attributed HTML snapshots. Year-specific publications receive distinct catalogue entries and local links, so accepting a new tax year does not hide the previous one. Replacement transactions retain previous content and keep configuration recovery checkpoints in private system storage. A source or installed-file change invalidates an outstanding approval.

The worker persists its latest job per asset and reports transfer, verification and elapsed progress. It serializes review work with content maintenance; this is not a waiting-job queue or a browsable job-history interface. On exFAT media, map extraction uses Linux-system-drive scratch space and a resumable source-range cache before verified publication to the library. Memory and runtime bounds protect the appliance while it prepares large archives.

**Why it matters:** an offline archive needs honest provenance and freshness information, not a binary online/offline label.

See [Source availability checks](../20-Administration/SourceChecks.md) and [Browser capture](../20-Administration/BrowserCapture.md).

## 6. Browser capture validates content before installation

The capture extension bridges a publisher page that works interactively and an importer that must place files consistently. Pi Chromium can use a narrowly scoped native helper; the desktop workflow can pair through SSH.

The importer validates selected supported downloads, maintains source records and indexes, and retains the previous bytes outside the public tree when replacing material. It is not an indiscriminate browser-download mirror or a route for publishing completed private forms.

**Why it matters:** a person can supply the missing browser interaction without becoming responsible for the Ark's internal file layout.

Publisher-hosted HTML introductions can be retained as attributed, checksummed snapshots when an old PDF URL is no longer usable. Their recipe preserves the captured text, source URL and capture time. A caretaker can compare the current publisher page with the saved copy and record an unchanged review tied to that copy’s hash. This advances a review deadline without downloading, rewriting or claiming byte-for-byte automatic verification of the publisher page. Missing or changed local bytes invalidate the acknowledgement.

See [Browser download capture](../20-Administration/BrowserCapture.md).

## 7. Recovery preserves intent across two replaceable halves

The design treats the system medium and content medium as separately replaceable. Public configuration mirrors, source checkpoints, software-baseline information and content profiles accompany the recovery tools. A populated content drive and a configuration-only seed are both meaningful inputs.

The stock-Pi setup path turns a supported running Debian-based Pi into an Ark through explicit setup steps rather than requiring a clone of the original system image. Device-specific private identity is separate from the portable public description.

The coordinator uses platform profiles for the Pi and generic Debian 13 ARM64/x86-64 LAN machines. Read-only discovery binds reviewed roles to hardware identities; LAN profiles retain the host’s existing network configuration and network manager, including systemd-networkd; they do not require NetworkManager or install a hotspot. Architecture-specific PMTiles and Kiwix pins prevent shipping the source machine's binaries indiscriminately. See [Platform flavors](PlatformProfiles.md).

Drive replication adds a capacity-aware file-copy plan rather than a block image: configuration only, whole collections that fit, or all public content. The exact reviewed plan binds public configuration, source revision, selected file sizes/timestamps and destination UUID. The terminal worker protects backing disks, coordinates with content workers, checks partial prefixes before appending and records SHA-256 verification receipts. Its portable catalogue includes only verified copied payloads, while its recipe preserves full restoration intent. See [Clone a content drive](../20-Administration/CloneDrive.md).

**Why it matters:** the desired end state is understandable and reproducible, rather than existing only as the accidental contents of one working machine.

Validation records cover [clean generic ARM64 installation](../20-Administration/CleanBootstrapTest.md) and [frozen-kit replay](../20-Administration/FrozenBootstrapReplay.md), including package installation, services and reboot checks. Physical Pi acceptance is documented separately.

**Acceptance boundary:** these mechanisms do not yet establish dependable two-way regeneration. Fresh-system, spare-media and interruption acceptance remain required.

See [Paired-media recovery](../20-Administration/PairedRecovery.md), [Stock-Pi setup](StockPiSetup.md) and [Recovery validation](../20-Administration/RecoveryValidation.md).

## 8. Restoration is a persistent capacity-aware plan

None, Minimal, Recommended and Full presets are evaluated against the saved selection and destination capacity. Planning includes installed size, temporary staging, growth, update headroom and a free-space reserve. Unknown sizes block approval instead of counting as zero.

Dependencies precede their dependents, small independent packages can run before large ones, and indexes run last. Approval is tied to the reviewed plan's identity. The persistent queue supports pause, cancellation, retry and resumption; the worker rechecks capacity before and during work.

**Why it matters:** restoring onto a smaller drive can be a deliberate useful subset, rather than an all-or-nothing download that fills the disk halfway through.

See [Capacity-aware restoration queue](../20-Administration/RecoveryQueue.md).

## 9. Networking protects the path used to administer it

Hotspot, upstream Wi-Fi and Ethernet have distinct roles. The API relies on trusted peer information from the loopback-bound Apache proxy, and guarded changes consider the access path in use.

Radio roles are resolved through persistent adapter identity rather than trusting that an interface name always means the same physical radio. Assignment changes have a confirmation window and rollback; the built-in adapter provides a fallback when the preferred USB radio is absent at startup.

Per-device internet pass-through is separate from local reading. Turning it on for one visitor does not silently open upstream access for everyone.

**Why it matters:** deliberate isolation and adapter changes need not mean losing the controls needed to reverse them.

See [Architecture](Architecture.md) and [AP welcome portal](../20-Administration/Portal.md).

## 10. Open reading and privileged operations have separate boundaries

The shared caretaker prompt is requested when an operation needs it, with an optional bounded authorization cache. Cache time is visible and can be cleared. A fresh-entry path exists for sensitive operations that must not reuse cached authorization.

The API delegates privileged actions to fixed-scope helpers with validated inputs and installed permissions. Linux terminal credentials, integration tokens and caretaker authorization serve different purposes. Read-only public distribution does not imply anonymous shell access or writable media shares.

**Why it matters:** protecting shared state does not require putting every reader behind an account.

See [Architecture](Architecture.md) and [Administrator guide](../20-Administration/AdministratorGuide.md).

## 11. Observability is layered and bounded

Basic operation outcomes remain available without enabling verbose Debug. Debug adds diagnostic stages and controls a separate rotating portal metadata capture. Bounded local records provide context without treating unlimited packet capture as the default.

Health reporting uses stable problem fingerprints so integrations can recognize an ongoing issue rather than announce the same fault on every poll. Support reports assemble build identity, system state and relevant diagnostics; credential stores and private household files are excluded, with recognized secrets redacted. A person reviews and sends the report.

**Why it matters:** useful evidence survives long enough to investigate a failure without making diagnostics an unbounded storage or disclosure mechanism.

See [Architecture](Architecture.md) and [Source and handover](../20-Administration/SourceAndHandover.md).

## 12. Visitor estimates do not require a visitor identity system

Web page views and file deliveries are counted separately. Daily unique estimates use salted digests with short retention. The all-time estimate uses a fixed-size HyperLogLog structure, rather than retaining an indefinitely growing list of visitor addresses.

The estimate measures observed addresses, not verified people: address changes, shared addresses and traffic outside the measured web path affect interpretation. Connected-device observations and historical web activity remain different measurements.

**Why it matters:** the Ark can show whether it is useful without adding reader accounts, tracking cookies or an ever-growing raw visitor registry.

See [Usage monitoring](../20-Administration/Usage.md).

## 13. Integration events can survive missed delivery

Collection/configuration changes have a bounded journal and operation identity. Home Assistant receives events while polling provides a fallback. Consumers can persist cursors and deduplicate operations; a journal gap is detectable rather than silently represented as complete history.

Bug-out controls have their own integration-token scope. Event handling avoids feedback loops and does not depend on Debug being enabled. Delivery is not claimed to be exactly once; consumers must tolerate repeated events.

**Why it matters:** another appliance can act on Ark changes without assuming every network request succeeds at the first attempt.

See [Architecture](Architecture.md) and [Household bug-out backups](../20-Administration/Bugout.md).

## 14. Anonymous participation has recoverable personal control

Community posts use public permalinks. An author's private deletion capability is carried in a bookmarkable URL fragment, while the server retains a hash of the deletion code. Opening that link previews the action; it does not immediately delete a conversation.

Caretaker edits are marked. Restore operations validate the backup, provide a preview, check for stale state and retain a safety copy. Markdown and banner variables are rendered through constrained paths; code and link destinations are not treated as greeting-variable substitutions.

**Why it matters:** useful local collaboration can avoid mandatory accounts while retaining authorship controls, visible moderation and deliberate restoration.

See [Community board and announcements](../20-Administration/CommunityBoard.md).

## 15. A software test Ark can borrow the real collection safely

The desktop ARM64 guest has its own operating-system disk, runtime databases, credentials and loopback-forwarded services. It mounts the real media through a read-only share and a read-only guest mount, so a second full copy of the collection is unnecessary.

A separate guarded application entry point rejects physical-network, media-restoration and household mutations. The emulator can exercise real archive pages and map byte-range delivery without pretending to emulate Pi radios, USB behavior, captive-portal clients or physical power failures.

**Why it matters:** realistic software experiments become possible without treating the working appliance or its media as disposable test fixtures.

See [Desktop ARM64 test Ark](../20-Administration/Emulator.md).

## 16. Software changes are signed, journaled transactions

Format 2 extends the signed inventory to explicit maintenance-tool, privileged-helper and service-unit destinations. It does not permit arbitrary root paths or installation hooks. Root-owned files retain root ownership; service changes reload systemd; rollback restores their exact previous bytes and modes. Changed dashboard templates regenerate the page from the recipient’s configuration, with the prior generated pages included in rollback.

Publisher-signed review hashes distinguish known local software customizations from unknown edits. An exact reviewed hash is checked before staging and again after quiescing the API; a later edit invalidates the approval. Initial enrollment covers all supported existing destinations. It cannot be repeated to erase drift. A successful transaction records the reviewed and installed hashes in its receipt.

Changing an original verifier’s trust boundary requires a separate, root-authorized signed transition. The transition pins the old verifier, new verifier and existing receipt hashes, retains recovery copies and never replaces the baseline. This prevents an application-only package from quietly acquiring broader root authority through import side effects.


The software updater separates public release discovery, caretaker authorization, root-owned signature verification and a fixed systemd worker. The release-signing key is independent of the caretaker password. A package is an explicit file inventory, not an executable installation script: platform, base revision, dependency lock, schema and local-file hashes must match before installation begins.

Help's update page can download a published signed software package directly on the Ark and pass it to the same verifier used for an uploaded package. Downloading and verification are separate from the caretaker's installation confirmation. A bootstrap/recovery kit is not an in-place software update, and an unsuccessful release check is not evidence that the installed software is current.

The worker snapshots affected software and build metadata, writes a durable transaction journal, and stops the API before replacing files. Health failure restores the prior files and identity. An interrupted transaction is restored before the API starts at boot, with health verification deferred until services are available. A transient root-owned runtime marker separates a legitimate update restart from boot recovery; it disappears on reboot. Schema, dependency, OS, network and privileged-helper changes are deliberately outside this first software-only package contract.

**Why it matters:** an offline, already acquired update can use the same verification path as an online release, while the content drive, personalized configuration and credentials remain outside the update payload. Recovery is part of the transaction rather than an instruction to reinstall after a failure.

Acceptance includes real API stop/start, automatic rollback of an invalid API release, an interrupted worker process, restore-before-startup and post-recovery checks in the disposable ARM64 QEMU Ark. Physical-media and schema-migration acceptance remain separate.

See [Software updates and maintenance](../20-Administration/SoftwareUpdates.md).

## 17. Deployment repeatability is tested, rather than assumed

A normal import can trigger web publication, so a live-only correction is insufficient: the deployment source must retain it too. Shared status, capture styling, library contrast, branding links and backup actions are kept in the source used by subsequent publications.

The release audit runs the actual deployment script in a private mount namespace. Its source and web paths point to an isolated checkout and staging destination, with the real content mounted read-only. Assertions verify the expected interface contracts after deployment. Read-only HTTP checks exercise local landing-page destinations, actual Kiwix entry pages and representative reader resources. Anonymous mutation requests verify caretaker boundaries without performing destructive actions.

The bootstrap kit carries a validation record tied to its exact source revision. The record distinguishes web deployment and reader checks from clean-OS installation and physical-media recovery tests. See the [validation report](../20-Administration/ReleaseAudit.md).

Python regression runs measure both executed lines and branches across the application, tools and deployment code. Test dependencies are isolated from the appliance runtime. Network unit fixtures use temporary role settings rather than private live-host files; privileged subprocess integration tests run separately. Coverage is evidence about exercised code paths, not a substitute for physical-media, browser or interrupted-operation acceptance. Reproduction commands are in [Reliability acceptance tests](../20-Administration/AcceptanceTests.md).

## 18. Hardware attribution follows observed hardware

“Powered by Raspberry Pi” is conditional on the machine’s reported device-tree model. A missing identity, generic ARM board or QEMU/server identity does not receive the badge. Platform capability discovery and this presentation check serve different purposes: choosing a compatible installer profile does not by itself establish hardware branding.

## 19. A system card can carry its own library and establish a new owner

A capped, preallocated ext4 image on the system card provides an independent content filesystem without an external disk. The grow operation verifies the recorded inode/device, mounted loop backing file and filesystem type before extending storage online. It preserves at least 10 GiB of system headroom and never shrinks or formats an existing library. The physical test card expanded from 4 to 80 GiB with all sample hashes preserved.

Recipient preparation separates software/content from the identity of the person who prepared the card. At recipient boot it replaces the hostname, machine/Ark identity and SSH host keys and removes the provisioner authorized keys. A four-digit pairing code gates first-owner setup through the browser; a root-owned, serialized helper persists failed attempts and a one-minute cooldown after five failures. Successful enrollment consumes the code and installs separate caretaker and Linux admin passwords. Root remains locked, with direct root SSH disabled. The local setup prompt dismisses itself if browser enrollment completes.

**Why it matters:** a prepared card can demonstrate the Ark offline, headless and without an external content drive or an activation service. A short pairing code establishes initial ownership without requiring a long transfer secret.

Physical acceptance exercised reboot into recipient setup, browser API enrollment and cooldown from a desktop on the LAN, new identity, password-based admin SSH, rejection of the old provisioning key, and healthy services. A real pseudo-terminal test verified prompt dismissal. This is distinct from a phone-over-hotspot client check and from an uninterrupted fresh-OS bootstrap replay. See [system-card library and recipient setup](../20-Administration/SystemCardLibrary.md).

### Guided provisioning across storage and ownership layouts

The same installation launcher performs discovery, storage selection, plan review and approval without requiring a copied command. Its saved site choices and installation journal bind resumption to the approved settings. A browser builds a portable card-preparation package; local Windows and Linux writers require explicit disk identity and erase confirmation and verify a pinned official OS image. A persistent first-boot service builds the Ark, installs only the fixed sample selection, prepares recipient enrollment and powers off on success. Initial installation needs internet; the prepared recipient appliance can start offline.

Recipient preparation covers managed full-library, system-card and LAN installations. It checks for inherited integration credentials and certificates, requires personal-file review, and generates a private printable welcome sheet. The running identity remains unchanged until the next boot. Public configuration does not carry passwords or private keys.

Library storage handover separates adopting a populated drive from replacing a missing drive. Adoption compares public configurations and verifies available recorded checksums without executing drive-provided code. Replacement retains the desired collection and optionally copies an available original before switching. A root-private journal snapshots configuration and the UUID mount selection before activation; failed or interrupted activation restores them. The management API does not depend on a successful library mount, so a missing drive can be diagnosed and replaced from the browser. Approved actions and outcomes enter the collection lifecycle feed for Home Assistant.

The provisioning regression suite passed 138 tests and 11 subtests on Linux. Four additional private-mount-namespace scenarios exercised real ext4 adoption, injected mount-failure rollback, empty replacement with a missing original, and copying an available original. These isolated tests formatted only temporary sparse images. The card writer's next physical replay remains part of media acceptance; an imaging success is not presented as a completed recipient appliance.

## 20. The library application can run independently of host administration

The Docker deployment separates public media, public configuration, durable application state and private credentials into distinct mounts. Its web/API process and Kiwix reader run as a non-root user without Linux capabilities, host networking, physical devices or the Docker socket. A foreground supervisor starts and stops the processes together and refreshes the configured reader set as media changes.

The same browser-facing address serves the dashboard, documents and Kiwix. The reader proxy streams bytes and preserves range responses needed by large archives and maps. Public file routing permits configured assets and the public-directory policy; it does not turn the entire mounted drive into an unrestricted private-file share. Container recreation retains the board, banner, caretaker record and public collection in their persistent storage.

Capability reporting distinguishes a container from a hardware appliance. Host network, disk and software-changing operations are rejected explicitly; absent systemd or Wi-Fi is not reported as a broken appliance. Configuration reload validates the mounted YAML and retains the last working manifest after invalid edits. [Container deployment](../20-Administration/Container.md) describes the operating boundary and host workflow.

## 21. First-owner setup follows the trust boundary, not the delivery format

Prepared cards and appliances can defer password selection to a browser with a private, single-use pairing code. Trusted local installers and a Docker host terminal establish credentials directly. A shared welcome-sheet template renders public channel guides and private code-bearing sheets; distribution text lives in `config/distribution-channels.json`. Public generation rejects private-code output inside documentation or website directories. Windows and Linux card writers consume the same self-contained welcome template packaged from the kit’s committed source, including its approved branding and card outline. Clones establish a new identity and setup authority instead of inheriting the sender's credentials.

Incorrect code submissions are logged locally and enter a bounded durable security journal before any Home Assistant delivery is attempted. Alerts preserve their original timestamp and stable event identity, survive reboot, and expire after 30 days. Cooldown bursts aggregate by minute. A caretaker acknowledgement changes local warning visibility without discarding pending delivery. Background retries run within the existing worker; immediate delivery is attempted on receipt when an outbound integration is configured. See [setup security](../20-Administration/SetupSecurity.md) and [first-start guides](../10-User/FirstStart.md).

## 22. Private remote access is an owner-controlled host capability

Tailscale support is optional and disabled until a caretaker explicitly connects the host using their own account. System > System > Remote access and the compact connection indicator share the same dialog. Public status exposes only enabled/connection state; the address, key expiry and enrollment link require caretaker authentication. Unconfigured/off access adds no persistent warning.

The API dispatches a strict operation/confirmation payload to a root-owned fixed-scope helper. Connect runs an asynchronous systemd job, installs the stable vendor package on supported Debian/Pi OS hosts only if needed, and preserves appliance DNS and the normal default route. It accepts no remote subnet routes and advertises neither a subnet nor an exit node. Disconnect and removal are delayed briefly so the HTTP request can be acknowledged. Removal logs the node out; retirement in the owner's Tailscale console remains separate.

Initial provisioning installs the control helper and a no-arguments sudo rule; it does not enroll the appliance or start Tailscale network activity. Containers retain host-owned networking. Recipient preparation refuses retained Tailscale state rather than copying the provisioner's identity into another owner's card. The guide documents reconnect, key expiry, account ownership and the limits of remote access when upstream connectivity is absent.

See [private remote access](../20-Administration/RemoteAccess.md), `app/routers/remote_access.py`, `tools/remote_access_helper.py`, `deploy/install_remote_access.py`, `app/static/assets/js/remote-access.js` and the remote-access and recipient regression tests.

## 23. Routine publisher updates complete without a comparison decision

The publisher worker uses the registered acquisition adapters to download, verify and install supported document, map and FCC updates automatically. Exact byte equality acknowledges a check without replacing content; equal extracted text alone does not discard diagram or layout changes. Dated publications receive separate entries alongside the previous year. Unsupported formats, invalid candidates, source failures, paused/pinned policy and storage constraints retain the working copy.

Verified candidates already staged by the older review workflow are reused when their source revision and installed-file identity still match. Existing transaction backups and rollback protect activation. A busy scheduled pass exits normally rather than advertising a failed system service; later passes retry. A shared read-only activity endpoint exposes current progress and actual worker-lock state. Dashboard and library activity panels stay visible, disable conflicting mutations, and retain a reconnecting indication during status loss. Root-side locks remain authoritative across clients.

## Maintaining this chapter

Keep this document focused on implemented mechanisms and the design reasoning behind them. Add source-specific contracts and operational instructions to the linked developer/admin guides. Record acceptance results in the validation documentation. The companion feature catalogue remains the account of what these mechanisms let people do.


## Architectural requirement: local DEJ Software distribution

All DEJ Software offerings must be distributed through the Ark's centrally configured DEJ Software collection, including complete locally served browser applications and permitted installation packages, documentation, notices and version metadata. A website link alone does not satisfy availability. New offerings must fit the same registry and content maintenance/update/backup/recovery contracts. Preserve each application's privacy guarantees and optional-service independence. Communicate must launch on a fresh client with the Ark disconnected from the Internet, without prior caching or PING. Local HTTP application use, client speech, service-worker caching and installability require separate acceptance evidence. See [Codex punch list, item 7](CodexPunchList.md) for the current inventory, distribution constraints and outstanding acceptance criteria.


## Vehicle identification in Personal References

Vehicle identification extends the existing equipment/document service rather than adding a separate vehicle database. Product `type` and optional `vin` survive configuration preview/approval and reference backup/restore. Unsaved photo analysis is caretaker-authorized, bounded and local; selected photos become existing versioned label PDFs only after Save equipment. The client guards asynchronous lookup/OCR results with both the caretaker-access epoch and a form generation, and clears selected files and transient results on Lock now. Identification sends only the explicitly confirmed VIN/year to the fixed NHTSA vPIC endpoint. Partial results remain reviewable, not verified identities. Manual year/make/model entry remains available without OCR or Internet.

`vehicle-manual-finders.json` supplies validated official HTTPS selection pages. The finder is not an exact PDF match. Saving managed manuals still requires the existing PDF validation/applicability workflow; supplying a PDF uses the existing immutable document store. The registry joins the fixed software-update allowlist. No personal vehicle catalogue entries are introduced. See [Personal References](../20-Administration/PersonalReferences.md) for the field contract and operating procedure.


## Dashboard publication recovery

Archive maintenance persists `publication_pending` before source-status checking and dashboard deployment. The flag survives a failed child process and is carried into the next cycle even when no archive check is due; a legacy interrupted `running` cycle also requests publication. It clears only after both child commands succeed. The cycle's final successful outcome and last-success timestamp follow this boundary. Regression coverage injects a publication failure, reloads its persisted state, retries with no due archive work, and checks that a subsequently clean cycle does not republish unnecessarily.

The artwork validator distinguishes a damaged Python decoder cache (`bad marshal data`) from invalid image bytes, without accepting either as valid artwork. Ordinary unsupported/corrupt images remain rejected. See [damaged Python cache](../20-Administration/Support.md#damaged-python-cache-reported-as-artwork-failure) for the caretaker repair procedure.


Archive activation accepts exactly the original `['*.zim']` Kiwix command or the Ark catalogue configuration `['--customIndex=/data/.dataark-reader/catalogue-index.html', '*.zim']`. For the latter, the catalogue file and its parent must not be symlinks and the file must exist. Existing reviewed entrypoint and SSD mount checks remain mandatory. Arbitrary extra arguments, other custom-index paths, changed entrypoints and incorrect mounts are still rejected. This reconciles the updater with the already installed custom catalogue instead of changing container configuration to satisfy an obsolete check.


## Bounded Pillow cache recovery

`tools/cache_recovery.py` runs in the privileged library-maintenance worker, not in public HTTP handlers. Its fresh-process PNG/WebP probe adds no periodic daemon or content scan. Only an observed bad-marshal failure activates a bounded package-cache inventory (at most 500 modules, 8 MiB per file and 64 MiB total). Candidate paths come from installed Pillow metadata, not traceback text or requests. The verified source bytes themselves are compiled, avoiding a second source read between digest verification and compilation; CPython checked-hash bytecode is validated by a fresh functional decoder probe. Ownership/mode are retained and the repair latch is fsynced before bytecode replacement. Any interrupted attempt spends the budget and requires investigation.

The root-owned latch is independent of the bounded lifecycle feed; pruning event history cannot authorize another repair. Recurrence stays blocked even if a subsequent import appears healthy. Explicit root acknowledgement requires a healthy probe and preserves bounded prior evidence. `software.cache_recovery` is a root-cause health issue for System/HA, suppressing related generic update/service duplicates. The existing lifecycle feed carries opened/resolved events and survives HA downtime. Journal delivery failures do not prevent a verified repair; unreadable repair state fails closed. No HA configuration or credentials are changed.
