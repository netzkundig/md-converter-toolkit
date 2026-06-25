#!/usr/bin/env bash
# ============================================================================
#  md-converter-toolkit — Installer für macOS
#  Installiert die CLI-Werkzeuge md2pdf + md2docx und die beiden
#  Finder-Schnellaktionen «md → PDF» und «md → DOCX».
# ============================================================================
set -e

# Verzeichnis dieses Pakets (egal, wohin es entpackt wurde)
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Stabiler Installationsort (überlebt das Löschen des entpackten Pakets)
INSTALL_DIR="${MD_CONVERTER_HOME:-$HOME/Library/Application Support/md-converter}"
VENV="$INSTALL_DIR/.venv"
SERVICES_DIR="$HOME/Library/Services"
BIN_DIR="/usr/local/bin"

echo ""
echo "╔════════════════════════════════════════════╗"
echo "║   md-converter-toolkit — Installer          ║"
echo "║   md2pdf  +  md2docx  +  Schnellaktionen    ║"
echo "╚════════════════════════════════════════════╝"
echo ""
echo "Installationsort: $INSTALL_DIR"
echo ""

# ── 1. Homebrew ──────────────────────────────────────────────────
if ! command -v brew &>/dev/null; then
    echo "✗ Homebrew nicht gefunden. Bitte zuerst installieren: https://brew.sh"
    exit 1
fi
echo "✓ Homebrew gefunden"

# ── 2. Systemabhängigkeiten (WeasyPrint für PDF, Pandoc für DOCX) ─
echo ""
echo "→ Installiere WeasyPrint (PDF) via Homebrew …"
brew install weasyprint 2>&1 | grep -E "(Installing|Already|Error|Warning)" || true
echo "✓ WeasyPrint bereit"

echo ""
echo "→ Installiere Pandoc (DOCX) via Homebrew …"
brew install pandoc 2>&1 | grep -E "(Installing|Already|Error|Warning)" || true
echo "✓ Pandoc bereit"

# ── 3. Python prüfen ─────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    echo "✗ python3 nicht gefunden. Bitte Python 3.9+ installieren."
    exit 1
fi
echo "✓ Python $(python3 -c 'import sys;print(f"{sys.version_info.major}.{sys.version_info.minor}")')"

# ── 4. Dateien an den Installationsort kopieren ──────────────────
echo ""
echo "→ Kopiere Programmdateien …"
mkdir -p "$INSTALL_DIR"
cp -R "$PKG_DIR/payload/." "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/bin/md2pdf" "$INSTALL_DIR/bin/md2docx"
echo "✓ Dateien installiert"

# ── 5. Virtuelle Python-Umgebung + Pakete ────────────────────────
echo ""
echo "→ Erstelle virtuelle Python-Umgebung …"
python3 -m venv "$VENV"
source "$VENV/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet -r "$INSTALL_DIR/requirements.txt"
echo "✓ Python-Pakete installiert"

# ── 6. Outfit-Font sicherstellen ─────────────────────────────────
FONT_FILE="$INSTALL_DIR/fonts/Outfit-Variable.woff2"
if [ ! -f "$FONT_FILE" ]; then
    echo ""
    echo "→ Lade Outfit Variable Font (Google Fonts CDN) …"
    FONT_URL="https://fonts.gstatic.com/s/outfit/v15/QGYvz_MVcBeNP4NJtEtqUYLknw.woff2"
    curl -fsSA "Mozilla/5.0" "$FONT_URL" -o "$FONT_FILE" \
        && echo "✓ Font geladen" \
        || echo "⚠ Font nicht ladbar — System-Fallback wird verwendet"
fi

# ── 7. Symlinks in /usr/local/bin ────────────────────────────────
echo ""
echo "→ Erstelle Symlinks in $BIN_DIR"
if [ ! -w "$BIN_DIR" ]; then
    sudo mkdir -p "$BIN_DIR"
    LN="sudo ln -sf"; RM="sudo rm -f"
else
    mkdir -p "$BIN_DIR"
    LN="ln -sf"; RM="rm -f"
fi
for tool in md2pdf md2docx; do
    $RM "$BIN_DIR/$tool"
    $LN "$INSTALL_DIR/bin/$tool" "$BIN_DIR/$tool"
    echo "✓ $tool → $BIN_DIR/$tool"
done

# ── 8. Schnellaktionen installieren ──────────────────────────────
echo ""
echo "→ Installiere Finder-Schnellaktionen …"
mkdir -p "$SERVICES_DIR"
for wf in "$PKG_DIR/quick-actions/"*.workflow; do
    name="$(basename "$wf")"
    rm -rf "$SERVICES_DIR/$name"
    cp -R "$wf" "$SERVICES_DIR/$name"
    echo "✓ $name"
done

# Dienste neu registrieren, damit sie sofort im Finder erscheinen
/System/Library/CoreServices/pbs -flush 2>/dev/null || true
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/LaunchServices.framework/Versions/A/Support/lsregister"
[ -x "$LSREGISTER" ] && "$LSREGISTER" -f "$SERVICES_DIR/"*.workflow 2>/dev/null || true

# ── Fertig ───────────────────────────────────────────────────────
echo ""
echo "╔════════════════════════════════════════════════════════════╗"
echo "║  ✓  Installation abgeschlossen!                             ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""
echo "Terminal:"
echo "  md2pdf  dokument.md            # → dokument.pdf"
echo "  md2docx dokument.md            # → dokument.docx"
echo "  md2docx *.md -o ~/Desktop"
echo ""
echo "Finder: Rechtsklick auf eine .md-Datei →"
echo "  Schnellaktionen → «md → PDF»  bzw.  «md → DOCX»"
echo ""
echo "Falls die Schnellaktionen nicht erscheinen: einmal ab- und wieder"
echo "anmelden, oder Systemeinstellungen → Tastatur → Kurzbefehle →"
echo "Dienste → Häkchen bei «md → PDF» / «md → DOCX» setzen."
echo ""
