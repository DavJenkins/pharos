# DEJ Software offerings

The **DEJ Software** collection is a local distribution point. **Open Communicate locally** launches the complete browser application; **All local DEJ offerings & installers** opens versioned local downloads and instructions. No prior browser cache or Internet connection is needed while the client can reach the Ark.

## Communicate

The current approved published application is preserved with all runtime assets, artwork, manifest, service worker and support-return page. Dictionaries, specialized medical terms and medication vocabulary are embedded in the application itself. The explicit Ark profile changes only the PING configuration and origin gate: a voluntary Send goes to `https://www.dejsoftware.com/api/communicate-ping`. The client sends no automatic PING, identifying data or usage history. Offline/unconfirmed sends are not queued or retried automatically. Core communication does not require PING or any external service. Source and distributed SHA-256 values record the profile transformation.

Open `/library-files/communication/communicate/index.html`. Settings, Favorites and History belong to that browser origin; they do not move automatically between the Ark's hostname, IP address and public website. Speech uses the client's speech service and requires a suitable offline voice for disconnected use. No English-only requirement applies. A browser with no working voice can still type.

Ordinary LAN HTTP is not a secure context, so service-worker registration and related browser installation/caching are unavailable. This does not prevent local page use while connected to the Ark. Trusted HTTPS is a separate capability; localhost exceptions or ignored certificate errors do not establish that it works on a fresh LAN client. Physical-client audible speech and disconnected-Ark acceptance are recorded separately in the developer punch list.

## Local installers

The collection retains the approved development-channel Communicate Keyboard APK with size, SHA-256 and signing-certificate metadata. Downloading does not install it. On Android, open the APK, approve installation from the browser, enable the keyboard and select it as the input method. Its development signature differs from Google Play, so it cannot update a Play-signed installation in place. Speech needs a client-side offline voice. The installer page identifies its actual version rather than claiming it is the newest Play release.

The locally preserved Ark bootstrap kit is a public tar.gz setup archive, not a microSD image. It contains no private credentials, unique host identity or library content. Its OS/software dependency installation still needs Internet access. Current pinned versions and provenance are on the local offerings page and `communication/sources.json`.

vCard Bridge is excluded from this distribution scope at the owner's request.

## Configuration and maintenance

`deploy/reference/communication.json` is the centralized offering registry. Each offering declares its identity, version/channel, complete hashed file inventory, directory, launch/install path, instructions, documentation and optional off-Ark resources. Adding an offering does not require adding product-specific rendering branches. The existing `communication` content recipe uses `tools/install_communication.py` and `tools/dej_offerings.py`.

Installation verifies a complete staged bundle before activation. Failed downloads or checksum mismatches retain the working edition. Replaced directories are retained under `communication/.previous/`. Generic publisher HTML snapshot updates are forbidden for application/binary assets, preventing executable pages from becoming text-only reference snapshots. The daily publisher-maintenance pass reconciles approved registry versions and repairs incomplete bundles while respecting collection disablement and explicit asset removals. It does not select unreviewed releases merely because a mutable web page changed; release pins and dependency inventories must move together.

Recovery export/mirroring includes the registry and source recipe; complete library handover/copy includes the application tree. A verified local cache restores bundles without downloading them. Use `sudo python3 /opt/dataark/tools/install_communication.py --cache /path/to/verified-content-cache` for a prepared cache, or omit `--cache` for approved publisher sources. A pinned release whose original mutable URL has changed will fail verification and retain existing content; preserving an immutable release archive is therefore part of release preparation. No private application signing keys or store entitlements belong in the recipe.
