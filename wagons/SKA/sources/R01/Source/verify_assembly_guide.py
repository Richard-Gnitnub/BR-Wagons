"""Check the generated SKA assembly guide's text, links and CAD figures."""

import argparse
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader


PAGE_TEXT = (
    ("SKA 460659", "Coil O", "BRIERLEY HILL", "29 MARCH 1989", "SK003A"),
    ("Print and assemble", "Bambu X1C", "Assembly sequence", "Figure 2."),
    ("Check the fit and edit the model", "Load locators", "FreeCAD edits", "82.940 mm", "Figure 3."),
    ("Running limits and trial order", "SKA–SKA", "SKA–SPA", "SKA–SDA", "1,200", "NOT RUN"),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root, visual_review):
    guide = root / "docs/BR_SKA_R01_Assembly_Guide.pdf"
    content = root / "source/assembly_guide_content.json"
    source = root / "source/make_assembly_guide.py"
    running = root / "verification/running_verification.json"
    render_manifest = root / "renders/render_manifest.json"
    spec = json.loads(content.read_text(encoding="utf-8"))
    renders = json.loads(render_manifest.read_text(encoding="utf-8"))["files"]
    image_paths = [root / spec[key]["file"] for key in ("cover_figure", "assembly_figure", "interface_figure")]
    if any(renders.get(path.name) != digest(path) for path in image_paths):
        raise ValueError("Guide figures must match the CAD render manifest")
    reader = PdfReader(guide)
    if len(reader.pages) != 4 or len(reader.outline) != 4:
        raise ValueError("Expected four pages and four bookmarks")

    figures = 0
    internal_links = 0
    source_links = []
    visible_fonts = set()

    def collect_font(fragment, _user_matrix, _text_matrix, font, _size):
        if fragment.strip() and font:
            visible_fonts.add(str(font["/BaseFont"]).lstrip("/"))

    for index, (page, phrases) in enumerate(zip(reader.pages, PAGE_TEXT, strict=True), 1):
        if abs(float(page.mediabox.width) - 595.28) > 0.05 or abs(float(page.mediabox.height) - 841.89) > 0.05:
            raise ValueError(f"Page {index} must use A4 portrait")
        page_text = " ".join(page.extract_text(visitor_text=collect_font).split())
        if missing := [phrase for phrase in phrases if phrase not in page_text]:
            raise ValueError(f"Page {index} missing {missing}")
        figures += len(page.images)
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            if annotation.get("/Subtype") != "/Link":
                continue
            if uri := annotation.get("/A", {}).get("/URI"):
                source_links.append(str(uri))
            elif annotation.get("/Dest"):
                internal_links += 1
    if figures != 3 or internal_links != 3 or source_links != [url for _, url in spec["sources"]]:
        raise ValueError(f"Unexpected figure or link inventory: {figures}, {internal_links}, {source_links}")

    inputs = [guide, content, source, running, render_manifest, *image_paths]
    return {
        "status": "PASS" if visual_review else "PENDING_VISUAL_REVIEW",
        "pages": len(reader.pages),
        "bookmarks": len(reader.outline),
        "internal_links": internal_links,
        "source_links": len(source_links),
        "cad_figures": figures,
        "visible_fonts": sorted(visible_fonts),
        "visual_review": "PASS" if visual_review else "NOT RUN",
        "sha256": {path.relative_to(root).as_posix(): digest(path) for path in inputs},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--visual-reviewed", action="store_true", help="Record completed Poppler page inspection")
    args = parser.parse_args()
    report = verify(args.root, args.visual_reviewed)
    output = args.root / "verification/assembly_guide_verification.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['status']} {output}")


if __name__ == "__main__":
    main()
