# Software & Utilities requirements

Recovered 2026-11-29 from the related “Chat Usage Status” chat, consolidated development handoff, sections 8–14. These are requirements and assessment candidates, not claims of installed capability. Owner direction excludes vCard Bridge and keeps DEJ Software a distinct category.

### 8. Software & Utilities

Create a Software & Utilities category and relocate Kiwix Desktop for Windows from Technical Q&A.

Include other applicable offline readers, viewers and utilities.

Keep DEJ Software as a distinct category.

Consider positioning Software & Utilities near the top of Access Your Content.

### 9. Personal Reference Library

Replace the vehicle-specific manual concept with a general-purpose, caretaker-configured Personal Reference Library.

Support both externally sourced, managed resources and manually supplied documents. Suggested categories include vehicles, home appliances, heating and cooling, generators, tools and electronics. Categories should be configurable.

Extend the existing content management architecture to support household-specific resources, including:

- Importable resource configuration suitable for generation by an external AI.
- Caretaker review and approval before acquisition.
- Manufacturer, model, year and other optional identification metadata.
- Multiple related documents per product.
- Downloading, update checking, version tracking and offline availability.
- Preservation of the last successfully downloaded copy when an upstream resource disappears or becomes unavailable.
- Backup and recovery of both configuration and locally stored documents.
- Protection of manually supplied documents from automated content replacement or deletion.

The intended workflow is to photograph equipment and identification labels, use an external AI to identify the product and locate applicable documentation, and import the resulting resource configuration into the Ark.

Do not require integrated AI, physical equipment tags, QR codes, or a specialized vehicle database.

Review the existing content management implementation and propose the smallest architectural extension necessary to support this capability. Avoid duplicating existing download, update, backup and recovery machinery.

Personal Reference Library does not imply that sensitive personal documents should automatically become publicly accessible. Preserve appropriate access boundaries.

### 10. OpenPGP and GnuPG

Include OpenPGP-compatible software and documentation under Software & Utilities.

Client distribution:

- GnuPG (GPG).
- Gpg4win, including Kleopatra.
- GnuPG packages for supported Linux distributions, including dependencies necessary for offline installation.
- Equivalent tools for macOS and Android, where offline distribution is permitted.
- GNU Privacy Handbook and current OpenPGP documentation.
- Practical instructions for offline encryption, decryption, digital signatures, signature verification, key generation, backup, restoration and revocation.

Ark host capabilities:

- Install GnuPG, gpgv and appropriate supporting cryptographic utilities.
- Ensure OpenSSL, CA certificates and standard checksum utilities are installed and maintained.
- Include these dependencies in provisioning, bootstrap, software updates and recovery.
- Use publisher-provided signatures and checksums to verify downloaded software and content wherever available.
- Maintain trusted publisher keys with appropriate fingerprint verification.
- Report verification failures explicitly and preserve previously verified resources.
- Ensure applicable cryptographic operations remain functional without Internet access.

Host cryptographic capabilities are part of the mandatory Ark software baseline, even when the caretaker selects None for downloadable reference content.

The Ark is not a centralized repository for users' private keys. Protect any keys required for the Ark's own operations.

Inventory existing capabilities before adding resources.

### 11. Additional software and utilities — inventory and assessment

Evaluate the following as candidate content collections. Do not indiscriminately download everything.

| Capability | Candidate software |
|---|---|
| File recovery | TestDisk, PhotoRec |
| Disk management | GParted, Clonezilla |
| File integrity | SHA-256 utilities, hashdeep |
| Encryption | VeraCrypt, GnuPG |
| Compression | 7-Zip, ZIP, TAR utilities |
| Document viewing | SumatraPDF, Calibre |
| Office productivity | LibreOffice |
| Networking | PuTTY, WinSCP, Wireshark |
| Mapping | Offline OpenStreetMap viewers |
| Bootable recovery | SystemRescue, Raspberry Pi OS images |
| Amateur radio | CHIRP, FLdigi, JS8Call |
| Accessibility | Communicate and other offline assistive tools |

Assess usefulness, storage requirements, platform coverage, licensing, redistribution restrictions, offline installation and maintenance costs.

Locally distributed installers should be complete offline installers rather than Internet-dependent bootstrap installers.

### 12. Additional host capabilities — inventory and assessment

Inventory existing host tools and assess omissions:

| Capability | Candidate tools |
|---|---|
| Hardware diagnostics | smartmontools, nvme-cli, lm-sensors |
| Network diagnostics | dig, traceroute, tcpdump, iperf3 |
| Synchronization | rsync |
| Downloads | curl, wget |
| Data recovery | GNU ddrescue |
| Archives | tar, unzip, zstd, 7-Zip |
| Data manipulation | jq, SQLite CLI |
| System diagnostics | lsof, strace, htop |
| File identification | file |
| PDF processing | Poppler utilities |

Distinguish mandatory operational dependencies from optional caretaker diagnostic tools.

Privileged diagnostic and recovery operations must remain appropriately restricted.

### 13. Software catalog and content dependencies

Evaluate extending resource metadata to include:

- Supported operating systems and processor architectures.
- Version and release date.
- Offline installation requirements.
- Dependencies.
- Publisher and licensing information.
- Signature and checksum verification status.
- Last successful download and update check.

Evaluate expressing relationships between content and the software necessary to use it.

A Wikipedia ZIM file without a reader, encrypted material without decryption software, or a Linux package without its dependencies represents incomplete offline capability.

Provide appropriate warnings when selected content lacks the means to use it.

### 14. System Recovery collection

Evaluate a dedicated System Recovery collection containing:

- Operating system images.
- Recovery utilities.
- Bootstrap instructions.
- Dependency packages.
- Ark source code and configuration.
- Independent recovery documentation.

This collection should remain accessible from another computer even if the Ark application is completely nonfunctional.

Reconcile this with existing recovery infrastructure.
