# Personal Reference Library

Open **Manage Library → Personal References**. Appliance and vehicle records, manuals and label photographs are readable without a password. Unlock with the caretaker password to add equipment, upload documents, change sources or restore a reference backup.

## Add a vehicle and find its owner's manual

Unlock, then choose **Vehicle** under **Add equipment → Equipment type**. Use any of these paths:

- Choose a clear JPEG or PNG of the VIN plate or door tag and press **Read VIN photo**. Select a recognized VIN and check every character against the displayed photo. Ambiguous letters are not silently changed into digits. The reader does not decode barcodes.
- Type the complete 17-character VIN yourself. Optional model year can help identification.
- Enter a name, year, manufacturer and model manually. A VIN and Internet connection are not required to save equipment or use saved manuals. Older vehicles without a 17-character VIN use this path.

**Identify vehicle with NHTSA** explicitly sends the entered VIN and optional year to the [NHTSA vPIC decoder](https://vpic.nhtsa.dot.gov/api/). The image stays on the Ark. Review the returned year, make and model before **Save equipment**; incomplete decoding is identified as incomplete. vPIC primarily covers US-market vehicles and cannot establish that a manual covers a particular trim, market or powertrain. An unavailable decoder never prevents manual entry.

**Find official owner's manuals** selects an official manufacturer finder using the entered manufacturer; it does not transmit the VIN. Initial finders cover Honda, Toyota, Ford and Nissan. The link is a manufacturer selection page, **not a verified exact PDF match**. Other makes can use a manufacturer page or a downloaded PDF through **Add manual**. Interactive manufacturer sites may not expose PDF links to the Ark; open their finder in the browser, download the correct document, then upload it.

**Save equipment** saves the reviewed identification and, if selected, the label photo using the existing versioned PDF store. Photo analysis alone saves no equipment or photo. Saved VINs and photos are publicly readable references and are included in **Download reference backup**, with document versions. If equipment saves but its photo fails, the message says so; retrying saves the photo against the same equipment ID. Existing vehicle references can be edited without losing linked manuals or parent relationships.

Choose **Add manual** on the saved vehicle card. Its finder page and year/model check are prefilled. Upload the manufacturer's PDF, or supply a direct publisher PDF and use the existing applicability inspection and confirmation. Documents can reference more than one equipment ID in advanced configuration, avoiding repeated copies for vehicles sharing a manual. Public **Vehicle Manuals** remains the catalogue of configured vehicle references; personal vehicles are not inserted into distribution defaults.

### Vehicle configuration and operation

The optional product `type` is `equipment` or `vehicle`; categories remain your own labels. Optional `vin` is a confirmed uppercase 17-character VIN without I, O or Q. `year`, `manufacturer` and `model` hold reviewed details. No NHTSA response history or photo-upload session state is retained separately. Reference backups preserve these product fields and saved label PDFs through the existing backup/restore mechanism.

`deploy/reference/vehicle-manual-finders.json` is the central source configuration, shipped through the software updater. `schema` is `1`; `description` explains its scope. Each `makers` entry has a unique `make`, optional alternate names in `aliases`, an official HTTPS `url` without embedded credentials, and human-readable `instructions`. Validate a manufacturer's official page before adding it. URLs are fixed selection pages: no VIN substitutions, executable templates or guessed PDF addresses. Malformed registry entries fail validation. The registry contains no household vehicles or credentials.

Local photo reading uses Tesseract (English alphanumeric label recognition) and Pillow; without OCR the UI explains manual entry. Photos are limited to JPEG/PNG, 12 MiB and 20 megapixels. OCR runs with one worker thread and a 25-second limit. Analysis is transient; saved label PDFs strip embedded image metadata. NHTSA identification has a fixed HTTPS destination, no redirects, a 15-second network timeout and a 128 KiB response limit. Neither reading nor saving a photo initiates an online VIN lookup.

## Public content; encrypt confidential material

Content stored on the Ark is publicly accessible. Appliance manuals and label photographs are ordinary references. Do not use an authenticated plaintext folder as a substitute for encryption: confidential material must be encrypted before storage. Private decryption keys and passphrases are session-only and must not be stored with the library.

Choose **Add to reference library** beside a saved document to register a public copy through the normal library configuration publisher. This works for acquired manufacturer manuals, supplied PDF manuals and label photos. It uses the existing Repairs & Maintenance collection, publisher checks, configuration mirror and content recovery paths, not a separate public document service. It preserves the saved original. Existing registered publisher editions are not downgraded. A locally supplied PDF/photo has no automatic publisher download; retain its actual bytes in a backup or portable content copy.

The action queues normal configuration publication and displays its result. Conflicting library work or unpublished configuration edits cause an actionable error instead of overwriting them. No per-document privacy questionnaire is required. Family backups needing confidentiality require encryption; reference backup ZIPs are ordinary copies of these public appliance references.

## Add equipment and documents

Use **Add equipment** to enter a name, category, manufacturer and model. Save, then choose **Add manual** on its card. Upload a PDF, or select a publisher download and provide the PDF address, a model/publication number printed inside it, and the reason it applies. Confirm the match; the Ark acquires, verifies and maintains publisher documents automatically. **Edit equipment** corrects labels without losing existing manuals or parent relationships. **Change source** repairs a moved publisher address. **Find manufacturer manuals** opens an explicit Internet search; search results are not verified matches. No JSON is needed for these ordinary tasks.

The advanced import remains available for bulk configuration. Import a JSON resource configuration, review the preview and approve it. Preview performs no downloads. Approval merges the named records without deleting others. Approval automatically starts acquisition of due managed publisher documents; **Check documents** is an optional immediate retry. Routine library maintenance checks them weekly and retries failed checks daily. Container installations check for due work hourly. Installed copies survive publisher failures, and earlier versions remain available beside each document.

Use **Download configuration** to obtain your current configuration for editing or for an external assistant. This is an explicit local download; the Ark does not send it to an AI service. Include all referenced products and any parent products in an imported file. Product categories are your own labels, not a fixed vehicle-specific list.

```json
{
  "$schema": "/assets/schemas/personal-reference.schema.json",
  "description": "Private household references; not for public distribution.",
  "schema": 1,
  "products": [
    {"id": "garage-freezer", "title": "Garage freezer", "category": "Appliances", "manufacturer": "Example", "model": "F100"}
  ],
  "documents": [
    {"id": "garage-freezer-guide", "title": "Owner guide", "products": ["garage-freezer"], "mode": "manual"}
  ]
}
```

Product fields are `id`, `title`, `category`, and optional `manufacturer`, `model`, `year`, `parent_id`, `identification`. Leave uncertain model numbers out and explain what is pending in `identification`. An associated engine or indoor air-conditioning unit can refer to its parent product. Multiple documents can belong to one product; one shared document can name several products without duplicating its bytes.

Document fields are `id`, `title`, `products`, `mode`, and optional `url`, `publisher`, `kind`, `validation_text`, `applicability`, `source_page`. IDs use lowercase letters, digits and hyphens. No scripts, commands or arbitrary destination paths are accepted.

For an automatically maintained manufacturer PDF, choose `mode: "managed"`, provide its public HTTPS `url`, an `applicability` statement explaining the verified model match, and `validation_text`, a list of text fragments that the acquired PDF must contain. `source_page` records the manufacturer page establishing that match. A label photograph or an external assistant's suggestion alone is not proof that a particular service manual applies.

Choose **Label photo** on an equipment card to upload a JPEG or PNG (up to 12 MiB and 20 megapixels). The Ark strips image metadata, saves a normalized PDF in the same versioned document store and includes it in existing backups. Local Tesseract OCR reads the label where installed; it sends nothing to an external recognition service. **Review equipment details** copies the proposed model into the edit form; check it against the photo and save explicitly. A failed reading retains the photo and does not change the model. New Debian/Pi and container builds include Tesseract and its English recognition data; additional scripts/languages need their own language data. Existing hosts without it retain photo upload and manual entry; administrators can add `tesseract-ocr tesseract-ocr-eng` through the OS package manager.

For a publisher source, **Check PDF for this model** explicitly downloads and reads the first 20 pages. It reports whether the entered model/publication text appears and shows an excerpt. It neither registers nor installs the candidate. Confirm manufacturer and model coverage before saving; matching text alone is not proof. A manual which lists a family rather than the full equipment model needs that family identifier and an explicit applicability explanation. **Find PDFs on this page** reads a manufacturer manuals page you choose and lists its direct PDF links. It does not crawl other pages or treat a discovered link as a verified model match. Choose a candidate, check its model text and confirm coverage. Publisher sites that require JavaScript, block downloads or provide no direct PDF links still need an explicit search/manual upload. Manufacturer-page and search links are explicit Internet resources.

## Supply your own PDF

For `mode: "manual"`, choose the PDF next to the configured document and select **Save manual PDF**. PDFs are limited to 64 MiB each. Configured text checks also apply to manual files when supplied. A manual file is never an automatic replacement target. A later manual upload retains its previous version, and its record cannot silently be converted into a managed download.

Downloaded documents retain publisher notices. The Ark does not establish redistribution permission for household documents. Private keys, passwords and confidential router/VPN backups must not be added as plaintext references.

## Progress and problems

**Check documents** starts one bounded job. Its progress displays the number checked and the current reference. Another check is disabled while that job runs. Unrelated configuration can be reviewed and changed; if a document's settings change during acquisition, the stale candidate cannot replace its copy. Large configurations resume remaining due work on subsequent maintenance runs. A failed document reports its problem while its last successful PDF stays downloadable.

## Backup and recovery

**Download reference backup** saves configuration, all saved PDF versions and their hashes in one ZIP. Keep an independent copy. Select that ZIP under **Restore references**, explicitly confirm and restore. Files and hashes are validated first. Restoration adds missing records and preserves documents already present; it never fetches files from the Internet. The web backup limit is 1 GiB.

Native installations include these references in the existing daily board-backup schedule and in the protected appliance configuration capture. The protected capture also contains operational credentials; it is not an ordinary library document. They are separate from a public content-drive clone or `DATA-ARK-CONFIG` mirror: those deliberately exclude household state.

Administrators can use `tools/personal_reference.py backup PRIVATE.zip` and `tools/personal_reference.py restore PRIVATE.zip` under the account owning reference storage. A private appliance capture contains `private/personal-references.zip`; restore that file through the same validated tool after recovering the host. Do not copy a live SQLite database by itself: the corresponding immutable PDF files are required too.

Container storage is retained in the existing private state volume, independently of read-only external content media. Save the downloadable reference backup outside that volume for disaster recovery.

## Self-documenting configuration

The [bundled JSON Schema](/assets/schemas/personal-reference.schema.json) describes every import field, allowed values, limits and acquisition policy. Downloaded configurations include its `$schema` reference and a human-readable handling description. Runtime validation remains authoritative, including model-text checks, stable-ID conflicts, safe publisher addresses and manual-file protection. Unknown fields are rejected; they cannot become commands or implicit behavior.

### Publication input contract

`POST /api/personal-reference/public-preview` accepts exactly `document` (a saved reference ID) and `title` (1–300 characters); it returns the public asset metadata and a one-use review token. The UI performs this technical staging internally after **Add to reference library**. `POST /api/personal-reference/publish-reference` accepts exactly `token` and `confirm_public: true`; the existing root library helper queues the configuration publisher. Tokens expire after 1,800 seconds, active claims are bounded to 360 seconds and the pending set is limited to 100. Changed reference bytes/settings require a fresh stage. These are transaction guards, not a separate confidentiality category. The fixed helper parses/copies reference input as the Linux admin account and never accepts arbitrary source or destination paths.

Recovery `direct_files` records for uploaded PDFs/photos set `local_only: true`, a byte count and SHA-256, and omit `url`. This boolean defaults to false. A local-only file already present is verified and reused; a missing file reports that a reference backup/content copy is required and never starts a download. Manufacturer references instead retain their public HTTPS source. Normal configuration publication updates this recipe and its mirror transactionally; rollback restores the prior recipe.
