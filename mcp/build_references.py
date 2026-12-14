#!/usr/bin/env python3
"""Split essay.md into per-section reference files for the `foundations` skill.

Sections are copied verbatim (the essay is CC BY-NC-ND: no modifications),
each with an attribution header. Run after editing essay.md:

    python3 mcp/build_references.py          # write files
    python3 mcp/build_references.py --check  # exit 1 if files are stale
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ESSAY = REPO / "essay.md"
OUT = Path(__file__).resolve().parent / "skills/quantum-fatalism/foundations/references"

HEADER = (
    "<!-- Verbatim excerpt of \"The Universe at Minimum Energy\" (essay.md). "
    "(c) Simone Razzano, CC BY-NC-ND 4.0. "
    "https://github.com/simonediroma/quantum_fatalism -->\n\n"
)


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def sections(text):
    """Yield (filename, body) for each '## ' section after the title block."""
    parts = re.split(r"(?m)^(?=## (?:Introduction|Chapter|Conclusion|Appendix))", text)
    footer = re.compile(r"\n---\n\n\*The Universe at Minimum Energy.*\Z", re.S)
    for i, part in enumerate(parts[1:], start=1):
        lines = part.splitlines()
        title = lines[0][3:].strip()
        subtitle = lines[1][4:] if lines[1].startswith("### ") else ""
        words = "-".join(slug(subtitle).split("-")[:4])
        body = footer.sub("\n", part).rstrip().removesuffix("---").rstrip() + "\n"
        yield f"{i:02d}-{slug(title)}-{words}.md", HEADER + body


def main():
    expected = dict(sections(ESSAY.read_text(encoding="utf-8")))
    if "--check" in sys.argv:
        actual = {p.name: p.read_text(encoding="utf-8") for p in OUT.glob("*.md")}
        if actual != expected:
            sys.exit("references are stale: run python3 mcp/build_references.py")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.md"):
        old.unlink()
    for name, body in expected.items():
        (OUT / name).write_text(body, encoding="utf-8")
        print(OUT.relative_to(REPO) / name)


if __name__ == "__main__":
    main()
