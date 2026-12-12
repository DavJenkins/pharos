# Data Ark browser capture

For guided setup, open the Ark’s `/capture.html` page. Windows users can choose **Install capture tools for Windows**: the single setup download expands the bundled files and preserves existing pairing. Chrome’s Load unpacked/reload confirmation remains necessary. See the local BrowserCapture guide for prerequisites and pairing limitations.

This folder is a Chrome extension and its Windows native-messaging helper. It only captures explicitly selected, known public references. It does not collect unrelated browser downloads. The extension receives no SSH private key or caretaker password.

1. Keep this extracted folder in a permanent location.
2. Run `install.cmd` (from PowerShell, `./install.cmd`). It registers only this extension's fixed ID in the current user's Chrome native-messaging registry. It does not install the extension or alter Chrome download preferences.
3. Open `chrome://extensions`, enable Developer mode, choose **Load unpacked**, and select this folder.
4. Open `http://dataark/capture.html` or the Ark's IP-address equivalent. Choose **Download & import**.

For a publisher that requires browsing first, choose **Open publisher**, then use that PDF viewer's download button within ten minutes. The original download URL must match the selected reference. Downloads with unrelated URLs are ignored. Chrome's save-location prompt, if enabled, still applies; the helper accepts files only inside configured download folders.

`config.json` is local configuration, not part of the public package. It selects the Ark host, existing SSH identity, OpenSSH executable and allowed Downloads folders. The default uses this Windows user's existing `.ssh/id_rsa`, the Ark at `dataark`, and the standard Downloads folder. SSH host-key verification must already succeed. Password and host-key prompts are not bypassed. The helper uses the existing root SSH authorization solely for a fixed import command; pairing requires an authorized Ark administrator. Review this configuration if installing on another computer. Never put a private key in this folder.

The import accepts approved PDFs only, validates document identity/year, parses with Poppler, hashes the file and uses the existing collection installer. A selected replacement must match the installed baseline hash; the previous verified copy is retained privately on the Ark before replacement. The original desktop download stays in Downloads. Metadata, index, manifest and portable configuration are refreshed; no Git commit/push happens automatically. The machine-readable gap record is updated; the narrative gap report is regenerated from the reviewed JSON assessment after each import.

Version 1.1 adds **Check installed captures for updates**. Checks are explicit/manual, not scheduled. A successful check compares actual validated bytes; changed bytes are marked for review, not automatically called a newer edition. A blocked/unknown check keeps the local copy and offers browser comparison. Capturing the same bytes clears that request. Pinned tax years remain pinned; a later year needs its own catalogue entry. Up-to-date installations stay out of the pending list and remain in a collapsed installed section. Update checks and automatic captures require Chrome with the extension loaded.

If the helper is interrupted, use **Retry captured files** on the capture page. A successful installation is visible in the collection and no longer appears in the capture list after reload. A failed PDF/identity check does not mean the source is private. No content is installed merely because a download returned HTTP 200.

To uninstall, remove the extension from Chrome and delete the current-user registry key `Software\Google\Chrome\NativeMessagingHosts\com.dejsoftware.dataark_capture`. Delete this folder only afterward. The helper is launched on demand; there is no continuously running background service.

Blocked checks leave recent successful captures resolved for 30 days by default (configurable on the Ark). Prior verified replacement copies are retained privately on the system disk; they are not public library downloads. No scheduled checks or automatic history pruning are installed.

Version 1.1.1 accepts the Ark’s current Ethernet and upstream Wi-Fi capture-page addresses. Local configuration can specify `ark_fallback_hosts` and `ssh_host_key_alias` to reuse the paired Ark’s trusted SSH host key across its interfaces. Connection failures try the next approved address; document validation failures do not. Reload the extension in Chrome after an upgrade, then reload the capture page.

## On the Ark Pi / Chromium

Run `sudo python3 /opt/dataark/deploy/install_pi_browser_capture.py` from the Pi terminal. Fully quit and reopen Chromium, then open [the capture page](http://dataark/capture.html). The Debian Chromium launcher loads `/usr/share/chromium/extensions/dataark-capture`. No ZIP extraction, Windows PowerShell, SSH identity or IP-address pairing is needed on the Pi.

The helper reads only explicitly selected approved PDFs under `/home/admin/Downloads`. Registration is `/etc/chromium/native-messaging-hosts/com.dejsoftware.dataark_capture.json`; the on-demand host and local configuration are in `/usr/local/lib/dataark-browser-capture`. A dedicated sudo rule permits only `/usr/local/libexec/dataark-browser-import` with no arguments, invoking the existing validated importer. No browser-controlled shell command or destination path is accepted. This is for the Pi administrator account; public library visitors do not gain installation rights.

Re-run the installer after source upgrades. The source is in the repository and recovery archive. It requires an already configured Ark, mounted content drive, admin account and Debian Chromium launcher; fresh-system acceptance remains separate. To uninstall, remove the extension directory, native registration, local host directory, import wrapper and `/etc/sudoers.d/dataark-browser-capture`, then restart Chromium. Library content remains.

## Windows script-policy troubleshooting

If PowerShell reports **running scripts is disabled**, run `install.cmd` (or `./install.cmd` from PowerShell). It launches the installer with an execution-policy override for that process only; it does not change your saved execution policy. The equivalent command is:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Organization-enforced Group Policy can still prevent execution; ask that computer’s administrator rather than changing machine-wide settings. Existing `config.json` pairing is preserved. New pairings default to `dataark`; set the Ark’s reachable hostname or address in `config.json` if needed.

## Extension enabled but page says not connected

Reload the extension in `chrome://extensions`, then reload the capture page in that same Chrome profile. Version 1.2.1 recognizes `dataark`, `dataark.lan`, `dataark.local` and the registered Ark IP addresses over HTTP or HTTPS. Older versions did not recognize the `.lan` or `.local` aliases or HTTPS. A service worker marked Inactive is normal while idle. The page indicator confirms that the extension loaded on this page; import errors separately report native-helper or SSH pairing failures.

Version 1.3 arms supported Publisher links in Manage Library before opening them. A matching completed download from the last ten minutes can be reused automatically; the capture page also offers **Use an existing download** for an older matching Chrome download. A read-only helper probe distinguishes a missing extension from an unavailable paired helper. Reload the extension after updating it. General new-resource intake is not included.

Version 1.4 adds **Add to Data Ark** in the extension toolbar. Choose one completed PDF download, edit its title/source and choose Capture for review. Then open Manage Library → Add to Data Ark, unlock, read the PDF, select a collection and explicitly approve publication. This supports PDFs up to 30 MiB; it does not collect browsing history or unrelated files, scrape pages, or install software. The paired helper stages files for seven days (20 files / 256 MiB total). Published files are pinned local references and use normal content backup/recovery; keep a content backup because a source URL does not guarantee redownload access. No new extension permissions are added. Reload the updated extension after installation.
