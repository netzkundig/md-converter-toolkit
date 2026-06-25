#!/usr/bin/env bash
# Entfernt md-converter-toolkit (CLIs, Programmdateien, Schnellaktionen)
set -e

INSTALL_DIR="${MD_CONVERTER_HOME:-$HOME/Library/Application Support/md-converter}"
SERVICES_DIR="$HOME/Library/Services"
BIN_DIR="/usr/local/bin"

echo "→ Entferne Schnellaktionen …"
rm -rf "$SERVICES_DIR/md → PDF.workflow" "$SERVICES_DIR/md → DOCX.workflow" "$SERVICES_DIR/md → DOCX .workflow"

echo "→ Entferne Symlinks …"
for tool in md2pdf md2docx; do
    if [ -w "$BIN_DIR" ]; then rm -f "$BIN_DIR/$tool"; else sudo rm -f "$BIN_DIR/$tool"; fi
done

echo "→ Entferne Programmdateien …"
rm -rf "$INSTALL_DIR"

/System/Library/CoreServices/pbs -flush 2>/dev/null || true
echo "✓ Deinstallation abgeschlossen. (Homebrew-Pakete weasyprint/pandoc bleiben erhalten.)"
