# Browser download capture

[Open capture page](/capture.html). This provides the missing last mile when a public reference downloads in a normal browser but automated retrieval fails. It is limited to explicitly selected public PDFs and verified replacements; it does not collect unrelated downloads or completed personal forms.

## Guided connection setup

From an affected reference in Manage Library, choose **Connect browser capture**. The page keeps the selected reference and distinguishes an absent extension, helper verification in progress, unavailable helper, failed Ark pairing, and confirmed connection. Capture/import controls stay disabled until the extension and helper report a successful Ark probe. **Check connection** reloads the same page and checks again; it never downloads or imports a document. After connection, **Continue with the selected document** returns to its capture controls.

Selected references now use `/capture.html#asset=…&setup=1`. Older `?asset=…` links redirect once to that same-origin fragment form, preserving the selected document. This also connects already-installed extension 1.4.0: its exact URL patterns missed query strings, so the popup could work while the page falsely reported that no extension was installed. Extension 1.4.1 additionally matches query strings on the same approved capture/library pages, without adding hosts or unrelated paths. Refresh an existing capture tab after this page update. A new extension installation is not required solely for that detection fix.

Use the same Chrome browser and profile in which the extension is installed. An embedded browser, another Chrome profile, a phone, or another computer does not inherit that installation. A warning on an embedded browser does not prove Chrome's installation is broken. The extension currently accepts only the documented Ark addresses; an unlisted Tailscale address requires using an approved reachable address, not granting arbitrary sites access.

### Windows installation without manual extraction

Choose **Install capture tools for Windows** on the connection page, then run `dataark-capture-setup.cmd`. This single file contains the extension and helper payload: it does not fetch more code. It verifies the bundled ZIP's checksum, checks Python 3.9+ and OpenSSH availability, expands the fixed file list into `%LOCALAPPDATA%\DEJSoftware\DataArkCapture`, and registers the native helper for the current Windows account. It requests no UAC elevation, changes no machine-wide execution policy or Chrome policy, and grants no new SSH authorization. The checksum detects corruption, not publisher authenticity; this is an unsigned local setup download.

Existing pairing is preserved, including a pairing found through the previous current-user native-host registration. Existing package files are backed up under a dated `previous-*` subfolder. If a file copy fails, replaced files are restored from that backup. The original Downloads folder is untouched. The ZIP download remains available for manual or source inspection.

Then open `chrome://extensions`, enable **Developer mode**, choose **Load unpacked**, and select the installed folder. If the same extension is loaded from an older folder, remove that browser extension first and load the new folder; its fixed extension ID is unchanged. For an installation already loaded from this folder, reload it. Return to the same capture page in that Chrome profile and choose **Check connection**. No imported content or caretaker account is removed by replacing the browser extension.

Chrome does not allow this website/installer to silently load an unpacked extension. Ordinary consumer distribution should eventually use the Chrome Web Store plus the separate native helper; that publication is not implemented or implied by this installer. See [Chrome distribution requirements](https://developer.chrome.com/docs/extensions/how-to/distribute).

### Pairing and prerequisites

The Windows transport uses an already-authorized SSH identity, not the web caretaker password. A fresh computer without that authorization will not become paired merely by installing these files. Do not grant root SSH access or disable host-key verification to clear this warning. Secure self-service pairing for a fresh computer remains outstanding; use the configured Ark's own Chromium capture as the local alternative.

The setup console asks for the Ark address only for a new pairing; the connection page shows the current address. Existing pairings are kept. Supported helper destinations are `dataark`, `192.168.40.123`, `192.168.40.70`, `192.168.8.112`, and `192.168.4.1`. `dataark.lan`/`dataark.local` are accepted page origins, but select one of those helper destinations for transport. Do not assume a numeric Tailscale address is approved.

If Python or OpenSSH is missing, setup stops before registration. Use [Python's Windows downloads](https://www.python.org/downloads/windows/) for Python, and Windows **Optional features → OpenSSH Client** for SSH. Setup does not install either prerequisite or restart Windows. A computer managed by an organization may prohibit scripts or developer extensions; its administrator must resolve that policy.

For an existing pairing, inspect `config.json` in the installed folder. It contains the Ark address, existing key filename, trusted host alias (if used), and approved Downloads folders. It must never contain a private key or password. If the browser reports a connection failure, use the helper's configured address, alias and key with this read-only probe in PowerShell (substitute the configured values):

```powershell
'{"operation":"ping"}' | ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=8 -i "$env:USERPROFILE\.ssh\id_rsa" root@dataark '/usr/bin/python3 /opt/dataark/tools/import_browser_reference.py'
```

A paired host alias must be supplied as `-o HostKeyAlias=...` when configured. An `ok: true` JSON response verifies access without importing anything. If it fails, correct the existing address/key selection or restore the established authorization through the appliance administrator; reinstalling the extension does not repair SSH. Error details on the connection page are plain text and do not execute commands.

## Following a blocked Publisher link

With capture extension **1.3.0** and its paired desktop helper connected, the ordinary **Publisher** link in Manage Library arms capture for that selected registered reference. Downloading the publisher's PDF within ten minutes hands it to the existing validation/import workflow. If the same publisher file was already downloaded in the last ten minutes, the extension can adopt that completed download after the explicit Publisher click. It does not search arbitrary folders or collect unrelated downloads. Browser history matching is exact to the registered original URL; a different URL or a blob download is not silently accepted.

For an older completed download, use **Use an existing download** on that reference's capture card and select the matching browser download. The list is limited to completed, still-existing files recorded for that exact publisher URL. If Chrome no longer has the matching download in its history, download it again. Selection does not bypass PDF, document identity, installed-baseline or permitted-download-folder checks.

A missing extension and an unavailable paired helper are shown beside the Publisher link. The link still opens normally, but the page does not claim that an unpaired download reached the Ark. Installed extensions must be reloaded after updating the package; refresh Manage Library afterward. Only the documented Ark hostnames/LAN origins are supported by this package. A numeric Tailscale URL is not automatically granted extension access; use the paired `dataark` hostname or a listed LAN address. Existing SSH host-key verification and authorization remain required.

Access-blocked source details link to `/capture.html?asset=…`, which selects the affected resource even when it was previously in the collapsed installed section. The OSHA disaster-cleanup fact sheet and Colorado archival proceedings are supported. The latter is a 1907 historical publication containing convention proceedings and the constitution as adopted; successful capture is not evidence of a current consolidated Colorado constitution.

The helper probe tests the existing fixed import connection without importing content. A same-byte capture verifies the installed file; a changed file must match the selected document's identity and the currently installed baseline hash before replacement. The previous verified copy is retained.

## On the Ark Pi / Chromium

From the Pi terminal:

```sh
sudo python3 /opt/dataark/deploy/install_pi_browser_capture.py
```

Fully quit and reopen Chromium, then open [the capture page](http://dataark/capture.html). The Debian Chromium launcher loads `/usr/share/chromium/extensions/dataark-capture`. No ZIP extraction, Windows PowerShell, SSH identity or IP-address pairing is needed on the Pi.

The helper reads only explicitly selected approved PDFs under `/home/admin/Downloads`. Registration is `/etc/chromium/native-messaging-hosts/com.dejsoftware.dataark_capture.json`; the on-demand host and local configuration are in `/usr/local/lib/dataark-browser-capture`. A dedicated sudo rule permits only `/usr/local/libexec/dataark-browser-import` with no arguments, invoking the existing validated importer. No browser-controlled shell command or destination path is accepted. This is for the Pi administrator account; public library visitors do not gain installation rights.

Re-run the installer after source upgrades. The source is in the repository and recovery archive. It requires an already configured Ark, mounted content drive, admin account and Debian Chromium launcher; fresh-system acceptance remains separate. To uninstall, remove the extension directory, native registration, local host directory, import wrapper and `/etc/sudoers.d/dataark-browser-capture`, then restart Chromium. Library content remains.

## One-time Windows / Chrome setup

1. Download the capture ZIP from the page, extract it to a permanent folder, and run `install.cmd` (from PowerShell, `./install.cmd`). Python 3.9+ and Windows OpenSSH must be installed. Keep the extracted extension folder in place. The installer registers the helper for your Windows user account; moving the files later requires updating that registration and loading the extension from its new folder.
2. Open chrome://extensions, enable Developer mode, choose Load unpacked and select that same folder. Extension ID: gilcpcndoddadpkefaeecjemhhcahhig. Chrome requires this local installation step; the Ark cannot silently install an extension.
3. Open http://dataark/capture.html, or use the Ark’s current address followed by `/capture.html`. The page reports whether the extension is connected.

The native helper registration is current-user only at HKCU\Software\Google\Chrome\NativeMessagingHosts\com.dejsoftware.dataark_capture. Its manifest permits only the fixed extension ID. The helper is launched on demand; no background service is installed. Local config.json points to the existing SSH key, known Ark host and permitted download folders. The key is never copied into the extension, sent to the page, or committed. This setup uses the existing authorized root SSH identity rather than a new public upload endpoint. It is an administrator pairing, not a way for every library visitor to install content. Strict SSH host-key verification and batch mode are enforced; authentication failures are reported, not bypassed.

## Normal operation

Choose Download & import for one entry. The extension asks Chrome to download that exact publisher URL into Downloads/DataArk without requesting a save dialog itself. Chrome's own Ask where to save preference, browser warnings and publisher restrictions still apply. After completion the helper automatically reads that selected file and sends it through the fixed local helper on the Pi, or the paired SSH connection on Windows. No folder/file selection is needed when Chrome uses the permitted Downloads folder.

If a publisher requires browsing first, use Open publisher. Capture is armed for that selected original URL for ten minutes. Use the publisher PDF viewer's download/save control. Downloads with a different original URL, including unrelated files or blob URLs, are ignored. Redirected final URLs are recorded separately. Expired capture must be armed again. This cannot promise that every 403 disappears merely because Chrome makes the request.

Status progresses through downloading, validating/importing, and installed or an explicit error. Retry captured files reconnects completed pending downloads after a helper interruption. Reloading reads each collection's sources.json and hides installed items. Original downloaded files stay in that computer’s Downloads folder; the workflow does not delete them.

## Validation and publication

The server derives destination, source and collection from its own catalogue, not a browser path. Approved PDF IDs and identity checks are fixed in tools/import_browser_reference.py. Limits: 30 MiB, 2,000 pages, PDF parser timeout and unencrypted files. Required document identity/year text must appear in the first three pages; mismatches and draft tax returns are rejected. Conservative rejection is intentional: an administrator can review an unusual scanned document separately. Signature/hash validation proves structural identity and records the imported bytes; it is not a cryptographic publisher signature.

The existing family/forms/resilience installer performs its normal validation and registration. Installed files can be replaced only after an explicit selection carrying their current SHA-256. A stale baseline is rejected; same-byte comparisons are idempotent. Previous verified bytes and metadata are retained under /var/lib/dataark/browser-capture/history, outside public content shares. The helper updates sources.json with browser-acquisition provenance, collection index, manifest, public content configuration and portable catalogue, then redeploys the web interface. A mounted content drive and existing filesystem/SSH administrator authorization are required. A capture lock serializes capture imports; existing installer worker-lock checks still apply. Publication errors are reported; inspect the inventory before retrying because a validated file may already have been recorded before a later deployment failure.

The machine-readable gap register removes an imported entry from unavailable_entries and records it in resolved_entries. The narrative ContentGaps guide is now regenerated from the gap JSON after each import, so successful captures appear under resolved entries. Subject-coverage assessments still require editorial review. Automatic imports do not create commits or push GitHub. Review provenance and exported configuration before the next intentional source/recovery checkpoint.

## Sources and rebuild

- Extension/native host source: /opt/dataark/tools/browser-capture/.
- Fixed SSH importer: /opt/dataark/tools/import_browser_reference.py.
- Package builder: tools/build_browser_capture.py. It uses the reviewed gap register and source catalogues to generate targets.json, the public target list and a reproducible ZIP. Run it after changing approved source URLs or closing gaps; update the extracted extension/helper and reload Chrome when targets change.
- Static page: app/static/capture.html and assets/js/browser-capture.js.
- Tests: tests/test_browser_capture.py and tests/test_browser_capture.mjs. Native boundary, wrong identity/year, encrypted/non-PDF, unrelated download and wrong page-origin behavior are covered. Browser tests use mocked Chrome APIs; actual Chrome extension/native-host delivery must be checked after loading it.
- [GitHub source](https://github.com/DavJenkins/pharos), branch feature/readme-foundation.

No SSH key or local config.json belongs in Git or the public ZIP. Uninstall the extension in Chrome, remove its current-user native-host registry key, then remove the extracted folder. Existing content and original downloaded copies remain.

## Version 1.1 update lifecycle

Installed captures remain in a collapsed section, outside the pending list. Check installed captures for updates explicitly asks the paired desktop helper to run bounded publisher checks on the Ark. No periodic scheduler is added. Validated PDF bytes are compared to the installed SHA-256: identical means current; different means changed and needing review, not proof of a newer edition. An unparseable file or failed HTTP request is unknown/blocked; the installed copy stays usable.

Verified installed browser captures use the source-specific review intervals in `deploy/reference/browser-capture-policy.json`: annually for archived CDC materials and pinned tax forms, every 90 days for code amendments. The capture page computes due dates on every visit; no explicit publisher check is needed to make an overdue review visible. Manage Library shows the same schedule and links due items to Capture downloads. Automatic source retries continue according to the configured backoff. A known HTTP 403 for a configured, installed browser capture is informational, while overdue reviews, validated changes, and unexpected errors need attention. A successful automated comparison resumes normal automated status; a browser comparison resets the review date. Dates use the viewing device’s timezone.

A valid changed copy requires the current baseline hash and preserves the previous verified PDF and metadata privately before replacement. Year-specific forms retain their year: a later tax year requires a separate entry. Changed bytes alone do not establish a newer edition.

Home Assistant receives the read-only `source_checks.browser_review` object through `/api/health`: required and overdue counts, individual titles, last verification, next review dates, intervals, and the capture-page link. Stable health fingerprints change on reviews becoming due, completion, detected changes, and automated-check recovery, rather than on every poll. Overdue reviews create a health warning; a known blocked automated check alone does not. The HA package records transitions, exposes review counts, and includes source-check context in `dataark_health_changed`.

The dashboard uses the same health report. While idle, the status box condenses after 30 seconds to a gear: green for healthy, amber for warnings, red for failures, and gray for unknown or stale status. Warnings and failures include an attention-count badge. A new issue expands the box for 30 seconds; tapping the gear shows the issues and action links. Active downloads, verification and other ongoing work keep progress visible. Publisher-check issues and overdue reviews link to Capture downloads; the System popup’s Library tab also links to scheduled browser reviews. Configured reviews that are not due remain informational.

Update observations live in /var/lib/dataark/browser-capture/update-checks.json, with a public non-sensitive view at /library-files/browser-capture-status.json. They are runtime observations rather than content selection. Previous-copy history is on the system disk; it is not included in the public library or automatically replicated as payload. An administrator can recover an earlier PDF and its saved sources record after checking its SHA-256. No automatic history deletion policy is installed.

When upgrading this unpacked extension, replace package files while retaining local config.json and the native-host launcher/registration, then click Reload on its card at chrome://extensions and refresh the capture page. Permissions and extension ID are unchanged.


## Source failures and replacement review

The capture page separates missing files, broken links, browser checks, and installed captures that need no action. A 403 is an access refusal, not proof of a missing publication. Changed bytes require review and do not prove a new edition. New editions discovered by the scheduled publication rules appear separately in Manage Library.

`deploy/reference/capture-sources.json` records the publication page where verified, the current download URL, assessment date, failure classification, and any reviewed replacement candidate. `discovery_rule: null` explicitly means there is no automated edition-discovery rule for that source yet. This file travels with recovery configuration. Download identities and permitted URLs remain pinned to the catalogue; metadata does not broaden importer permissions.

The October 27 assessment found nine installed captures with blocked automated checks, four missing publications requiring browser checks, and three missing publications with confirmed 404 URLs. Broken links have no capture action. The Forest Service recreation checklist is a working related candidate, not a verified identical replacement for the older brochure. Its review link does not arm capture.

## Windows script-policy troubleshooting

If PowerShell reports **running scripts is disabled**, run `install.cmd` (or `./install.cmd` from PowerShell). It launches the installer with an execution-policy override for that process only; it does not change your saved execution policy. The equivalent command is:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Organization-enforced Group Policy can still prevent execution; ask that computer’s administrator rather than changing machine-wide settings. Existing `config.json` pairing is preserved. New pairings default to `dataark`; set the Ark’s reachable hostname or address in `config.json` if needed.

## Reviewing publisher webpages

Some references are preserved as attributed HTML snapshots rather than PDFs. They appear alongside installed PDFs on the capture page, with links to the saved copy and current publisher page. These entries do not offer PDF download or import buttons.

Compare both versions before choosing **Confirm compared — no changes**. The caretaker password is required. Confirmation records a visual comparison against the saved file’s current SHA-256 and advances its configured review date; it does not download, replace or certify the publisher’s content. If the publisher text changed, cancel and arrange a newly reviewed snapshot. A changed or missing local file cannot be acknowledged against an old hash. The tenth-edition Massachusetts building-code introduction uses a 90-day review interval.


## Add a newly found reference

Download the publisher's PDF in Chrome. Open the **Data Ark Download Capture** extension and choose the completed download under **Add to Data Ark**. Review its title and public HTTPS source address, then choose **Capture for review**. Only that chosen file is transferred to the paired Ark; this does not publish it or collect unrelated downloads. No additional browsing permissions are required. The suggested title comes from the download filename and can be edited.

Open **Manage Library → Add to Data Ark**, unlock, and refresh intake. Read the captured PDF, edit its title and choose an existing collection. **Review publication** shows its source, SHA-256 and destination. Explicit confirmation followed by **Publish reference** queues the normal library configuration publication. It enables the chosen collection and records a local PDF asset. An already registered identical file is retained rather than overwritten.

Published references include the source URL and retrieval time, work offline, and participate in the existing content profile, backup and restoration mechanisms. The captured copy is pinned: no automatic replacement or arbitrary new updater adapter is inferred from a source URL. Recovery records mark it local-only; preserve the file in a content backup. A source link alone cannot reconstruct a blocked browser download.

This intake supports PDF files up to 30 MiB. It checks PDF structure and checksum; the caretaker checks identity and suitability by reading it. HTML pages, videos, arbitrary installers and whole websites are not silently converted into PDFs or mirrored. Missing helper/pairing errors appear in the extension. Install/reload extension version 1.4 or newer, with the paired native helper, to use intake.

Unpublished files are staging, not installed library content or permanent backups. Staging is bounded to 20 PDFs and 256 MiB, with a 256 MiB free-space reserve. Files expire after seven days; cleanup runs on intake activity. Discard removes only an unpublished staged copy, not the original browser download or installed content. Interrupted file writes are accounted for in the quota and expired orphan files are removed on later activity. Constants `TTL`, `MAX_FILES` and `MAX_BYTES` are documented in `app/services/browser_intake.py`; they do not change edition-retention policy.

## Verified PDF but publication failed

A verified download and completed library publication are different outcomes. **PDF verified and saved, but publishing did not finish** means the document passed structural/identity/hash checks, but a generated index, configuration export or web publication step failed. The installed file is retained. The capture status is `publication_failed`, not `current`, until all publication commands finish successfully. This remains visible after refresh; an ordinary recent browser-review schedule does not hide it.

Use **Retry captured files** on the capture page. The extension retains the selected completed download after failure, so no new download is needed. A retry checks the installed baseline again and does not rewrite an identical PDF. Do not delete content or clear the extension's saved state merely to dismiss this error.

The existing bounded lifecycle feed records publication failure and success, including for optional Home Assistant consumers. One redacted diagnostic file is retained privately, replacing the previous failure log and limited to approximately 60 KiB:

```sh
sudo tail -n 80 /var/lib/dataark/browser-capture/publication.log
```

The log identifies the failed command. For `ModuleNotFoundError: No module named 'tools'` in the portable publisher, install the corrected software containing its direct-script import-path fix, then retry. A successful byte comparison alone does not prove the publication step succeeded. If the original browser save came from Adobe's PDF viewer, it may use a temporary blob URL and not match automatic capture; **Compare browser copy** uses Chrome's direct download of the approved publisher URL.


### Extension found, but capture reports Python cache corruption

An answering desktop helper can receive an Ark-side Python exception. This is a capture-service error, not proof that the Windows helper is absent. `bad marshal data` is now classified separately and directs the caretaker to System and the cache repair guide rather than extension reinstallation.

The capture CLI no longer imports `unittest.mock` in production. It supplies the already-selected PDF bytes through a scoped response adapter restricted to that publisher URL, restores the ordinary opener on exit, and retains the existing PDF identity/hash/replacement checks. Removing this unnecessary dependency can restore capture even when that unrelated standard-library cache is damaged; it does **not** repair or dismiss the corruption. An out-of-scope cache incident stays latched in System and the HA feed until caretaker investigation. See [automatic cache recovery limits](Support.md#automatic-decoder-cache-recovery).
