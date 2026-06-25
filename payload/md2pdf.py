#!/usr/bin/env python3
"""md2pdf — Markdown → PDF converter with corporate styling."""

import argparse
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader

SCRIPT_DIR    = Path(__file__).parent.resolve()
TEMPLATES_DIR = SCRIPT_DIR / "templates"
STYLES_DIR    = SCRIPT_DIR / "styles"
FONTS_DIR     = SCRIPT_DIR / "fonts"
DEFAULT_CONFIG = SCRIPT_DIR / "config.yaml"

PAGE_WIDTHS_MM = {"A4": 210.0, "A3": 297.0, "Letter": 215.9, "Legal": 215.9}


def _find_weasyprint():
    """Locate the weasyprint binary (Homebrew or PATH)."""
    candidates = [
        "/usr/local/bin/weasyprint",
        "/opt/homebrew/bin/weasyprint",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    found = shutil.which("weasyprint")
    if found:
        return found
    raise RuntimeError(
        "weasyprint not found. Install with: brew install weasyprint"
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_config(path=None):
    p = Path(path) if path else DEFAULT_CONFIG
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def parse_mm(value):
    s = str(value).strip()
    if s.endswith("mm"): return float(s[:-2])
    if s.endswith("cm"): return float(s[:-2]) * 10
    if s.endswith("pt"): return float(s[:-2]) * 0.352778
    if s.endswith("in"): return float(s[:-2]) * 25.4
    return float(s)


def content_width_mm(config):
    page   = config.get("page", {})
    width  = PAGE_WIDTHS_MM.get(page.get("format", "A4"), 210.0)
    margin = page.get("margin", {})
    return width - parse_mm(margin.get("left", "22mm")) - parse_mm(margin.get("right", "22mm"))


def process_tokens(text, title, date):
    """Replace {title}/{date} and mark {page}/{pages} as CSS-counter spans."""
    text = str(text or "")
    text = text.replace("{title}", title)
    text = text.replace("{date}",  date)
    text = text.replace("{page}",  '<span class="pn-current"></span>')
    text = text.replace("{pages}", '<span class="pn-total"></span>')
    return text


# ── Markdown → HTML ───────────────────────────────────────────────────────────

def convert_markdown(md_file: Path, config: dict):
    text = md_file.read_text(encoding="utf-8")

    title = md_file.stem.replace("-", " ").replace("_", " ").title()
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("# "):
            title = s[2:].strip()
            break

    toc_cfg  = config.get("toc",  {})
    code_cfg = config.get("code", {})

    ext_configs = {
        "markdown.extensions.toc": {
            "title":     "",
            "toc_depth": f"1-{toc_cfg.get('depth', 3)}",
            "permalink": False,
        },
        "markdown.extensions.codehilite": {
            "guess_lang":    True,
            "pygments_style": code_cfg.get("theme", "monokai"),
            "noclasses":     False,
            "css_class":     "codehilite",
        },
        "markdown.extensions.smarty": {
            "smart_quotes":   True,
            "smart_dashes":   True,
            "smart_ellipses": True,
        },
    }

    md = markdown.Markdown(
        extensions=[
            "markdown.extensions.tables",
            "markdown.extensions.fenced_code",
            "markdown.extensions.footnotes",
            "markdown.extensions.attr_list",
            "markdown.extensions.def_list",
            "markdown.extensions.abbr",
            "markdown.extensions.sane_lists",
            "markdown.extensions.smarty",
            "markdown.extensions.toc",
            "markdown.extensions.codehilite",
        ],
        extension_configs=ext_configs,
        output_format="html",
        tab_length=2,
    )

    body = md.convert(text)
    toc  = getattr(md, "toc", "")
    return title, body, toc


# ── Rendering ─────────────────────────────────────────────────────────────────

def render_html(title, body, toc, config, md_file, date, css):
    """Return a self-contained HTML string (CSS embedded in <style>)."""
    header_cfg = config.get("header", {})
    footer_cfg = config.get("footer", {})

    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)
    env.filters["process"] = lambda t: process_tokens(t, title, date)

    return env.get_template("document.html").render(
        title=title, body=body, toc=toc,
        config=config,
        header_cfg=header_cfg, footer_cfg=footer_cfg,
        date=date, filename=md_file.name,
        inline_css=css,
    )


def render_css(config):
    from pygments.formatters import HtmlFormatter

    theme        = config.get("code", {}).get("theme", "monokai")
    pygments_css = HtmlFormatter(style=theme, cssclass="codehilite").get_style_defs()
    cw           = content_width_mm(config)

    env = Environment(
        loader=FileSystemLoader(str(STYLES_DIR)),
        variable_start_string="[[",  variable_end_string="]]",
        block_start_string="[%",     block_end_string="%]",
        comment_start_string="[#",   comment_end_string="#]",
        autoescape=False,
    )

    return env.get_template("default.css").render(
        colors       = config.get("colors",     {}),
        typography   = config.get("typography", {}),
        headings     = config.get("headings",   {}),
        header_cfg   = config.get("header",     {}),
        footer_cfg   = config.get("footer",     {}),
        code_cfg     = config.get("code",       {}),
        blockquote   = config.get("blockquote", {}),
        table        = config.get("table",      {}),
        links_cfg    = config.get("links",      {}),
        images_cfg   = config.get("images",     {}),
        hr_cfg       = config.get("hr",         {}),
        breaks       = config.get("breaks",     {}),
        page         = config.get("page",       {}),
        toc_cfg      = config.get("toc",        {}),
        fonts_dir    = str(FONTS_DIR),
        pygments_css = pygments_css,
        cw_mm        = cw,
    )


# ── Main conversion ───────────────────────────────────────────────────────────

def convert(md_file: Path, output: Path, config_path=None):
    weasyprint_bin = _find_weasyprint()
    config = load_config(config_path)
    date   = datetime.now().strftime("%d.%m.%Y")

    title, body, toc = convert_markdown(md_file, config)
    css_str  = render_css(config)
    html_str = render_html(title, body, toc, config, md_file, date, css_str)

    with tempfile.NamedTemporaryFile(suffix=".html", mode="w",
                                     encoding="utf-8", delete=False) as tmp:
        tmp.write(html_str)
        tmp_path = tmp.name

    try:
        result = subprocess.run(
            [weasyprint_bin, tmp_path, str(output)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr or result.stdout)
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    print(f"  ✓  {output}")


def main():
    parser = argparse.ArgumentParser(
        description="Convert Markdown files to PDF with corporate styling",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  md2pdf report.md\n"
            "  md2pdf *.md -o ~/Desktop\n"
            "  md2pdf doc.md -c ~/custom-config.yaml"
        ),
    )
    parser.add_argument("input",    nargs="+", metavar="FILE",  help="Markdown file(s)")
    parser.add_argument("-o", "--output", metavar="PATH", help="Output directory or PDF path")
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
            if out.suffix.lower() == ".pdf":
                output = out
            else:
                out.mkdir(parents=True, exist_ok=True)
                output = out / md_file.with_suffix(".pdf").name
        else:
            output = md_file.with_suffix(".pdf")

        try:
            convert(md_file, output, args.config)
        except Exception as exc:
            print(f"Error: {md_file}: {exc}", file=sys.stderr)
            import traceback; traceback.print_exc()
            exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
