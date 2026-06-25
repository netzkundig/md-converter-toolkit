# md-converter-toolkit

Convert Markdown → **PDF** and Markdown → **DOCX** on macOS — both as a
terminal command and as a Finder Quick Action (right-click). Consistent
corporate styling (fonts, colors, page margins) from a single shared
`config.yaml`.

---

## Requirements

- **macOS**
- **Homebrew** — if missing: <https://brew.sh>
- **Python 3.9+** (usually preinstalled on macOS; otherwise `brew install python`)

Everything else (WeasyPrint for PDF, Pandoc for DOCX, the Python packages) is
installed automatically by the setup script.

---

## Installation

1. Put the unpacked package anywhere (e.g. your Downloads folder).
2. Open Terminal and run, from inside the package folder:

   ```bash
   cd /path/to/md-converter-toolkit
   ./install.sh
   ```

   macOS may ask for your administrator password (`sudo`) when creating the
   symlinks in `/usr/local/bin`.

The installer copies the program files to a **fixed location**
(`~/Library/Application Support/md-converter`), sets up a dedicated Python
environment, and installs both Quick Actions. You can delete the unpacked
package folder afterwards.

---

## Usage

### In Finder (Quick Action)

Right-click one or more `.md` file(s) →
**Quick Actions → "md → PDF"** or **"md → DOCX"**.
The result is written right next to the original file.

> If the action doesn't show up immediately: log out and back in, or open
> **System Settings → Keyboard → Keyboard Shortcuts → Services** and tick
> "md → PDF" / "md → DOCX".

### In the terminal

```bash
md2pdf  document.md                 # → document.pdf  (next to the original)
md2docx document.md                 # → document.docx
md2pdf  document.md -o ~/Desktop    # target folder
md2docx *.md -o ~/Desktop/docx      # multiple files
md2docx doc.md -c ~/my-config.yaml  # custom configuration
```

---

## Customizing the look

Fonts, colors, heading sizes, page margins, etc. live centrally in:

```
~/Library/Application Support/md-converter/config.yaml
```

Both converters (PDF **and** DOCX) read the same file, so changes apply to
both formats. Key settings:

- `typography.body_font` — body font (default: *Helvetica Neue*)
- `headings.*` — sizes and colors of headings H1–H6
- `page.margin` — page margins
- `colors.*` — color palette

> Fonts are referenced by **name** and must be installed on the Mac
> (Helvetica Neue ships with macOS by default).

---

## Uninstall

```bash
cd /path/to/md-converter-toolkit
./uninstall.sh
```

Removes the commands, program files, and Quick Actions. The Homebrew packages
`weasyprint` and `pandoc` are left in place (remove manually if desired:
`brew uninstall weasyprint pandoc`).

---

## Package contents

```
md-converter-toolkit/
├── install.sh            installer
├── uninstall.sh          uninstaller
├── README.md             this file
├── LICENSE               MIT license
├── payload/              program files (md2pdf, md2docx, config, styles, fonts …)
└── quick-actions/        Finder Quick Actions "md → PDF" / "md → DOCX"
```

---

## License

MIT — see [LICENSE](LICENSE).
