"""Render a Markdown report to PDF with the system Chrome (no network, no external tools)."""
import sys
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

CSS = """body{font:10.5pt/1.45 Georgia,'DejaVu Serif',serif;max-width:none;margin:0;color:#111}
h1{font:700 20pt 'DejaVu Sans',sans-serif;margin:0 0 4pt}h2{font:700 13pt 'DejaVu Sans',sans-serif;border-bottom:1px solid #999;margin:16pt 0 6pt;break-after:avoid}
table{border-collapse:collapse;font:8.5pt 'DejaVu Sans',sans-serif;margin:6pt 0;width:100%}td,th{border:1px solid #bbb;padding:2pt 4pt}th{background:#eee}
img{max-width:100%;display:block;margin:6pt auto;break-inside:avoid}code{font:9pt 'DejaVu Sans Mono',monospace;background:#f3f3f3;padding:0 2pt}
p{margin:4pt 0;text-align:justify}"""


def main(src, dst):
    src, dst = Path(src).resolve(), Path(dst).resolve()
    body = markdown.markdown(src.read_text(), extensions=["tables", "fenced_code"])
    html = dst.with_suffix(".html")
    html.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}")
    # images are relative to the markdown file
    html.write_text(html.read_text().replace('src="', f'src="file://{src.parent}/'))
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        page = b.new_page()
        page.goto(f"file://{html}")
        page.pdf(path=str(dst), format="A4", margin={"top": "18mm", "bottom": "18mm", "left": "17mm", "right": "17mm"}, print_background=True)
        b.close()
    html.unlink()
    print(dst)


if __name__ == "__main__":
    main(*sys.argv[1:3])
