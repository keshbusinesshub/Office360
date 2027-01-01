# OFFICE 360

Free office programs for Windows that work without internet: documents, sheets, slides and PDF.
Download: https://office.keshbusinesshub.com

OFFICE 360 is a modified version of ONLYOFFICE Desktop Editors 10.0.0 by Ascensio System SIA,
licensed under the GNU AGPL v3 (`LICENSE.txt`), without warranty. Original source code:
https://github.com/ONLYOFFICE/DesktopEditors/tree/v10.0.0. OFFICE 360 is not affiliated with or
endorsed by Ascensio System SIA or Microsoft. Word, Excel and PowerPoint are trademarks of Microsoft.

## What is here

- `brand/` - our changes to the program. `brand/build.py` builds the program from the original
  ONLYOFFICE package: name, logo, icons, notices, offline settings, the ribbon and right-click menu
  laid out like Microsoft Office, Sinhala and Tamil fixes, extra Excel functions (`formulas.js`),
  PDF text editing, offline English synonyms (`synonyms/`, WordNet 2.1), the Update button,
  `=kesh()` (`kesh.js`) and a fix for files that stayed on the loading screen (`fix_start_order`).
- `installer/` - the setup program (`setup.c`, `setup.ps1`) and `make_setup.py`, which makes
  `OFFICE-360-Setup.exe`. `installer/msi/` makes .msi files for companies: they install
  silently for every user of a PC, in Program Files, with Group Policy or msiexec
  (see `How to install with a domain controller.txt`).
- `typing/` - OFFICE 360 Typing: type Sinhala, Tamil, Hindi, Urdu, Arabic, Korean, Russian and
  Japanese with English letters, offline, in any Windows program.
- `updater/` - OFFICE 360 Update, the small program that looks for new versions. It installs only
  files signed with our key (`public.pem`).

## Building

1. Put the unpacked ONLYOFFICE Desktop Editors 10.0.0 for Windows (64-bit) in `engine/`.
2. Install Python with Pillow and PyMuPDF, then run `python brand/build.py`.
3. The typing tool, the setup and the update program need w64devkit in `downloads/`:
   `python typing/build.py`, `python installer/make_setup.py`, `python updater/build.py`.
4. For the .msi files, after step 2: `python installer/msi/build.py` (puts them in `dist/msi/`).

The update program checks our own address; put your own key and address in `updater/` for your build.
