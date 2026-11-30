# Family backup encryption and retrieval

Approved architectural decisions — November 29, 2026. **Implementation pending.** The tested source baseline is checkpoint `91fcb486b8360f32af85421711d9f740f4a9b55a`; its 928 Python tests/343 subtests and 37 JavaScript tests do not establish acceptance of this new feature. Source: the owner's handoff and the Family backup encryption section of the Hardware & Deployment Compatibility Page.

## Scope and document classification

Use one optional encryption/decryption plug-in within the existing family-backup subsystem. Do not introduce a general transformation pipeline. Without the plug-in, ordinary permitted backup and retrieval still work.

Publicly available appliance manuals are ordinary Ark reference documents, with ordinary storage, indexing, searching and retrieval. Owning the appliance does not make its published manual private. Equipment ownership/association, location, serial-label photographs, supplied personal material and family backups remain private. A public manufacturer's PDF must not carry the owner's equipment record or label into public search.

Current Personal References makes every imported manual private. Reconcile this through a public-reference versus personal-document workflow and a reviewed migration; do not silently publish existing private records. Public reference documents should use existing collection maintenance and recovery, rather than an unrelated second library. Family material remains outside public browsing and search, whether encrypted or plaintext.

## Backup and public recipients

The caretaker can paste/import a public key, retrieve one through an explicit bounded HTTPS/key-directory lookup, or select a previously approved key. Validate format, supported encryption capability and full fingerprint before approval. Display the source and fingerprint; a directory result is not proof of the recipient's identity. Provide a test-encryption operation. Approved public keys and nonsecret policy can persist; never treat them as private decryption keys.

The caretaker predetermines failure behavior. Do not silently change policy during a failure.

| Policy | Required behavior |
| --- | --- |
| Require encryption | Skip the affected new backup if encryption fails; retain source and previous successful backups, and report the failure. |
| Prefer encryption | Permit a private plaintext backup only under this explicit preselected policy; clearly report the fallback and its protection status. |
| Ask caretaker | Hold the affected backup pending an explicit decision; do not silently publish plaintext or keep unrelated work locked indefinitely. |

Report actual encrypted/plaintext/skipped/held/failed outcomes. Preserve originals and last successful copies. Never conceal failure or silently discard documents. Existing stored plaintext is not retroactively encrypted by changing policy.

## Intelligent retrieval

All family retrieval remains caretaker-authenticated. Having no decryption key is different from having no authorization.

| Stored file / session | Normal Download | Notice |
| --- | --- | --- |
| Plaintext, no private key | Return unchanged. | Ordinary stored file. |
| Plaintext, private key supplied | Return unchanged; do not try to decrypt. | File is not encrypted. |
| Ciphertext, matching key available | Decrypt and return verified plaintext. | Explain that the download is decrypted. |
| Ciphertext, no matching key | Return the encrypted original. | A suitable key is needed to read it elsewhere. |
| Wrong passphrase/key, corruption or other decryption failure | Report failure and preserve/offer the encrypted original. | Never mislabel failure as successful decryption. |

Always provide a conspicuous secondary **Download as stored** action. It bypasses decryption even with a matching key and returns byte-identical stored data. Encrypted originals remain retrievable with no key, after cancellation and after decryption failure. Retrieval never rewrites the saved original. Plaintext is not released as verified output until cryptographic integrity checks succeed. Bound input/output size, decompression and execution time; resource-limit failure preserves original retrieval.

## Session-only sensitive material

Private keys and passphrases are optional and supplied on demand for the authenticated browsing session. They are not needed for ordinary Ark operation. Do not place them in configuration, mirrors, backups, databases, browser local/session storage, URLs, process arguments, application logs or persistent caches. Do not retain decrypted temporary files or decrypted search indexes.

Prefer client-side decryption in a session-scoped worker so private keys and plaintext never reach the Ark. Verify offline dependency availability and local HTTP/browser security restrictions before selecting an implementation. Clear sensitive references promptly on explicit lock, logout, inactivity expiry, cancellation, navigation/session closure and worker termination. Browser/OS memory erasure is not an absolute guarantee; test actual caching, swap and crash-dump behavior instead of claiming zero disk writes by assumption. A user deliberately saving a decrypted download is distinct from application persistence.

Any Ark-side alternative requires its own reviewed temporary-exposure design, authenticated isolation, bounded cleanup and tests. Do not substitute a persistent GnuPG home/private-key import for session-only handling.

## Mirroring and caretaker-controlled propagation

Mirror approved portable configuration and public-recipient settings under their intended access boundary. Private task details and recipient identity data must not become anonymous public metadata merely because a drive is portable. Session private keys, passphrases and decrypted data never enter any mirror or recovery artifact.

During SD/SSD replacement, regeneration, cloning, seed restoration or desktop-to-Pi evacuation, ask independently whether to propagate personal/family backup content. Configuration propagation does not authorize copying family files; providing a decryption key does not authorize propagation. Permit copying verified ciphertext without decrypting it or supplying a key. Retain protected access, verify hashes, resolve divergent configuration and preserve source data. Unencrypted personal backups require an appropriate private destination; do not place them into an anonymous share as a convenience.

## Current gaps and implementation order

Existing `app/services/bugout.py` validates only `method: none|openpgp` and one local public-key filename. `tools/bugout_worker.py` already streams encryption to GnuPG and preserves existing successful files, but this is not the proposed recipient UI, failure-policy set or session decryption plug-in. Existing Bugout documentation explicitly permits public access to some snapshot outputs; that legacy behavior is not the new private-family contract.

1. Establish public-reference versus private-family/label boundaries, including legacy snapshot discovery/access and explicit migration of existing private manuals. Do not enable session decryption on a public download path.
2. Add the bounded recipient/fingerprint/test-encryption workflow and documented failure-policy validation to the existing subsystem.
3. Implement session-only decryption and intelligent retrieval, keeping **Download as stored** independent of key availability and plug-in health.
4. Add separate caretaker propagation choices to existing mirrored-configuration/recovery/clone workflows.
5. Run the acceptance matrix, privacy leakage review and physical/offline client checks before production activation. These steps are open work, not completed features.

## Acceptance matrix

Every row below is **Pending** for the new feature. Use disposable keys, synthetic files and isolated backup stores; never production aggregate statistics or household secrets as fixtures.

| ID | Acceptance requirement |
| --- | --- |
| FB01 | Plug-in absent/disabled: ordinary backup/retrieval works; no automatic key lookup or external request. |
| FB02 | A public appliance manual uses ordinary library access/search; ownership/label/private metadata and family files are absent from public paths. |
| FB03 | Public-key paste/import/HTTPS/directory/previous-key paths validate fingerprint and capability; malformed, wrong, oversized and unreachable sources fail safely. |
| FB04 | Encrypt synthetic bytes and decrypt with the matching session key/passphrase; exact plaintext hashes match and stored ciphertext remains unchanged. |
| FB05 | Plaintext with/without a supplied key follows the retrieval table; no attempted decryption and no false failure. |
| FB06 | Ciphertext without a matching key remains downloadable, under normal retrieval and **Download as stored**. |
| FB07 | With a valid key, **Download as stored** still returns exact ciphertext; it does not invoke decryption. |
| FB08 | Wrong key/passphrase, corrupted or malicious ciphertext, timeout/output limit and cancellation retain original download and expose no unverified plaintext. |
| FB09 | Require/prefer/ask policies produce skipped/reported-plaintext/held outcomes; sources and earlier successful backups survive every failure. |
| FB10 | Authentication, cross-origin, concurrent sessions and key/session expiry isolate sensitive material; lock/logout/navigation clears the session. |
| FB11 | Inspect logs, process arguments, databases, config/mirrors, temporary files, browser caches/storage, swap and crash dumps for key/passphrase/decrypted-output leakage. State any remaining platform limits. |
| FB12 | Regenerate either medium, clone, restore a seed and evacuate desktop-to-Pi: configuration and family-file propagation are separate choices; copying ciphertext needs no private key. |
| FB13 | Test disconnected retrieval on an unused client; verify locally supplied crypto dependencies, secure-context limitations, large files and actual downloaded bytes. |
| FB14 | Verify legacy public snapshots and formerly private manuals follow an explicit migration choice; no surprise publication, deletion or loss. |

See [remaining punch list](RemainingPunchList.md), [portable content drive](../20-Administration/PortableContentDrive.md), [Bugout baseline](../20-Administration/Bugout.md) and [Personal References](../20-Administration/PersonalReferences.md).
