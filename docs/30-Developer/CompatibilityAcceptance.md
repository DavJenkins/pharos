# Compatibility acceptance reconciliation

Reviewed November 29, 2026. This maps the 15 compatibility checks to implementation evidence. “Partial” is not a failed test or a support promise; it identifies acceptance not established by the cited result. Historical frozen builds, the current source review and physical hardware remain distinct.

| ID | Check | Status | Evidence | Remaining boundary |
| --- | --- | --- | --- | --- |
| C01 | Implementation and source inventory | Reviewed | Current local checkout and CodexPunchList; uncommitted work preserved | Review/commit selected changes before assigning a public signed release |
| C02 | Exact hardware, OS and artifact identity | Partial | FrozenBootstrapReplay.json, physical replay evidence, new VM source-zip hash and container image identity | Complete power/cooling/bridge and exact image records for every physical qualification |
| C03 | Clean installation, repeatability and reboot | Partial | Clean physical 2245a6c bootstrap; October ARM64 software-phase replay; current API on fresh COW VM and reboot | Repeat latest full installer/idempotence on approved clean target; uninstall acceptance |
| C04 | Absent/wrong/delayed/read-only/corrupt media | Partial | Physical no-external-drive bootstrap; external-drive migration; read-only VM and container media; safe-path tests | Wrong UUID, delayed enumeration and corruption matrix on expendable media |
| C05 | Fresh-client offline content, portal and connectivity | Partial | Earlier physical phone/article tests; current fresh-browser prototype and fully network-disabled container | Genuinely unused physical client, disconnected Ark, audible speech and portal across devices |
| C06 | Mirrored configuration and conflicts | Partial | Current root/admin export and public mirror; source editor stale-edit protection and private-section preservation tests | SSD mirror divergence resolution and interrupted whole-mirror publication are not established by source-editor tests |
| C07 | Replacement content drive and presets | Partial | Verified physical copy/switch/reboot; isolated None/Minimal/Recommended/Full capacity and queue tests | Complete selected-library reconstruction on blank spare with exact release |
| C08 | Replacement system card from surviving content drive | Partial | Fresh stock-OS bootstrap and retained original-build provenance established | No conclusive untouched fully offline SSD-only-to-boot-card reconstruction record |
| C09 | Seed-only recovery | Outstanding | Platform-kit architecture and selection tests; no new supported downloadable release asserted | End-to-end seed-only recovery and dependency availability/size acceptance |
| C10 | Interrupted restoration, cancel and resume | Partial | Isolated real-worker cancellation, partial retention and transaction tests passed | Physical interruption/reboot during download, verification and publication on expendable media |
| C11 | Software update versus content update | Passed bounded scenarios | Earlier signed recipient updates/rollback; current QEMU real service update, failed-health rollback, abrupt worker exit and recovery passed | Physical power-loss remains separate; new signed release not published |
| C12 | Images, scripts, first boot and CPU mismatch | Partial | Pinned physical card bootstrap, recipient setup records and platform rejection tests | Latest downloadable artifact, minimum physical card size and full offline installer qualification |
| C13 | Additional boards/OS/VM/container portability | Partial | Generic ARM64 QEMU verified with current API/reboot; AMD64 container built and tested without networking and across recreation | Pi 5/other SBCs, native AMD64 VM and additional Linux distributions remain unqualified |
| C14 | DEJ offerings on unused client with no upstream | Partial | Local complete bundles/fresh-profile tests; ordinary HTTP secure-context limitation documented; vCard Bridge excluded | Physical disconnected-client and device voice/installability acceptance |
| C15 | Private equipment-document lifecycle | Passed bounded scenarios | 11 product records/10 document entries; approval/acquisition/manual protection/private backup+offline restore; container persistence passed | Unresolved label identification and physical offline-client confirmation |

## Evidence locations

- [Generic ARM64 VM](../20-Administration/Emulator.md) and [frozen replay](../20-Administration/FrozenBootstrapReplay.md).
- [Physical clean-card and external-drive replay](../20-Administration/PhysicalRecoveryReplay.md).
- [Signed update and rollback history](../20-Administration/ReleaseAudit.md).
- Current independent evidence is retained privately on the development computer under `output/independent-vm-20261129`, `output/container-independent-20261129`, and `output/configuration-schema-evidence.json`. These paths are acceptance artifacts, not downloadable product resources. They contain no production signing keys or customer PING submissions.

The current container is a nonprivileged Linux AMD64 application distribution with read-only media and separate private state, not a full virtualized host. Its current image is approximately 551 MiB. The current VM uses generic ARM64 virtual hardware, not Pi radio/USB/firmware emulation. Neither result qualifies a new physical board.

Source-editor conflict protection does not prove conflict handling for independently edited SSD mirrors. Per-file atomic replacement does not prove a transaction across the whole mirror. Keep those gaps explicit rather than checking them off from related unit tests.
