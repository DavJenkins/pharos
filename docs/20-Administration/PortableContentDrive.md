# Portable content drive: desktop to waiting Pi

## Intended deployment

Run the Data Ark on a desktop, Linux server or container with a physical external content drive. For evacuation, quiesce updates, safely disconnect that drive and attach it to a previously prepared Raspberry Pi. The Pi reuses verified installed content and the portable selection/configuration without downloading the library again, and serves it through its own configured local network or hotspot.

This is an architectural target and acceptance scenario, not a claim that arbitrary host/drive/Pi combinations have passed. Existing external-library migration and isolated container tests cover parts of the workflow; physical desktop-to-Pi evacuation remains to be qualified.

## Requirements

- The physical drive carries public content, its portable content configuration and a verified recovery/source checkpoint. Container deployments bind the actual external drive; an anonymous Docker volume on the desktop is not a portable drive.
- The waiting Pi is bootable, provisioned and tested in advance. A content drive is not a substitute for its OS, architecture-specific binaries or Wi-Fi configuration.
- Recognize the content volume by stable identity and validate its layout. Reuse verified files and refresh the reader/catalogue; do not format the volume or schedule the entire collection for download.
- Preserve portable choices while retaining the Pi's own network identity, SSH keys, credentials and Tailscale enrollment. Hardware-specific configuration must not be blindly imported from the desktop.
- Stop or finish active writes, flush and safely eject. Report a busy volume meaningfully. Unexpected removal must preserve the last verified content and provide an actionable recovery path.
- Qualify the filesystem, permissions, case handling, USB bridge/power and ARM64 reader/tool availability across the actual host pair. A portable archive can be architecture-independent while its installer or reader executable is not.
- The reverse move back to the desktop must preserve the Pi's verified updates and portable selections. Keep both sides of divergent configuration until resolved.
- Registered appliance manuals and label references travel with the public library. Host credentials remain on their own host. Confidential personal backups must be encrypted before storage; caretaker authorization controls their propagation, and moving mirrored settings alone does not authorize copying backup files.

## Acceptance

Use expendable media and a prepared Pi. Record source host/container build, Pi build, volume identity/filesystem, power/bridge, file hashes, selected collections and network state. With both hosts' upstream disconnected, transfer the safely ejected drive and verify actual articles/images, PDFs, maps, radio data and local software from a fresh client. Confirm no replacement downloads, no imported host credentials and correct Pi hotspot behavior. Reboot and repeat in reverse. Include a busy-write refusal and interrupted/unclean-removal case without risking the live library. Separately verify caretaker-authorized encrypted-backup transfer without requiring a decryption key.

See [paired-media recovery](PairedRecovery.md), [external library transition](SystemCardLibrary.md), [container deployment](Container.md) and the [remaining acceptance work](../30-Developer/RemainingPunchList.md).

## Public content and optional encryption

Appliance manuals, label photos and ownership records are ordinary publicly readable content. Register saved references in the library to include them in its portable configuration and recovery recipe. Confidential material must be encrypted before storage, with no default recipient key. Stored ciphertext remains publicly retrievable without a decryption key. See the [family encryption and retrieval design](../30-Developer/FamilyBackupEncryption.md).
