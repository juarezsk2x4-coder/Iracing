"""Render the dashboard as a self-contained static HTML file for GitHub Pages.

Usage:
    python build_static.py                      # reads report.json (else sample data), writes docs/index.html
    python build_static.py --data my.json       # custom data file
    python build_static.py --out public/index.html
"""
import argparse
import pathlib

from jinja2 import Environment, FileSystemLoader, select_autoescape

from iracing_analyzer.report_source import load_report, resolve_report


def build(data_path: pathlib.Path, output: pathlib.Path) -> None:
    data = load_report(data_path)

    env = Environment(
        loader=FileSystemLoader(str(pathlib.Path(__file__).parent / "webapp" / "templates")),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("index.html")
    html = template.render(data=data)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    print(f"✓ Built {output}  ({output.stat().st_size // 1024} KB)")
    print(f"  Laps: {len(data['laps'])}  |  Weaknesses: {len(data['weaknesses'])}")
    print("  Contains your session data; GitHub Pages would make it public")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build static dashboard for GitHub Pages")
    parser.add_argument("--data", help="Path to report.json (default: report.json, else sample data)")
    parser.add_argument("--out", default="docs/index.html", help="Output HTML path")
    args = parser.parse_args()
    build(resolve_report(args.data), pathlib.Path(args.out))


if __name__ == "__main__":
    main()
