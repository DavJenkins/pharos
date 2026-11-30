# Personal Reference Library

Open **Manage Library → Personal References**. Unlock with the caretaker password to view equipment, download saved manuals, supply PDFs or change sources. All reference metadata and PDFs are private; they are not added to public file shares, public configuration mirrors or factory Ark defaults.

## Approved public-reference separation

Published appliance manuals should be ordinary Ark reference documents; owning an appliance does not make its manual private. Equipment ownership, label photos and family documents remain private. The current interface keeps all added records private. A separate public-reference workflow and migration are pending; existing private material is not automatically published. See the [approved family/privacy design](../30-Developer/FamilyBackupEncryption.md).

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

Choose **Label photo** on an equipment card to upload a JPEG or PNG (up to 12 MiB and 20 megapixels). The Ark strips image metadata, saves a normalized PDF in the same private, versioned document store and includes it in existing backups. Local Tesseract OCR reads the label where installed; it sends nothing to an external recognition service. **Review equipment details** copies the proposed model into the edit form; check it against the photo and save explicitly. A failed reading retains the photo and does not change the model. New Debian/Pi and container builds include Tesseract and its English recognition data; additional scripts/languages need their own language data. Existing hosts without it retain photo upload and manual entry; administrators can add `tesseract-ocr tesseract-ocr-eng` through the OS package manager.

For a publisher source, **Check PDF for this model** explicitly downloads and reads the first 20 pages. It reports whether the entered model/publication text appears and shows an excerpt. It neither registers nor installs the candidate. Confirm manufacturer and model coverage before saving; matching text alone is not proof. A manual which lists a family rather than the full equipment model needs that family identifier and an explicit applicability explanation. **Find PDFs on this page** reads a manufacturer manuals page you choose and lists its direct PDF links. It does not crawl other pages or treat a discovered link as a verified model match. Choose a candidate, check its model text and confirm coverage. Publisher sites that require JavaScript, block downloads or provide no direct PDF links still need an explicit search/manual upload. Manufacturer-page and search links are explicit Internet resources.

## Supply your own PDF

For `mode: "manual"`, choose the PDF next to the configured document and select **Save manual PDF**. PDFs are limited to 64 MiB each. Configured text checks also apply to manual files when supplied. A manual file is never an automatic replacement target. A later manual upload retains its previous version, and its record cannot silently be converted into a managed download.

Downloaded documents retain publisher notices. The Ark does not establish redistribution permission for household documents. Private keys, passwords and router/VPN backups are not equipment manuals and should not be imported here.

## Progress and problems

**Check documents** starts one bounded job. Its progress displays the number checked and the current reference. Another check is disabled while that job runs. Unrelated configuration can be reviewed and changed; if a document's settings change during acquisition, the stale candidate cannot replace its copy. Large configurations resume remaining due work on subsequent maintenance runs. A failed document reports its problem while its last successful PDF stays downloadable.

## Backup and recovery

**Download private backup** saves configuration, all saved PDF versions and their hashes in one ZIP. Keep it on private storage. Select that ZIP under **Restore private references**, explicitly confirm and restore. Files and hashes are validated first. Restoration adds missing records and preserves documents already present; it never fetches files from the Internet. The web backup limit is 1 GiB.

Native installations include these references in the existing daily private board-backup schedule and in the private appliance configuration capture. Private backups are kept outside public shares. They are separate from a public content-drive clone or `DATA-ARK-CONFIG` mirror: those deliberately exclude household state.

Administrators can use `tools/personal_reference.py backup PRIVATE.zip` and `tools/personal_reference.py restore PRIVATE.zip` under the account owning private reference storage. A private appliance capture contains `private/personal-references.zip`; restore that file through the same validated tool after recovering the host. Do not copy a live SQLite database by itself: the corresponding immutable PDF files are required too.

Container storage is retained in the existing private state volume, independently of read-only external content media. Save the downloadable private backup outside that volume for disaster recovery.

## Self-documenting configuration

The [bundled JSON Schema](/assets/schemas/personal-reference.schema.json) describes every import field, allowed values, limits and acquisition policy. Downloaded configurations include its `$schema` reference and a human-readable handling description. Runtime validation remains authoritative, including model-text checks, stable-ID conflicts, safe publisher addresses and manual-file protection. Unknown fields are rejected; they cannot become commands or implicit behavior.
