# Reference configuration contracts

These are reviewed source inputs and observed service examples, not a directory that is blindly copied over a running appliance. The owning installer or collection tool decides the installed destination and validates inputs. See [configuration ownership](../../config/README.md) and the [architectural requirements](../../docs/30-Developer/Architecture.md#architectural-principles).

| Files | Purpose and owning contract |
| --- | --- |
| `vehicle-manual-finders.json` | Official manufacturer selection pages for Personal References. Fixed HTTPS URLs, unique make/aliases and instructions; no VIN or household defaults. [Vehicle identification and configuration](../../docs/20-Administration/PersonalReferences.md#vehicle-configuration-and-operation). |
| `communication.json` | DEJ offerings, pinned complete application/package inventories and local distribution. [Communication tools](../../docs/20-Administration/CommunicationTools.md). |
| `software-utilities.json` | Versioned complete software bundles, platform requirements, verification, notices and installation instructions. [Software & Utilities](../../docs/20-Administration/SoftwareUtilities.md). |
| `development-tools.json` | Selected development tooling and platform limitations. [Software & Utilities](../../docs/20-Administration/SoftwareUtilities.md). |
| `capture-sources.json`, `browser-capture-policy.json` | Verified browser-import sources, manual review intervals and exceptions. [Browser capture](../../docs/20-Administration/BrowserCapture.md). Intervals ending `_days` are calendar-day counts; review schedules do not imply an Internet download occurred. |
| `reference-checks.json`, `edition-discovery.json`, `source-tls.json` | Publisher verification, edition families and narrowly scoped TLS exceptions. [Edition discovery](../../docs/20-Administration/EditionDiscovery.md), [source repair](../../docs/20-Administration/Library.md). An exception for one publisher must not disable certificate verification globally. |
| `callsign-sources.json`, `radio-pools.json` | Amateur-radio bulk sources and study-pool editions. [Offline references](../../docs/20-Administration/OfflineReferences.md). Source identity, publication edition and installed availability are separate concepts. |
| `curriculum-catalogue.json`, `curriculum-settings.json` | Curriculum resource catalogue and installer policy. [Curriculum](../../docs/20-Administration/Curriculum.md). |
| `family-catalogue.json` | Family and practical reference resources. [Family resources](../../docs/20-Administration/FamilyResources.md). |
| `forms-catalogue.json` | Forms, fixed tax-year identities and source metadata. [Forms](../../docs/20-Administration/Forms.md). A new year must not silently relabel an old form. |
| `resilience-catalogue.json`, `resilience-settings.json` | Resilience references and selected Massachusetts statutory chapters. [Offline references](../../docs/20-Administration/OfflineReferences.md). Chapter numbers are identifiers, not numeric ranges. |
| `jurisdictions.json`, `us-code-release.json` | Jurisdiction sources and U.S. Code release identity. [Jurisdictions](../../docs/20-Administration/Jurisdictions.md). |
| `content-gaps.json` | Explicit collection gaps and constraints. [Content gaps](../../docs/20-Administration/ContentGaps.md). A recorded candidate is not an installed resource. |
| `ma-building-introduction.json` | Reviewed building-code introductory capture metadata. [Browser capture](../../docs/20-Administration/BrowserCapture.md). |
| `osm-caribbean.json`, `osm-massachusetts.json`, `osm-usa.json` | Geographic bounds, archive sources and map extraction policy. [Maps](../../docs/20-Administration/Maps.md). Coordinate order and source archive identity must be checked by the map tool; sizes are not download progress. |
| `vehicle-manuals.json` | Generic factory vehicle-manual catalogue. [Personal References](../../docs/20-Administration/PersonalReferences.md) is the private household workflow. Factory defaults contain no owner's Honda inventory. |
| `holiday-themes.json` | Calendar-based appearance policy. [Personalization](../../docs/20-Administration/Personalization.md). |
| `*.service`, `fstab-content.example`, `boot-config.observed.txt` | Installed service, mount and boot reconstruction examples. [Configuration](../../docs/20-Administration/Configuration.md). Confirm device identity and installed unit ownership; never copy observed disk UUIDs to another appliance. |
| `alaska-intermediate.pem` | Public publisher certificate-chain material used by the scoped source TLS policy. Contains no private key; review trust changes through the source-verification contract. |
| `apache-vhost.conf`, `kiwix-compose.observed.yml` | Observed Apache/Kiwix reconstruction references. [Configuration](../../docs/20-Administration/Configuration.md). An observed image tag is not a release pin; installed configuration must be inspected separately. |

## Shared resource field meanings

Stable `id` values join catalogues, installed state and retained versions; changing an ID is not a title edit. `title` and `description` are human-readable text. `url` is the acquisition address, while a publisher/source page establishes provenance and may be a landing page rather than the file. `path` is an owning collection's relative content path unless its contract explicitly specifies otherwise. `bytes` is an exact byte count; `max_bytes` is a ceiling, not an estimate; `sha256` is a 64-character hexadecimal digest of the complete file. Versions and dates describe publisher editions, not acknowledgments that a file was downloaded. `enabled` is a boolean policy choice and must survive upgrades.

Complete bundles activate only after all required files validate. Preserve their license, source and signature/key companions. Public metadata must not contain caretaker credentials, private signing keys or household details. A publisher failure retains the installed copy; a source-setting edit must not race an in-flight activation.

## Maintenance rule

Document new fields in their owning guide and validation code together. JSON does not allow comments: use descriptive names and a bundled schema where available; do not invent comment fields that a strict consumer rejects. This index provides ownership and navigation. It does not certify that every legacy field already has a complete schema or adequate validation.
