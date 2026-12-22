"""Load the city guides in backend/knowledge/guides into searchable sections.

Each guide is Markdown with a small front matter block (city, country, checked) and one
`##` section per place or topic. Every section becomes one GuideSection: the unit that
will be embedded and searched in the RAG step.
"""

import re
from dataclasses import dataclass
from pathlib import Path

GUIDES_DIR = Path(__file__).resolve().parents[2] / "knowledge" / "guides"
SOURCE_LINK = re.compile(r"\[[^\]]+\]\(https?://[^)]+\)")


@dataclass(frozen=True)
class GuideSection:
    city: str
    title: str
    text: str  # the section's text, without its heading
    checked: str  # when the guide was last checked (YYYY-MM-DD)
    sources: list[str]  # the source links in the section


def parse_front_matter(content: str) -> tuple[dict[str, str], str]:
    """Split '---\\nkey: value\\n---\\nbody' into ({key: value}, body)."""
    match = re.match(r"---\n(.*?)\n---\n(.*)", content, re.DOTALL)
    if not match:
        raise ValueError("guide must start with a --- front matter block ---")
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, match.group(2)


def parse_guide(content: str) -> list[GuideSection]:
    fields, body = parse_front_matter(content)
    sections = []
    # Split on lines starting with "## "; the first part is the "# City" title, skip it
    for part in re.split(r"^## ", body, flags=re.MULTILINE)[1:]:
        title, _, text = part.partition("\n")
        text = text.strip()
        sections.append(GuideSection(
            city=fields["city"],
            title=title.strip(),
            text=text,
            checked=fields["checked"],
            sources=SOURCE_LINK.findall(text),
        ))
    return sections


def load_guides(directory: Path = GUIDES_DIR) -> list[GuideSection]:
    """Every section of every guide, in file-name order."""
    sections = []
    for path in sorted(directory.glob("*.md")):
        sections.extend(parse_guide(path.read_text(encoding="utf-8")))
    return sections