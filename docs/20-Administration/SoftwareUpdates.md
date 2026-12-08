# Software updates and maintenance

Home Assistant receives pending and completed update events through the existing durable lifecycle feed. Signed Ark updates include release/revision information and rollback outcomes; content changes and OS package transactions are also covered. See [Home Assistant update notifications](HomeAssistant.md#pending-and-performed-updates). Notification monitoring does not enable automatic installation.

[Check for updates](/config/updates.html) is available from Help. It reads official Pharos software releases on GitHub when requested. Anyone can inspect availability; no caretaker password is needed to read version information. Checks are cached for one minute, do not execute downloaded code, and do not install or download a kit. Preview releases are opt-in. Documentation releases are excluded.

![The software-update page shows the installed build and offers a separate preview-release option. Build identities and dates vary.](../assets/screenshots/software-updates.jpg)

The installed build revision, branch and local publication time identify the running software. The checker compares published source revisions using local Git history when possible. A development build containing a published release is reported as ahead, not offered the old kit as an upgrade. Missing Git history or incomparable revisions produce an explicit comparison warning. An unavailable check never means “up to date.” The last successful result can be retained within the running service; restarting the service clears that cache.

## Three distinct updates

- **Ark software:** dashboard, API, maintenance tools, service definitions and bundled documentation. Configuration migrations may be needed.
- **Library content:** publisher editions, collections and map packages. Manage Library owns these schedules and downloads, independently of software releases.
- **Operating system:** Debian packages, security patches, kernel, firmware and drivers. These have their own package sources, compatibility checks and restart requirements.

Bootstrap/recovery kits and signed software-update packages are separate downloads. Running a kit's provisioning script against a working Ark is not the software update workflow. Use Help's caretaker-authorized **Install a signed software update** workflow instead. A bootstrap archive will be rejected there. Published `software-YYYY.MM.DD` releases are distinguished from `bootstrap-YYYY.MM.DD` releases; both may have a `-preview.N` suffix.

## Software-only installer

Select **Check now**, review the published release, then select **Download and verify on the Ark**. Caretaker authorization starts the download directly on the Ark; no desktop download, file transfer or upload is needed. The page shows download size, percentage and signature/compatibility verification. Refreshing the page restores the current progress or verified package. Preview releases require explicit opt-in, and bootstrap/recovery kits cannot be selected as software updates.

After verification, review the release and file/removal counts, then select **Install verified update**. Downloading and staging do not change running software. Installation asks for caretaker authorization on demand, confirms the restart, and queues a fixed root-owned systemd worker so the browser connection can close safely. The page reconnects to show completion or rollback.

**Install a package already downloaded elsewhere** retains the offline upload path: choose a signed `.tar.gz` package and select **Verify and stage**. Both acquisition paths use the same signature, platform, base-revision, local-edit and rollback checks. No extra root permission is granted for downloading.

Downloads accept only an explicit published software tag from the official repository, re-read its release metadata, enforce its declared size and the 256 MiB limit, and verify the GitHub SHA-256 digest when provided. HTTPS redirects are restricted to GitHub's release hosts. The package is then handed to the existing root-owned signature verifier; an internet download never substitutes for signature verification. An interrupted service marks the partial download as interrupted, removes its partial inbox file and offers an explicit retry. It never treats partial bytes as a verified package. Home Assistant receives download, verification and failure lifecycle events through the existing feed.

![Illustrative verified-package preview: review the file counts before the separate Install staged update action. This example is not a published release.](../assets/screenshots/software-update-staging.jpg)

Signed format 2 updates application Python, maintenance tools, frontend JavaScript/CSS, configuration-page HTML, fixed public pages, handbook source/rendered pages, and an explicit allowlist of root-owned helpers and service units. Helper and unit updates retain root ownership and are backed up and rolled back with the application. Unit changes trigger a daemon reload without enabling new services. The dashboard is regenerated from the recipient’s own configuration when its template changes; the previous generated pages are included in rollback. Format 1 remains limited to its original application and documentation scope. Packages do not contain a replacement personalized dashboard, private configuration, content, community database, credentials, TLS/clone identity, network profiles, dependencies or OS packages. Arbitrary privileged paths and package hooks are forbidden. Dependency and configuration-schema changes require a separately tested migration. Packages declaring a schema migration or changed dependency lock are refused before installation.

An enrolled baseline records hashes of managed files. A package must match the installed base revision and platform profile, have a higher sequence number, and verify against a root-owned Ed25519 release key. Local edits and existing untracked target files require exact publisher-signed review hashes in format 2; they are not silently overwritten. Each reviewed hash must match at staging and again after the API is stopped. A changed file invalidates the review. A successful transaction incorporates the explicitly reviewed hashes into its receipt; staging does not change the receipt. Archive size, expansion, paths, duplicate members, links, inventory and hashes are checked. Packages contain files and a signed manifest only; there are no executable package hooks.

After staging, the worker verifies again, refuses active content/configuration/bug-out work, stops the API, snapshots affected software and publication metadata, and applies atomic file replacements with a durable journal. Failed health checks restore the previous files, ownership, modes, build identity and receipt. Boot recovery restores an interrupted transaction before the API starts, then a separate service verifies it after startup. A rollback that fails health checks remains visibly unresolved. Content and databases are not migrated or rewritten by this installer.

Transactions and backups live in root-only `/var/lib/dataark-software-updates`, outside the admin-writable application state. Each transaction retains a readable `result.json` with release, timestamp, outcome and any failure; the installed receipt records the current revision and installation date. The upload inbox is separate. Do not delete transaction backups while an update or recovery is unresolved. Completed backups are retained for inspection; automatic backup pruning is not implemented.

### Signing and enrollment

The DEJ release public key is `config/software-update-release-key.pem`. The installer copies it into root-owned `/etc/dataark/software-update-keys`. The original development Ark keeps its private release key under `/root/.local/share/dataark/release-signing`, mode 0700 with a mode-0600 key. Private signing material is excluded from Git, content-drive clones and installation kits. Back it up separately to encrypted administrator storage; loss of the key requires deliberate trust-key replacement on affected devices. A caretaker password does not grant release-signing authority. Independent maintainers can enroll their own reviewed public keys as root; no DEJ account or online signing service is required.

Install the root helper and initial baseline on an existing reviewed Ark:

```sh
cd /opt/dataark
sudo python3 deploy/install_software_updater.py
```

New bootstrap installations perform this enrollment in the finish phase using the verified kit revision and selected platform. A legacy system without a usable build identity needs explicit reviewed `--revision` and `--profile` arguments; do not invent a source revision. Re-running the installer preserves its baseline rather than blessing local edits.

### Package format and builder

An update archive contains `manifest.json`, `manifest.sig` and regular files under `payload/source/` or `payload/web/`. The signed manifest declares release/sequence, source/base revisions, supported profiles, unchanged requirements hash, configuration schema, an empty migrations list, file sizes/hashes and explicit removals. `source/` maps to `/opt/dataark`; `web/` maps to `/var/www/html`. The path allowlist in `tools/software_update.py` is authoritative.

Build only an explicitly reviewed payload. This example runs on the original signing Ark; replace each example argument with the intended release inputs:

```sh
cd /opt/dataark
sudo python3 tools/build_software_update.py \
  --payload /path/to/reviewed-payload \
  --baseline /var/lib/dataark-software-updates/installed.json \
  --requirements /opt/dataark/requirements.txt \
  --signing-key /root/.local/share/dataark/release-signing/private.pem \
  --output /path/to/data-ark-software-YYYY.MM.DD.tar.gz \
  --release software-YYYY.MM.DD \
  --revision FULL_REVIEWED_SOURCE_COMMIT
```

Publish immutable software packages and release notes on GitHub Releases. The checker recognizes their naming convention, but installation still validates the package signature, base, profile and baseline locally. An already acquired package can be staged while offline.

Home Assistant's health response includes `software_update`; its stable fingerprint changes on software outcomes and installed revisions. The example HA configuration includes that attribute and passes it through `dataark_health_changed` events. Apply the matching attribute addition to an existing HA installation to retain the detailed software payload.

## In-place update contract

The wider update contract, including future schema/dependency/provisioning changes, is:

- Select an immutable release and channel, with an explicit platform profile and supported configuration/schema range. Verify its manifest and package digest against trusted release metadata; reject an incompatible platform, unsafe downgrade or edited deployment requiring review.
- Check space, active downloads/restoration, bug-out activity and available access paths. Stage the complete package before changing the running system. Offline installation from an already acquired, verified package should use the same validation path.
- Snapshot the installed software and back up mutable state before migrations. Preserve content selection and files, public and private configuration, community posts and banner, usage history, caretaker credentials, TLS/clone identity, network profiles and adapter assignments. Never copy the publisher's identity or credentials over the device's own.
- Show the version, changes and expected interruption, then request caretaker authorization on demand. Apply only explicit, versioned, repeatable migrations and allow a controlled service restart; reboot only when required and disclosed.
- Verify API, dashboard, content readers, storage and network reachability after installation. Commit the new version only after health checks pass. On failure, restore compatible software and state, record diagnostics, and expose recovery instructions. Database migrations need an actual restore path, not merely an old executable.
- Record installed version, date, outcome and rollback result; notify Home Assistant through the existing integration event path. Keep a local readable history.

The software-only engine has signed-package, failure, interruption and state-preservation tests, including real API stop/start and rollback in the disposable ARM64 QEMU Ark. The retained physical recipient card also passed its signed bridge, direct on-Ark follow-up download/install, automatic rollback, cold reboot and real-client offline checks. Unsupported migrations are tested as refusals. These results do not establish support for arbitrary dependency or database migrations. See [Release validation](ReleaseAudit.md) for the exact scope and [Physical recovery replay](PhysicalRecoveryReplay.md) for fresh-install and external-drive results.

## Bluetooth

The reference Raspberry Pi 4 has Bluetooth hardware. The current Ark's controller and Bluetooth service have been detected; its radio is powered off and undiscoverable. Practical uses include keyboards, mice, audio devices and specialized serial peripherals. Radio presence does not establish that every peripheral profile works. Power it on and pair devices on demand through operating-system controls; keep discovery and automatic pairing off during ordinary operation. Bluetooth is not currently an Ark content-serving transport or a dashboard-managed feature.


## Transition from the original verifier

An original format-1 verifier cannot accept the broader format-2 package. A separately root-authorized, signed verifier transition installs that capability before the normal online update. It never re-enrolls the device or accepts changed files into its receipt. Its signed manifest pins the original verifier hash, new verifier hash and exact existing receipt hash. It uses the device’s enrolled release key, retains the original verifier and receipt, refuses active transactions, and restores the old verifier if the new module fails its isolated import check.

This one-time maintenance action is separate from the subsequent Help → Check for updates → Download and verify → Install workflow. New bootstrap kits include the format-2 verifier directly. The retained recipient build passed this transition and the subsequent online update. The [acceptance record](ReleaseAudit.md) distinguishes the root-authorized transition, original signed upload path and later on-Ark acquisition; it does not describe the transition itself as a format-1 online self-upgrade.


An installation predating on-Ark package downloads uses **Install a package already downloaded elsewhere** for its first signed software update. Download the published software package from GitHub Releases and upload it through that existing page. The updated installation then supports **Download and verify on the Ark**. Both routes use the same enrolled signing key and transactional installer.

Content-addressed dashboard artwork is reused when its bytes already match. Regenerating the page does not require rewriting identical artwork previously published by a root-owned maintenance task.


## Installed source and credits

Signed software updates replace the declared application, tool, deployment and handbook source files under `/opt/dataark` as well as their published web files. The signed release revision is recorded in the installation receipt and build identity. Local edits still require explicit matching review hashes and are preserved or refused by that existing contract. Updating a library document does not change software source. The installer does not fetch a development branch or silently move Git HEAD; repository history and the installed signed-release receipt are distinct.

The fixed helper allowlist includes optional remote-access and read-only service-log helpers. Signed packages can carry non-executable vendor attribution and branding assets alongside their source and web copies. Credentials, private configuration, `.git` metadata and arbitrary privileged files remain outside the software payload.


## Restart policy

Unattended host rebooting is disabled. Content maintenance never authorizes a software installation or OS upgrade. Signed application installation retains its separate caretaker authorization and restarts only the API where required. No OS installation policy or unattended reboot window has been enabled.

Software installation and explicit caretaker Restart/Shut down controls defer when publisher maintenance, restoration, external-drive transfer, cloning, configuration publication or a backup operation is active. Failure to verify backup activity also defers the power action. Existing signed-update health checks, automatic rollback, durable transaction recovery before API startup and post-recovery health verification remain the update mechanism. Historical ARM64 service-boundary tests and current isolated signature/rollback/interruption tests cover their stated builds; no live destructive or forced-power-loss test is implied by those results.

A future unattended application/OS update policy must specify approved release channel, maintenance window, reboot permission, health criteria and recovery/access requirements before activation. It must not bypass the critical-operation deferrals.
