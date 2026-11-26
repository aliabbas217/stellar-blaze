# Pre-existing IP and third-party materials

Draft v1, 2026-11-16. Master text for slide 13 of the organisers' template. Scans were run on 2026-11-16 on the integration build; the frontend and image scans are repeated after the Wednesday freeze (section 6).

## 1. Ownership
All Stellar Blaze code, models, evaluation, documents, designs, copy and translations drafts were written for this challenge by the entrant (solo). No pre-existing product or prior-employer IP is included. **Decisions, 2026-11-20 (owner):** (a) the repository is private, all rights reserved by the entrant, subject to the organisers' terms; access for the organisers on request; (b) the entry states that no employer or institution is a party to it.

## 2. Development tools disclosure (decided: disclosed)
The system was built with AI coding assistants (Claude Code) working under the entrant's direction, including the research, the code, the tests and the drafting of documents. Every design decision is recorded in a numbered decision record, every evaluation number is regenerated from committed files, and the entrant reviewed and accepted each result. **Recommendation:** disclose it in one plain sentence on this slide and on the capability slide. The T&C ask the entrant to warrant that the submission is original and that the entrant is its author; stating how it was made is the safer and more credible course. Ali decides the wording.

## 3. Open-source components (production dependencies)
- **Backend (Python 3.13):** 26 direct and 89 transitive production packages, scanned from the environment. Licences: MIT, Apache-2.0, BSD-2 and BSD-3, ISC, PSF-2.0, MPL-2.0 (three packages, unmodified, including `pywebpush`), MIT-0. No GPL, AGPL, SSPL or non-commercial licence, and no package with an unknown licence. Direct dependencies include FastAPI (MIT), Pydantic (MIT), SQLAlchemy (MIT), Alembic (MIT), asyncpg (Apache-2.0), LightGBM (MIT), NumPy (BSD-3 with bundled MIT, Zlib, 0BSD, CC0 components), Polars (MIT), DuckDB (MIT), PyArrow (Apache-2.0), OR-Tools (Apache-2.0), thermofeel (Apache-2.0), pythermalcomfort (MIT), structlog (MIT or Apache-2.0) and the OpenTelemetry packages (Apache-2.0).
- **Frontend (Next.js 16, React 19):** 15 direct production dependencies, all MIT, ISC or Apache-2.0: Next.js, React, next-intl, TanStack Query, Zustand, Zod, openapi-fetch, Base UI, Serwist, class-variance-authority, lucide-react (ISC) and small utilities. The transitive closure is **not yet scanned**. One flag found on the Windows build: the image-optimisation package `sharp` ships libvips under LGPL-3.0-or-later (dynamically linked, unmodified). Whether the Linux production image includes it is checked in section 6.
- **Ported third-party code (declared in `backend/THIRD_PARTY_NOTICES.md`, which keeps the licence text):** the Thermal Work Limit solver `domain/physics/twl.py` is a Python port of parts of the R package **meteoHazard** 0.4.0 (repository `vorpalvorpal/meteoHazard`, commit `5633d5719225d15d84f2608189e2b3d654dba73d`), declared `License: MIT + file LICENSE`, copyright 2026 "TWL authors". We translated it from R, added input validation and a NaN policy, and kept its equation citations. The underlying method is Brake and Bates (2002), *Applied Occupational and Environmental Hygiene* 17(3):176-186; the port is checked against Miller and Bates (2007) Table 2. Stated limits: the equations were not checked against the primary paper, and the TWL result is "aligned with ADOSH zones", never "ADOSH-compliant". The reference package's DESCRIPTION cites a wrong DOI; we cite the right one.
- **No copyleft code is modified or statically linked by us.**

## 4. Fonts, icons and map data
- **Fonts (self-hosted at build time by Next.js; nothing is fetched from Google at run time):** Archivo, IBM Plex Mono, Noto Sans Arabic, Noto Naskh Arabic, Noto Nastaliq Urdu, Noto Sans Bengali, Noto Sans Devanagari. These are distributed through Google Fonts under the SIL Open Font License 1.1. Checked 2026-11-20 on the font files of the frontend build (`.next/static/media`, 28 woff2 files, 7 families): every family's licence-URL field names the SIL OFL (scripts.sil.org/OFL or openfontlicense.org) and the copyright fields name the Archivo Project Authors, the Noto Project Authors and IBM Corp. The files carry no licence-description text and the repository ships no separate OFL text file (next/font downloads the fonts at build time); the version 1.1 is the version SIL publishes, not a string in the files.
- **Icons:** lucide-react (ISC). The installable-app icons are our own.
- **Map data:** Natural Earth coastline, public domain (data-sources.md, row 5). The landing-page relief map uses NASA GIBS imagery (VIIRS NOAA-21; NASA data CC0 under the Earthdata Data Use Policy) and AWS Terrain Tiles (SRTM and GMTED2010 courtesy of USGS, ETOPO1 from NOAA); the licence pages read on 2026-11-18 are recorded in `frontend/public/data/LICENCES.md` of the build, with the modifications made.
- **3D view:** our own WebGL code, no third-party 3D engine or model.

## 5. Models, data and services
- **Model:** a LightGBM quantile corrector with conformal intervals trained by us on the data in data-sources.md; released as `corrector-20261114-d327987-6edafa` and hash-locked before 2026 was scored. No pretrained or third-party model weights.
- **Run-time services:** none that see user data. No hosted language or speech model; voice is deferred.
- **Hosting:** Microsoft Azure. The design targets UAE North; the public demo runs in Azure France Central on made-up data. Infrastructure as code in the repository.

## 6. Checks still to run (after the Wednesday freeze, on the final images)
1. `trivy image --scanners license` on the web and api images, so the table above is a scan of what ships, not of what is on this laptop.
2. A transitive scan of the frontend runtime closure, and the libvips question.
3. Done 2026-11-20: the OFL statements from the font files (section 4).
4. Re-run `pip` licence scan after any late dependency bump.

## 7. The organisers' terms, noted
The T&C grant the Organiser a perpetual licence to publish and market the submission and a six-month right of first refusal on exclusive licences. IP otherwise stays with the entrant (FAQ).
