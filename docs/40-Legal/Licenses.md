# Credits and licenses

Third-party software and reference materials retain their own licenses, attribution and publisher notices. The Ark’s collection and source records identify those materials; DEJ Software does not claim ownership of them.


## iFixit repair guides

The English iFixit archive is provided unchanged through Kiwix. Guide content belongs to iFixit and its contributing authors, under [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). Preserve attribution, observe the noncommercial restriction, and use the same license for adaptations. Source: [iFixit](https://www.ifixit.com) and its [licensing page](https://www.ifixit.com/Info/Licensing). A local attribution page is published at `/legal/ifixit.html`. The archive is reading/reference content, not an AI-training dataset.


## Interactive API documentation

Swagger UI distribution 5.34.0 is bundled under Apache License 2.0. Its original
LICENSE and NOTICE are retained in `app/static/assets/vendor/swagger-ui/`, along
with `source.json` containing the pinned official npm URL, package integrity and
individual file hashes. The Ark documentation theme is maintained separately;
the upstream Swagger files are not modified.


## Vehicle document notices

Vehicle-specific publisher, document type, scope, applicability and rights statements are authored in the [vehicle source catalogue](../20-Administration/VehicleManuals.md). The [local source-notice index](/library-files/vehicles/index.html) renders those fields alongside each document’s source URL, retrieval time and verified file checksum. Personalization selects records; it does not infer legal terms or document coverage from a make, model or year.


## Software and platform acknowledgments

Data Ark builds on the work of these projects and their contributors. Optional components vary by installation. Original licenses and notices remain with their packages; this acknowledgment does not imply sponsorship or endorsement.

| Component | Used for | Original notices |
| --- | --- | --- |
| Tailscale | Optional owner-controlled private remote access | [BSD 3-Clause license](/assets/vendor/tailscale/LICENSE) · [official icon provenance](/assets/vendor/tailscale/source.json) · [Tailscale](https://tailscale.com/) |
| Debian / Raspberry Pi OS, Linux, systemd and NetworkManager | Host operating system, services and network management | Installed host package notices under `/usr/share/doc/<package>/copyright` |
| Apache HTTP Server, Samba and Docker/Moby | Local web serving, file sharing and container hosting | Original notices retained with installed host packages |
| Python, FastAPI, Starlette, Uvicorn, Pydantic and supporting packages | Application and administration services | [Installed application dependencies and retained notices](/assets/vendor/python/index.html) |
| GnuPG, Gpg4win / Kleopatra and OpenKeychain / F-Droid | Optional offline cryptographic software and documentation | Matching sources, publisher keys/signatures and original licenses accompany [locally installed software](/library-files/software/index.html); host package notices remain under `/usr/share/doc/` |
| Kiwix, libzim and the OpenZIM project | Offline archive reader and ZIM content format | Original licenses retained in the Kiwix distribution and reader container |
| MapLibre GL JS | Offline map display | [Retained license](/assets/vendor/maps/maplibre-gl/LICENSE.txt) |
| Protomaps and PMTiles | Map data packaging, regional extraction and map styles | [PMTiles license](/assets/vendor/maps/pmtiles/LICENSE) · [map style notices](/assets/vendor/maps/basemaps/LICENSE-NOTICE.txt) · [data license](/assets/vendor/maps/basemaps/LICENSE_DATA.md) |
| OpenStreetMap contributors | Geographic source data | [OpenStreetMap copyright and attribution](https://www.openstreetmap.org/copyright) |
| Marked | Local Markdown rendering | [Retained license](/assets/vendor/marked/LICENSE.md) |
| PDF.js and its font/codec contributors | Local PDF viewing | [PDF.js license](/assets/vendor/pdfjs/LICENSE); additional original notices remain in its `standard_fonts`, `cmaps` and `wasm` directories |
| pdf-lib and DejaVu fonts | PDF form tools | [pdf-lib license](/assets/vendor/pdf-lib/LICENSE-pdf-lib.md) · [DejaVu notices](/assets/vendor/pdf-lib/LICENSE-DejaVu.txt) |
| Swagger UI | Interactive API reference | [License](/assets/vendor/swagger-ui/LICENSE) · [NOTICE](/assets/vendor/swagger-ui/NOTICE) |
| Home Assistant | Optional home-automation integration | [Home Assistant project](https://www.home-assistant.io/) |

Tailscale is a registered trademark of Tailscale Inc. The nine-dot mark is an unchanged asset from [Tailscale’s official media kit](https://tailscale.com/press), used to identify the optional integration. WireGuard is a registered trademark of Jason A. Donenfeld. Software licenses and brand/trademark ownership are distinct.

Collection publishers and contributors—including Wikimedia/Wikipedia, Stack Exchange, Project Gutenberg, iFixit, Core Knowledge, OpenStax and government data publishers—retain their own rights and notices. The installed collection source records and embedded publication notices identify the material actually present; this list does not claim that every collection is bundled with every Ark.

## Local label recognition

Tesseract OCR and its English trained data provide optional on-device equipment-label reading. See the [Tesseract project](https://github.com/tesseract-ocr/tesseract), [Apache 2.0 license](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE) and installed Debian notices under `/usr/share/doc/tesseract-ocr/` and `/usr/share/doc/tesseract-ocr-eng/`. Tesseract uses Leptonica for image processing; original notices accompany `/usr/share/doc/libleptonica6/`. Recognition is local and does not use an external service.
