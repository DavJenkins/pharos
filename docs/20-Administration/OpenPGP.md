# OpenPGP software and offline use

Open Software & Utilities on the dashboard, then **Encryption software & guides**. The public software collection contains Gpg4win/Kleopatra for Windows, its matching source archive, detached signatures, publisher public keys, license notices, the GNU Privacy Handbook, the current GnuPG manual and OpenKeychain for Android with its corresponding source.

Full Windows and Android installers are locally downloadable with source and verification material. Windows RSA-3072 backup restoration passed. Follow-up testing also passed passphrase-protected Ed25519/Curve25519 restoration and the GnuPG-specific `mode1003` backup format; ordinary unprotected Curve25519 exports still fail restoration in the tested build. See below. Android offline installation, launch and key generation passed on a clean Android 15 emulator; full backup/restore and physical devices remain untested. Debian 13 ARM64 and AMD64 bundles passed clean offline tests and are locally available, with pinned [public recovery downloads](https://github.com/DavJenkins/dej-software-downloads/releases/tag/ark-debian13-openpgp-20261129). No macOS package is provided.

The Ark host already has GnuPG, gpgv, OpenSSL, CA certificates and SHA-256 utilities. These are mandatory provisioning dependencies, including installations selecting no downloadable reference content. Container builds include the same cryptographic baseline. Package updates maintain the installed host tools; no separate keyserver dependency is needed for offline operations.

## Your own computer and keys

Run the following on your own computer after installing GnuPG, or use Kleopatra's corresponding actions. Replace `YOUR_KEY` and `RECIPIENT_KEY` with full fingerprints you have checked. Public keys may be shared; private keys and their backups must stay on private storage, never the Ark's public content drive.

```sh
gpg --full-generate-key
gpg --list-keys --with-fingerprint
gpg --armor --export YOUR_KEY > public-key.asc
gpg --import recipient-public-key.asc
gpg --fingerprint RECIPIENT_KEY
gpg --output document.gpg --encrypt --recipient RECIPIENT_KEY document.pdf
gpg --output recovered.pdf --decrypt document.gpg
gpg --armor --detach-sign document.pdf
gpg --no-auto-key-retrieve --verify document.pdf.asc document.pdf
```

Check a recipient's fingerprint through a separate trusted channel before encrypting. A valid signature establishes which key signed the exact bytes; identifying its owner still depends on how you established trust in that key. Offline verification requires the correct public key to be available already.

## Backup, restore and revocation

Windows acceptance note: Gpg4win 5.1.2 / GnuPG 2.5.24 passed clean network-disabled installation, RSA-3072 operations and private-key restoration. Follow-up tests isolated the original Curve25519 failure to ordinary exports of **unprotected** disposable keys: the imported encryption subkey was unavailable. Passphrase-protected Ed25519/Curve25519 keys restored and decrypted successfully with both ordinary and backup exports. GnuPG's `mode1003` export restored and decrypted both protected and unprotected test keys. The source key directory was unavailable during these restore tests, so success did not depend on its agent cache. This is a tested backup path, not an upstream fix or certification of every key/export combination. Kleopatra's interactive backup UI remains untested. Native Debian Curve25519 backup/restore also passed.

Keep the passphrase and a private key backup accessible to you on separate private media. A public-key export cannot restore a lost private key.

```sh
gpg --armor --export-options mode1003 --output private-key-backup.asc --export-secret-keys YOUR_KEY
gpg --export-ownertrust > ownertrust.txt
gpg --output revocation.asc --gen-revoke YOUR_KEY
```

This GnuPG-specific backup format requires GnuPG 2.4 or later; it is not a portable interchange format for arbitrary OpenPGP applications. It preserves existing private-key protection and does not add a passphrase to an unprotected key. See the [upstream export/import contract](https://www.gnupg.org/documentation/manuals/gnupg/GPG-Input-and-Output.html).

Restore on a trusted computer with `gpg --import-options restore --import private-key-backup.asc`, then `gpg --import-ownertrust ownertrust.txt`. Confirm the fingerprint and test decryption of an expendable test file. The key's passphrase is required for protected operations. Treat the revocation certificate as sensitive: anyone holding it can revoke that key. To revoke, import it with `gpg --import revocation.asc`, export the revoked public key and distribute that update to correspondents. Offline recipients learn about revocation only when they receive an updated key or revocation certificate.

## Publisher verification and maintenance

Gpg4win 5.1.2 was acquired from the [official download page](https://www.gpg4win.org/download.html). Installer and source SHA-256 values matched that page; both detached signatures verified with fingerprint `02F38DFF731FF97CB039A1DA549E695E905BA208`, listed on the [official release-key page](https://www.gnupg.org/signature_key.html). Windows Authenticode validation also succeeded. The separate temporary verification keyring is not a user's personal keyring.

The reviewed registry is `deploy/reference/software-utilities.json`. Complete bundles are verified before activation, previous editions are retained, routine maintenance checks their approved hashes, and recovery exports include the catalogue and supporting files. A new executable release requires updated reviewed pins, matching source and verification evidence; a changed webpage is never installed as executable software. Failed acquisition or verification leaves the installed bundle intact.

Matching source is distributed alongside the Windows installer as required by the [publisher's distribution guidance](https://www.gpg4win.org/license.html). The official manuals retain their embedded license notices. The older GNU Privacy Handbook explains concepts; use the current GnuPG manual for current options and defaults.

[Software & Utilities assessment](SoftwareUtilities.md) · [Content restoration](ContentRestoration.md)

## Debian 13 client installation

Choose the ARM64 or AMD64 bundle matching your Debian 13 (trixie) computer. Each archive includes the full 68-package dependency closure, corresponding source, signed Debian repository metadata and licenses. Extract it and run `./install-offline.sh --check`. To install or upgrade the included packages, explicitly run `sudo ./install-offline.sh --install`. No downloads occur and system repository configuration is not replaced. Other Linux distributions are not supported by these snapshots.

The complete archive SHA-256 is pinned in the Ark software registry and published with the release. The archive itself has no detached DEJ OpenPGP signature; Debian repository signatures were verified during acquisition and the original signed metadata is retained inside. New snapshots need the same source, verification and clean offline tests before their pins are updated.
