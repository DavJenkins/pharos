# Source availability checks

Use **Check now** beside **Last checked** in the landing page's Content sources heading. Anyone who can read the dashboard can request this non-destructive check. It needs the Ark's upstream connection to reach publishers; it does not use the reader device's internet connection and never downloads or replaces library content.

The check runs in the API's background thread, with at most four concurrent publisher probes, a ten-second timeout per HTTP attempt, and one active sweep at a time. It uses HEAD and, for a publisher refusing HEAD with 405/501, a Range GET whose body is not read. A publisher may ignore that Range header; the client still closes the response without consuming its body. A sweep is limited to 2,000 configured assets and a one-minute interval between starts. There is no new periodic timer. Repeated clicks during a running sweep show that sweep rather than starting another.

The button shows progress while the page stays usable. On completion, the timestamp and per-file online source labels update in place. The timestamp retains its regular font, device timezone, and relative age. A failure preserves the previous complete cache and its timestamp. Network failures and blocked requests yield unknown observations, not proof that files are missing. 404/410 means unavailable at the checked URL; other HTTP errors are unknown. Successful source checks do not verify file identity, edition, or checksum, and are distinct from content updates and browser-capture comparisons.

Observations are stored atomically in `/opt/dataark/.cache/manifest-upstream.json`. The shared lock is `.cache/source-check.lock`. Both the web control and `python3 /opt/dataark/tools/check_upstream.py` use it. The page reads the latest observations on load, so a CLI check also appears after refreshing the browser. Regenerating the dashboard refreshes the static fallback too. Observations are runtime cache, not authoritative content configuration. Source URLs remain in `dataark.yaml` and the portable content catalogues.

API: GET `/api/sources/check` reads progress/results; POST with an empty JSON object starts a check. No arbitrary URLs, commands, or settings are accepted. Cross-origin browser requests are rejected. The worker is part of `dataark.service`; restarting that service interrupts an active sweep without replacing the old complete cache. Refresh and start again after a restart. No caretaker password, root helper, or extra package is needed.

Source: `app/services/source_check.py`, `app/routers/source_check.py`, `app/services/upstream.py`, `app/static/assets/js/source-check.js`, and the heading renderer in `app/services/manifest.py`. Tests cover job locking, cooldown, failed-check preservation, URL cache validity, bounded concurrency, progress, request restrictions, and manifest rendering. These sources and this guide are included in the recovery source kit and [GitHub repository](https://github.com/DavJenkins/pharos).

On narrow displays the source heading keeps the title and Check now button together on the first row. The smaller timestamp and status move below as a group when there is not enough room; they remain alongside the title on wider displays.

## Scheduled release-notice checks

The separate scheduled reference-check worker can use an asset’s optional `source_check_url` instead of its download URL. This is useful for a pinned software archive whose new releases are announced in a small publisher manifest, such as the Ark bootstrap kit. The normal download URL and expected SHA-256 still identify the actual package; the notice has its own change baseline. A change is reported for review and never installs a replacement. This scheduled check is distinct from the heading’s immediate reachability sweep described above.

## Resolve a publisher change

Supported publisher changes are downloaded, verified and installed automatically. Verification is a background phase, not a separate caretaker approval step. Identical bytes acknowledge the check without replacing the installed file. Changed content retains its previous copy; a new dated document edition receives its own entry and local link alongside the earlier year.

Open **Manage Library → Source changes → Update details…** to follow work or inspect an exception. **Update now** requests the same verified one-pass workflow without a separate comparison decision. Failed validation, unavailable publishers, unsupported acquisition formats or insufficient staging space retain the installed content and report the reason. Paused/retired sources and pinned-version policies are respected. Software and operating-system updates keep their separate controls.

The update dialog offers **Update now** only when the source has an eligible verified change. When the latest publisher check failed or no supported change is pending, it explains the condition and offers **Source settings…** instead. A failed check is not permission to replace a saved PDF with an HTML response. Automatic checks retain their retry schedule; correct a moved or incorrect source URL in Source settings.

A persistent activity panel shows the current item, phase, whole-number percentage when measurable, and elapsed time. It remains visible while work runs; temporary status loss retains a reconnecting indication. Only conflicting library mutations are disabled, and server-side locks protect against another browser or a late click. Source settings for unrelated documents apply immediately; synchronization of their recovery copy waits until active content work finishes. Documents sharing the source being updated remain protected. Eligibility scans use one in-memory manifest/source snapshot, show checked-item counts, and do not claim a download is being measured. Reading installed content remains available. Routine worker contention defers a scheduled pass without marking its service failed.

Supported adapters cover configured regional maps, FCC callbook data, PDF publications and HTML snapshots. Browser-only sources lead to [Capture a public download](BrowserCapture.md). Read the candidate identity before approving it; a different publication must not be imported as an identical edition.

Progress is retained if the dialog closes. Reopen the same update to see its latest state. Large maps can spend time planning, transferring and verifying; elapsed time and available transfer metrics distinguish these phases. Only one publisher-update worker runs at once. There is no FIFO waiting queue or browsable job-history screen.

The private latest-job records are under `/var/lib/dataark/publisher-review/`. Configuration rollback copies stay in its private `configuration-backups` directory; retained old content is separate from those credentials-bearing configuration files. Do not delete staging or recovery checkpoints while a review transaction is active.


## Unavailable or discontinued publishers

In **Manage Library**, choose **Source settings…** beside a failed publisher check, or under an installed item's **Update details**. The caretaker can pause checks, resume them, retire a source, or change its public HTTPS check/download URL. All actions retain installed files. Paused and retired sources remain listed under **Paused and retired sources**, with no active outage warning and no claim that the publication is current. A shared URL has one check policy for all references using it.

Failed automatic checks retry less frequently during prolonged outages: non-temporary failures back off from the configured interval, capped at 30 days. A successful check resets the delay. The last successful check remains visible. Manual retries remain available through publisher review.

Changing a source does not install its contents. Supported acquisition adapters verify and install replacement content automatically; unsupported or invalid replacements retain the saved edition for caretaker attention. Source policy and URL overrides are human-readable in `deploy/reference/reference-checks.json`, exported into the recovery configuration. Changes enter the collection lifecycle feed consumed by Home Assistant.

Saving also exports the recovery profile and its content-drive mirror. A failed export cancels the policy change and reports the cause; the previous policy remains active. Retry after correcting the reported problem. Generated recovery snapshots are rebuilt independently of editable configuration, so an obsolete generated snapshot does not require discarding or overwriting a person's configuration edits.

### Snoozing individual warnings

Choose **Snooze warning…** beside a source issue and enter a number of days. Retries continue, installed content stays available, and the source contributes no warning to the gear or content-card badge until the expiry time. If still unresolved at expiry, its warning returns automatically. **Snoozed warnings** in Manage Library lists these sources and their expiry dates. Set the duration to zero to end a snooze early. This differs from pausing or retiring a source, which stops automatic checks. Snoozes are shared across clients and included in recovery configuration and the Home Assistant lifecycle feed.


### Interpret publisher failures

HTTP 404/410 means the recorded address is missing; relocation, removal or a publisher-generated error are possibilities. Configured edition discovery and redirects remain distinct from guessing a replacement publication. HTTP 503 alone does not establish either an outage or a bot block. Checks inspect a bounded error response for explicit challenge evidence, such as Cloudflare’s `cf-mitigated: challenge` header or challenge markup. An ordinary unclassified 5xx response is retried automatically with capped backoff and any valid Retry-After delay. Identified browser challenges are labelled separately; existing saved files remain available in either case. Browser capture is an exception path, not a consequence of the status number alone.


### Automatic repair of moved Core Knowledge PDFs

A 404/410 for a registered Core Knowledge curriculum PDF triggers a bounded check of its already-recorded official free unit page. Matching uses the recorded unit, grade and teaching component, followed by PDF structure, title and embedded open-license validation. The official unit page and exact filename establish grade/unit identity; a contradictory printed grade is rejected, while science readers whose covers omit a grade are accepted. Shared, unsupported or ambiguous matches remain for caretaker review; the Ark does not search arbitrary sites or substitute another teaching component.

The unprivileged checker records a proposal. The root updater independently repeats discovery and validation before changing publisher links, preserves prior source history, and checkpoints the manifest, source policies, catalogue and check state. An interrupted metadata change is rolled back before another repair proceeds. Existing files remain available; different verified content follows the normal transactional installer and retains its prior copy. Source pause and pinned-version policies remain effective. The repair and its outcome enter the local lifecycle feed used by Home Assistant.


## Routine schedule

Publisher source checks run daily at 03:00, verified publisher updates at 04:00, and archive updates at 05:00 in the host's local time, each staggered by up to ten minutes. Persistent timers catch up missed daily runs after boot. Publisher sources use a one-day default interval; asset-specific archive refresh policies still apply. An hourly retry-only pass skips healthy sources and honors failed-source backoff. Temporary HTTP failures start with a one-hour delay, doubling up to 24 hours; a longer publisher Retry-After is honored up to seven days. Manual checks remain immediate.

The browser reads library activity every 60 seconds while idle and every three seconds during active work or reconnection. Returning to a visible tab refreshes activity immediately. Activity does not force the dashboard body to move.


## Map cache retention

Automatic map preparation keeps resumable range caches for the selected edition and one most recent other edition. Older recognized dated range caches are discarded under the existing publisher/content worker locks. Unknown files and symbolic links are preserved for inspection. Installed maps, prepared review payloads, retained editions and personal backups are outside this cleanup. Publisher metadata is checked before candidate acquisition so a stale observation does not trigger hours of avoidable extraction.


## Maintenance outcomes and retention

Manage Library → Automatic maintenance distinguishes a running pass, a deferred pass, partial completion and a fully successful publisher pass. Attempt counts do not imply successful installation. The last fully successful publisher pass is retained across restarts; missing historical telemetry is shown as not recorded. Archive maintenance remains a separate component. Publisher incidents group affected resources by upstream host and expose their retry or caretaker status. The same bounded projection is included in `/api/health`; lifecycle completion/failure events use the existing optional Home Assistant feed. Home Assistant availability never controls maintenance.

Retentions can be changed with the caretaker password under **Retention settings**. Defaults: two completed rollback copies per supported map/callsign collection, two resumable map cache editions, seven days for completed/failed staging, and a 20 GiB map reserve. See `config/schemas/reference-checks.schema.json` for field descriptions and bounds. Settings are stored in `deploy/reference/reference-checks.json` and travel with the existing content configuration mirror.

The installed last known good copy is never a retention target. Registered historical publications, such as earlier tax years, retain their own library entries and links. Rollback copies are retired only after verified installation and successful publication. Pending deletion is journalled before removing recorded rollback directories and resumes safely after interruption. Ready candidates, active recovery journals, symlinks and unclassified legacy directories are preserved. Legacy backup directories have not been adopted into the new completed-job ledger merely because they look old.

Map preparation checks observed publisher identity before hashing the installed file, downloading or extracting. Stale metadata is refreshed under the existing source lock and deferred for retry. The map preflight records conservative content/staging requirements and applies a free-space reserve before extraction. Insufficient space retains all usable content. Storage category measurements run at most daily using file metadata; web requests read the recorded result rather than walking the library.

Publisher passes process up to 32 eligible resources and continue after an individual worker failure. An hourly timer supplements the daily pass; per-source retry deadlines still apply. Temporary update failures use persistent one-, two-, four- and eight-hour backoff, honoring longer bounded Retry-After values. After five unsuccessful attempts at the same source revision, temporary failures continue at a daily cadence rather than requiring manual intervention. Invalid replacement data is not repeatedly acquired at an unchanged revision. Paused/pinned sources stay excluded. Process identity and boot identity detect interrupted automatic jobs even when a replacement systemd invocation is already active.


Warnings for source URLs no longer registered become historical observations, retaining their original result rather than claiming a successful check. Expected browser-access restrictions with a current, not-yet-due configured review remain informational, as before; they do not become duplicate maintenance incidents. The checker identifies itself as DataArk rather than using a misleading partial browser user agent. Official CDC delivery locations for the two Wrigley books were validated against the installed full SHA-256 hashes.

Recognisable abandoned map build outputs are also eligible after the configured staging age: UUID staging directories containing only the known map/log/metadata filenames, with no live job or manifest reference. A pending-delete journal makes interrupted removal repeatable. Installed map paths, live/ready candidates, registered paths, unknown files and symlinks remain protected.

Bounded source-check batches visit the oldest observations first, so repeatedly due early catalogue entries cannot starve later resources. Existing batch limits, backoff and quiet scheduling remain in force; an eligibility interval is not a guarantee that every source is probed in one capped pass.
