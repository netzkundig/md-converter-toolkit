#!/usr/bin/env python3
"""md2docx — Markdown → DOCX converter with corporate styling.

Liest dieselbe config.yaml wie md2pdf.py, baut daraus dynamisch eine
Pandoc-Referenz-DOCX (Schriften, Farben, Größen, Seitenränder) und ruft
anschließend Pandoc auf, um die Markdown-Datei in ein Word-Dokument zu wandeln.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.shared import Pt, RGBColor, Mm

SCRIPT_DIR     = Path(__file__).parent.resolve()
DEFAULT_CONFIG = SCRIPT_DIR / "config.yaml"

PAGE_SIZES_MM = {
    "A4":     (210.0, 297.0),
    "A3":     (297.0, 420.0),
    "Letter": (215.9, 279.4),
    "Legal":  (215.9, 355.6),
}

MONO_FONT = "Menlo"   # macOS-Systemfont für Code (entspricht SFMono/Menlo im CSS)


# ── Helpers ─────────────────────────────────────────────────────────────────

def _find_pandoc():
    """Locate the pandoc binary (Homebrew or PATH)."""
    for c in ("/usr/local/bin/pandoc", "/opt/homebrew/bin/pandoc"):
        if Path(c).exists():
            return c
    found = shutil.which("pandoc")
    if found:
        return found
    raise RuntimeError("pandoc not found. Install with: brew install pandoc")


def load_config(path=None):
    p = Path(path) if path else DEFAULT_CONFIG
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_pt(value, default):
    """Parse a size like '9.5pt' / '14pt' / '20' into points (float)."""
    if value is None:
        return float(default)
    s = str(value).strip()
    try:
        if s.endswith("pt"): return float(s[:-2])
        if s.endswith("px"): return float(s[:-2]) * 0.75       # 96px = 72pt
        if s.endswith("mm"): return float(s[:-2]) * 2.83465
        if s.endswith("cm"): return float(s[:-2]) * 28.3465
        return float(s)
    except ValueError:
        return float(default)


def parse_mm(value, default):
    s = str(value if value is not None else default).strip()
    try:
        if s.endswith("mm"): return float(s[:-2])
        if s.endswith("cm"): return float(s[:-2]) * 10
        if s.endswith("pt"): return float(s[:-2]) * 0.352778
        if s.endswith("in"): return float(s[:-2]) * 25.4
        return float(s)
    except ValueError:
        return float(str(default).rstrip("m"))


def hex_to_rgb(value, default="000000"):
    s = str(value or default).lstrip("#").strip()
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        s = default
    return RGBColor.from_string(s.upper())


# ── Reference-DOCX-Aufbau aus config.yaml ────────────────────────────────────

def style_font(style, *, name=None, size_pt=None, color=None,
               bold=None, italic=None):
    f = style.font
    if name is not None:
        f.name = name
    if size_pt is not None:
        f.size = Pt(size_pt)
    if color is not None:
        f.color.rgb = color
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic


def build_reference_docx(config: dict, dest: Path):
    """Erzeuge eine Pandoc-Referenz-DOCX, die die config.yaml-Stile abbildet."""
    typo     = config.get("typography", {})
    headings = config.get("headings",   {})
    code     = config.get("code",       {})
    bq       = config.get("blockquote", {})
    page     = config.get("page",       {})
    margin   = page.get("margin",       {}) if isinstance(page, dict) else {}

    body_font  = typo.get("body_font", "Helvetica Neue")
    body_size  = parse_pt(typo.get("body_size"), 9.5)
    body_lh    = float(typo.get("body_line_height", 1.45) or 1.45)
    body_color = hex_to_rgb(typo.get("body_color"), "1E293B")

    head_color = hex_to_rgb(headings.get("color"), "1A3A5C")
    head_bold  = int(headings.get("weight", 700) or 700) >= 600

    doc = Document()

    # ── Seitenformat & Ränder ──
    fmt = (page.get("format", "A4") if isinstance(page, dict) else "A4")
    pw, ph = PAGE_SIZES_MM.get(fmt, PAGE_SIZES_MM["A4"])
    for section in doc.sections:
        section.page_width   = Mm(pw)
        section.page_height  = Mm(ph)
        section.top_margin    = Mm(parse_mm(margin.get("top"),    "25mm"))
        section.bottom_margin = Mm(parse_mm(margin.get("bottom"), "25mm"))
        section.left_margin   = Mm(parse_mm(margin.get("left"),   "22mm"))
        section.right_margin  = Mm(parse_mm(margin.get("right"),  "22mm"))

    # ── Normal / Fließtext ──
    normal = doc.styles["Normal"]
    style_font(normal, name=body_font, size_pt=body_size, color=body_color,
               bold=False, italic=False)
    pf = normal.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = body_lh
    pf.space_after  = Pt(body_size * 0.6)

    # ── Überschriften H1–H6 ──
    head_sizes = {
        1: parse_pt(headings.get("h1_size"), 20),
        2: parse_pt(headings.get("h2_size"), 14),
        3: parse_pt(headings.get("h3_size"), 11),
        4: parse_pt(headings.get("h4_size"), 10),
        5: parse_pt(headings.get("h5_size"), 9.5),
        6: parse_pt(headings.get("h6_size"), 9.5),
    }
    head_colors = {
        1: hex_to_rgb(headings.get("color"),    "1A3A5C"),
        2: hex_to_rgb(headings.get("h2_color"), "1A3A5C"),
        3: hex_to_rgb(headings.get("h3_color"), "2563A8"),
        4: head_color, 5: head_color, 6: head_color,
    }
    for lvl in range(1, 7):
        try:
            hs = doc.styles[f"Heading {lvl}"]
        except KeyError:
            continue
        style_font(hs, name=body_font, size_pt=head_sizes[lvl],
                   color=head_colors[lvl], bold=head_bold, italic=False)
        hpf = hs.paragraph_format
        hpf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        hpf.line_spacing = float(headings.get("line_height", 1.2) or 1.2)
        hpf.space_before = Pt(head_sizes[lvl] * 0.7)
        hpf.space_after  = Pt(head_sizes[lvl] * 0.3)

    # ── Titel (erste H1 wird von Pandoc ggf. als Title gesetzt) ──
    if "Title" in [s.name for s in doc.styles]:
        style_font(doc.styles["Title"], name=body_font,
                   size_pt=head_sizes[1] * 1.2, color=head_colors[1],
                   bold=True)

    # ── Code (Pandoc: Zeichenstil "Verbatim Char", Absatzstil "Source Code") ──
    code_size  = parse_pt(code.get("font_size"), 8.5)
    code_color = hex_to_rgb(code.get("inline_color"), "1A3A5C")
    for sname in ("Source Code", "Verbatim Char", "Macro Text"):
        try:
            cs = doc.styles[sname]
        except KeyError:
            continue
        style_font(cs, name=MONO_FONT, size_pt=code_size, color=code_color)

    # ── Blockquote (Pandoc-Absatzstil "Quote") ──
    try:
        qs = doc.styles["Quote"]
        style_font(qs, name=body_font, size_pt=body_size,
                   color=hex_to_rgb(bq.get("color"), "334155"),
                   italic=str(bq.get("font_style", "italic")) == "italic")
    except KeyError:
        pass

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dest))
    return dest


# ── Hauptkonvertierung ───────────────────────────────────────────────────────

def convert(md_file: Path, output: Path, config_path=None):
    pandoc_bin = _find_pandoc()
    config = load_config(config_path)

    with tempfile.TemporaryDirectory() as tmpdir:
        ref = build_reference_docx(config, Path(tmpdir) / "reference.docx")

        cmd = [
            pandoc_bin,
            str(md_file),
            "-o", str(output),
            "--from", "gfm+footnotes+definition_lists+smart",
            "--to", "docx",
            f"--reference-doc={ref}",
            "--standalone",
        ]
        toc_cfg = config.get("toc", {})
        if toc_cfg.get("enabled"):
            cmd += ["--toc", f"--toc-depth={toc_cfg.get('depth', 3)}"]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout)

    print(f"  ✓  {output}")


def main():
    parser = argparse.ArgumentParser(
        description="Convert Markdown files to DOCX with corporate styling",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  md2docx report.md\n"
            "  md2docx *.md -o ~/Desktop\n"
            "  md2docx doc.md -c ~/custom-config.yaml"
        ),
    )
    parser.add_argument("input",    nargs="+", metavar="FILE",  help="Markdown file(s)")
    parser.add_argument("-o", "--output", metavar="PATH", help="Output directory or DOCX path")
    parser.add_argument("-c", "--config", metavar="FILE", help="Custom config.yaml")
    args = parser.parse_args()

    exit_code = 0
    for raw in args.input:
        md_file = Path(raw)
        if not md_file.exists():
            print(f"Error: file not found: {md_file}", file=sys.stderr)
            exit_code = 1
            continue

        if args.output:
            out = Path(args.output)
            if out.suffix.lower() == ".docx":
                output = out
            else:
                out.mkdir(parents=True, exist_ok=True)
                output = out / md_file.with_suffix(".docx").name
        else:
            output = md_file.with_suffix(".docx")

        try:
            convert(md_file, output, args.config)
        except Exception as exc:
            print(f"Error: {md_file}: {exc}", file=sys.stderr)
            import traceback; traceback.print_exc()
            exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
