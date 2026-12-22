# Home Assistant integration

The Ark remains usable without Home Assistant or an internet connection. Home Assistant is an optional local supervisor: it can display health, record changes, notify people, and run caretaker-selected responses.

## Caretaker settings

Open **Settings → System → System → Connectivity → Home Assistant…** and unlock with the caretaker password. Opening the dialog makes no configuration changes.

- **Enable Home Assistant integration** controls Ark-to-HA event delivery and HA integration-token commands. Turning it off preserves saved credentials and queued events. Local browsing, maintenance, backups and caretaker controls remain available.
- **Home Assistant address** and **Long-lived access token** configure optional direct delivery. Use a base address such as `http://homeassistant.local:8123`; do not include `/api/`, a query or embedded credentials. Create the long-lived access token in the intended Home Assistant user's profile. Leaving the token blank keeps the saved token; disabling the integration does not erase it. Clearing the address stops direct delivery while retaining the credential.
- **Test saved connection** performs an explicit read-only request to Home Assistant's `/api/` endpoint. It does not trigger an automation, send an event or prove that the HA packages are installed. Save edited settings before testing. An offline Home Assistant does not prevent saving settings or using the Ark.
- **Create integration token** appears only when no inbound token exists. It creates the restricted token used by the HA packages and displays `Bearer …` once for the private HA `dataark_authorization` secret. Existing tokens are never displayed or replaced by this dialog. Advanced token rotation remains available through the Linux installer.

Settings remain in `/etc/dataark/bugout-ha.json`, root-owned and readable by the existing administrator group (0640), outside public content and recovery-profile exports. Saved tokens and token hashes are never returned by the settings GET endpoint. A blank token field is intentional. Closing the dialog or locking caretaker access clears any unsaved token and any newly displayed integration token from the page.

The private file's fields, defaults and restrictions are documented in `config/schemas/home-assistant.schema.json`. A container installation uses the same fixed private file and mode, owned by its existing unprivileged runtime account; it does not require sudo or host network configuration.

Existing installations without an `enabled` field retain their previous enabled behavior. The only new persistent field is the boolean `enabled`. Setting it to `false` pauses delivery without changing existing retry deadlines or retention: setup-security events still expire after 30 days. Re-enabling resumes delivery under existing retry rules. A request already in flight may finish when the switch is turned off.

### Home Assistant side of disabling

The Ark cannot disable packages already installed on another computer. Public health and collection endpoints remain truthful and readable. Older HA packages can therefore continue polling and generating their own notifications even when Ark-side integration is disabled. Disable those specific Data Ark automations in Home Assistant, or install the current package set after HA configuration validation. This does not require changing unrelated HA automations.

The current `home-assistant-bugout.example.yaml` adds `binary_sensor.data_ark_ha_integration`, polling only `/api/system/home-assistant/status` every 30 seconds. A small HA helper (`input_boolean.dataark_ha_enabled`) remembers the last valid switch value across HA restarts; unavailable polls do not erase it. The current Data Ark package actions and notifications require this helper to be `on`; the collections, browser-review and setup-security packages depend on that main package. Public polling continues while disabled. Allow one polling interval for the HA-side switch to update. On a fresh package installation actions wait for the first valid switch reading. On subsequent outages the previous preference is preserved, so enabled loss-of-contact alerts still work. Installing or reloading the HA package set is a separate operation; saving the Ark dialog does not install it.

Install `deploy/home-assistant-bugout.example.yaml` as a Home Assistant package, customize every `http://dataark` URL to an address reachable from the HA host, and configure the integration token using the existing bugout installer. The source repository is `/opt/dataark` on the Ark and https://github.com/DavJenkins/pharos on GitHub. Integration credentials belong on each system's private storage, never in the downloadable seed or content profile. Reload/restart Home Assistant and verify the entities before relying on them.

## Health reporting

First-owner setup reporting has its own [security guide and 30-day offline queue](SetupSecurity.md). Install `deploy/home-assistant-setup-security.example.yaml` alongside the existing package to collect failed code attempts and setup completion within a five-second polling interval. Reuse the existing private `dataark_authorization` secret; no new token scope permits general administration. HA acknowledges delivery after recording an event and persistent notification. Caretaker review remains separate. Direct outbound push is also supported when configured on the Ark.

`GET /api/health` is read-only, requires no password, and returns no credentials. It reports overall state (`ok`, `warning`, `error`), stable problem identifiers, severity, human-readable messages, and a fingerprint that changes when the problem set changes. Observation timestamps alone do not change the fingerprint.

Checks cover resource thresholds and core services, failed systemd units, content/map update failures, publisher-check failures and pending source changes, and optional HTTPS setup and certificate health. Certificate renewal warns within 30 days; expiry is an error. HTTPS not configured is normal. Source-check failures do not imply saved content is unusable. This is monitored coverage, not proof that every possible hardware, content, or network fault can be detected.

The package polls health every 30 seconds. It exposes the full problems list and certificate data, a problem binary sensor, and certificate days remaining. A change creates or updates one persistent notification and writes a logbook entry, then fires `dataark_health_changed` for your own automations. Recovery dismisses the notification. An unreachable API marks the sensor unavailable; a separate automation reports loss of contact after two minutes. HA's recorder retains these entities unless your recorder configuration excludes them. No automatic reboot, shutdown, network changes, or content removal is configured.

## Bug-out in both directions

HA can call the authenticated `/api/bugout/trigger` endpoint through `script.request_dataark_bugout`. Retries must reuse the operation ID; the Ark deduplicates requests and validates readiness. Cancellation has its own authenticated endpoint. The token permits bug-out commands, not arbitrary administration.

When outbound HA event delivery is configured, Ark-originated runs emit `dataark_bugout` events. The package converts a new Ark trigger into `household_bugout`, without calling the Ark again. The package also polls for recent Ark-originated runs and deduplicates them by operation ID, so an HA long-lived token is not required for this direction. Polling accepts recent operations only and never starts another Ark run. Completion and failure events remain available for HA automations. The separate bugout sensor exposes readiness, tasks, operation status and delivery problems. Subscribe your household actions to these events; test with harmless actions before assigning real emergency responses. A disconnected HA cannot receive live events until connectivity returns.

## Acceptance checks

### Collection and configuration changes

Install `deploy/home-assistant-collections.example.yaml` alongside the existing
package, as `/config/packages/dataark_collections.yaml` (underscores: HA rejects
hyphens in package names even when its general configuration check passes). Change `http://dataark`
to the address reachable from HA. This adds read-only polling, not a new credential
or a broader inbound-control permission. Check HA configuration and restart HA to
load the new REST integration and helper. Existing bug-out settings remain intact.
On the Ark, initialize the shared journal with
`sudo /opt/dataark/venv/bin/python /opt/dataark/deploy/install_collection_changes.py`
and restart the API after installing the source changes. The automatic-update
installer also initializes this journal on a fresh setup.

The package polls `/api/library/changes` every ten seconds. The Ark keeps a SQLite
journal at `/var/lib/dataark/collection-changes/changes.sqlite3`, retaining 1,000
lifecycle events. The API returns the latest 200, in sequence order, plus current
updater activity. Percentage updates replace activity and do not create events.
Both recording and HA polling work with Debug off. An idle updater is not treated
as proof of successful installation; archive activation emits `installed` only
after successful activation.

HA exposes `sensor.data_ark_collection_changes` and
`sensor.data_ark_collection_activity` (collection, percent and timestamp attributes).
It fires `dataark_collection_changed`, records lifecycle changes in the logbook,
and uses one replaceable persistent notification for outcomes needing attention
or successful installation/configuration publication. Phone push notifications
are not configured automatically; attach your preferred HA notification action
to the event. No household power, network or emergency action is attached.
The raw journal sensor is excluded from Recorder to avoid repeatedly storing its
entire retained event list. The compact activity sensor and logbook records remain
available for history unless excluded by your own Recorder settings.

Event fields: `event_id`, `sequence`, `kind`, `collection_id`, `title`,
`operation_id`, `action`, UTC `timestamp`, and optional `error_type`/`percent`.
Errors expose a class/category, not arbitrary exception text; consult Ark diagnostics
for detailed context. Payloads contain no source URLs, credentials, client identity,
configuration bodies or browsing history. Library titles remain visible to local
clients, like the public library itself.

Current producers cover authenticated library requests, queue approval, removals,
updater phases/failure, successful archive activation, and configuration
queue/publication/failure. The journal API also accepts internal `suggested`,
`approved`, `rejected` and `cancelled` events for the planned Send to the Ark
workflow. That browser submission/approval workflow is not implemented by this
HA package, and no pending-request count is fabricated from event history.

The persistent `input_text.dataark_collection_cursor` avoids replay on every poll
and permits catching up after a disconnection, within the returned history window.
It advances after each processed event. Delivery is at least once: a crash between
firing an event and saving the cursor can repeat it; consumers performing actions
must deduplicate `event_id`. A journal replacement resets the namespace. When a
nonzero cursor falls behind the available window, HA emits
`dataark_collection_feed_gap` and raises a notification rather than pretending
the history is complete. The journal is runtime state, not a portable public
configuration or a guaranteed long-term audit archive.

Verify a harmless configuration publication or normal library operation creates
one lifecycle event, while percentage updates only change the activity entity.
Restart HA and confirm previously processed events are not replayed. Test a
disconnect/reconnect and inspect the cursor. Keep failure notifications and any
downstream actions independent of the Ark's ability to contact HA.

Confirm the health URL works from HA; confirm certificate and problem entities; check an ordinary health change produces one notification rather than a notification every poll; verify recovery and unavailable handling. Test both bug-out directions with a safe test task and verify no trigger loop. Keep HTTP available for recovery even when optional HTTPS is enabled.

## Current installation

Installed on `http://homeassistant.local:8123` using `/config/packages/dataark.yaml`, with the package include in `/config/configuration.yaml`. A pre-change configuration backup is `/config/configuration.yaml.before-dataark-20261025`. The private authorization scalar is `/config/dataark-authorization.yaml`, mode 0600, referenced by the package; it is excluded from public source. The Ark holds only its SHA-256 verifier in `/etc/dataark/bugout-ha.json` (root:admin, 0640). Replacing that token invalidates old token clients without changing caretaker access.

Configure the package with a hostname or address that your Home Assistant instance can use to reach the Ark. Update that setting if the Ark’s address changes. The Data Ark dashboard is `/data-ark/overview` and its source is `/config/dataark-dashboard.yaml`. A source example is `deploy/home-assistant-dashboard.example.yaml`. Household actions remain unassigned: owners subscribe their chosen actions to `household_bugout` or `dataark_health_changed`. The dashboard's bug-out button asks for confirmation.

Validation included HA's own `ha core check`, successful authenticated input validation (400 for an intentionally empty request, rather than 401), and live sensor/dashboard checks. No actual emergency operation was started by that authentication check.


### Collection notification deployment — October 28, 2026

The separate collection package is installed at
`/config/packages/dataark_collections.yaml`, alongside the original bug-out/health
package. The dashboard includes Library activity and Current collection cards.
The pre-change dashboard is `/config/dataark-dashboard.before-collections.yaml`;
a package backup before the final event-payload correction is
`/config/dataark-collections.before-payload-fix.yaml`.

Live acceptance confirmed HTTP 200 from `/api/library/changes`, both HA collection
entities, and delivery of a clearly labeled integration-test notification without
changing content. The source regression suite passed 46 tests, followed by 12
journal/package tests including the added HA event-payload schema regression.
HA's general configuration check alone did not catch an invalid package slug or
whole-dictionary event template; actual startup logs and the delivered notification
were checked. Event actions must use explicit mappings for `event_data`.

The API restart cleared its shutdown timeouts without rebooting the Pi. The
pre-install source backup is `/var/backups/dataark-ha-collections-20261028T160727Z`.
Existing publisher-check warnings are independent of the notification integration.
The Send to the Ark submission interface remains separate future work.


## Pending and performed updates

The existing durable change feed also carries update notifications; an HA installation already using `dataark_collections.yaml` needs no new credentials or inbound permissions. Events retain their sequence/cursor behavior while HA is disconnected.

- Verified publisher changes and new publication editions produce a pending-review notification. Existing content remains available.
- A newer installable signed Ark release produces an availability notification. Bootstrap kits, an older release already contained in a development build, and an inconclusive/offline check are not reported as pending software installations.
- Completed content activation and signed software installation produce completion notifications. Software messages include the release and old/new revision identifiers. Refusals, interruptions and rollbacks produce failure outcomes rather than a successful-update claim.
- A read-only OS monitor checks cached package availability and completed apt history every five minutes. It reports pending package counts and newly completed package transactions. Its first observation establishes a history baseline rather than replaying old upgrades. It does not refresh package indexes, install packages or reboot.

These use the established `suggested`, `installed` and `failed` lifecycle kinds with `action` values `content_update`, `software_update` or `os_update`. Repeated checks of the same pending version do not create repeated notifications. An offline software check retains the last known pending result. Only non-secret identifiers, counts and outcomes are published; commands, credentials and configuration bodies are excluded.

The observer is `dataark-os-update-monitor.timer`; standard systemd controls can disable it. Automatic installation policy remains separate from notification delivery.

## Browser review schedules

The health sensor’s `source_checks.browser_review` attribute includes configured installed references, review intervals, last verification, next due dates, changed flags, overdue counts, and `/capture.html`. Known HTTP 403 refusals for those verified saved copies are counted separately as `blocked_automated_checks`; they do not alone make health amber. Overdue reviews and detected changes do. Automated retries continue on the publisher schedule.

Install `deploy/home-assistant-browser-reviews.example.yaml` as an additional package to expose review and blocked-check counts plus a Data Ark browser review event and one replaceable overdue notification. It polls the existing health sensor attributes and requires no credentials. Update the health event to include `source_checks` for downstream automations. Review completion or transition to a working automatic check changes the stable fingerprint; timestamps from routine polling do not. The capture page provides the browser actions. HA does not bypass publisher restrictions or install replacements.


### Decoder-cache recovery incidents

The existing collection-change feed includes `incident_opened` / `incident_resolved` events with `action: cache_recovery`. Its notification package already accepts these kinds. Persistent recurrence or failed repair also appears as `software.cache_recovery` in `/api/health` and on the Ark's System tab. The latch survives restarts and does not depend on HA connectivity. See [automatic decoder recovery](Support.md#automatic-decoder-cache-recovery) for limits, evidence and explicit caretaker reset. Offline replay is bounded by the existing 1,000-event feed; it is not an unlimited notification store.
