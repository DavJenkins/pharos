# Bootstrap platform profiles

`deploy/bootstrap_platform.py` owns these public build inputs. They are loaded from `/opt/dataark/deploy/platforms/<id>.json`; selecting a profile does not itself reconfigure a running machine. No credentials or household state belong here. Profiles are versioned with software source and must travel with source-based recovery kits.

| Field | Contract |
| --- | --- |
| `schema` | Integer format version, currently 1. |
| `id` | Stable lowercase letters/digits/hyphens, at most 64 characters; must equal the filename stem. |
| `label` | Human-readable platform description. |
| `adapter` | Fixed implementation selector `debian-systemd-networkmanager`; not a command or executable path. |
| `baseline.os_id`, `baseline.version_id` | Reviewed OS identity, currently `debian` and string `13`. A label change does not establish OS compatibility. |
| `baseline.architecture` | Normalized `aarch64` or `x86_64`; discovery accepts arm64/amd64 synonyms and normalizes them. |
| `baseline.require_raspberry_pi_os` | Boolean requiring Raspberry Pi OS identity for the Pi profile; false for ordinary Linux LAN profiles. |
| `network_mode` | `hotspot` for the Pi appliance or `lan` for an existing network. LAN selection keeps the hostname and omits adding NetworkManager/dnsmasq packages through profile configuration; it does not authorize rewriting the network. |
| `acceptance` | Recorded profile status, `reference-profile` or `experimental-profile`. This is not proof that a particular new machine passed acceptance. |
| `pmtiles.version`, `pmtiles.url` | Reviewed extractor release and full archive download URL for the selected CPU. |
| `pmtiles.archive_sha256`, `pmtiles.binary_sha256` | Separate 64-character hexadecimal hashes for archive bytes and extracted executable. Both are required; verify before installing. |
| `kiwix_image` | Architecture-specific `ghcr.io/kiwix/kiwix-serve@sha256:<digest>` reference. Floating tags are rejected. |

There are no implicit alternate platform defaults: the bootstrap default profile is `raspberry-pi-debian13-arm64`. Explicit profile selection must keep its baseline, network mode and Kiwix pin consistent. These are complete reviewed profiles; do not omit fields or substitute a different CPU archive without reviewing its hashes and acceptance.

For installation and recovery procedure, see [Stock Pi setup](../../docs/30-Developer/StockPiSetup.md) and [paired recovery](../../docs/20-Administration/PairedRecovery.md). Restore matching source and profiles together. Preserve the previous source/release so a failed upgrade can roll back; never overwrite a site-specific password or network identity from a public profile.

The optional `$schema` reference is `../../config/schemas/platform.schema.json`. The bundled schema and runtime checks now reject unknown or missing fields, malformed baselines, unpinned images, invalid hashes, and artifact URLs containing credentials or non-HTTPS schemes before installation commands run. JSON Schema annotations describe fields; runtime checks additionally enforce filename identity and site/profile agreement.
