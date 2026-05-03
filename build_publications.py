#!/usr/bin/env python3
"""
Build script for Kelvin Mo's personal website.

Usage:
    python3 build_publications.py

Reads publications.bib and regenerates the publications sections in both
index.html and publications.html. To add a new publication, add a BibTeX
entry to publications.bib and re-run this script.

To also fetch any new papers from Google Scholar (requires scholarly):
    pip install scholarly
    python3 build_publications.py --fetch
"""

import re
import argparse
from pathlib import Path

# BibTeX "Last, First M" form of the site owner
ME_BIBTEX = "Mo, Kelvin C"
# BibTeX key of the paper to feature in the index.html Selected Publications section
INDEX_PUB_KEY = "mo2024ccl8"
# Display name (how it appears in HTML)
ME_DISPLAY = "Kelvin C. Mo"

MONTHS = {
    "1": "Jan", "2": "Feb", "3": "Mar", "4": "Apr",
    "5": "May", "6": "Jun", "7": "Jul", "8": "Aug",
    "9": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
}


# ---------------------------------------------------------------------------
# BibTeX parsing
# ---------------------------------------------------------------------------

def _strip_braces(s):
    """Remove outer {...} braces from a field value, keep inner content."""
    s = s.strip()
    if s.startswith("{") and s.endswith("}"):
        # Verify it's truly one outer pair by tracking depth
        depth = 0
        for i, c in enumerate(s):
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            if depth == 0 and i < len(s) - 1:
                # Closes before the end — not a single outer pair
                return s
        return s[1:-1]
    return s


def _clean_value(s):
    """Normalise whitespace and remove outer braces from a BibTeX value."""
    s = re.sub(r'\s+', ' ', s).strip()
    return _strip_braces(s)


def parse_bib(bib_path):
    """Parse a .bib file; return list of field-dicts sorted newest-first."""
    text = Path(bib_path).read_text()

    entries = []
    # Match top-level @type{key, ...body...} blocks
    for block in re.finditer(
        r'@(\w+)\s*\{\s*([^,\s]+)\s*,(.+?)\n\}',
        text, re.DOTALL
    ):
        entry_type = block.group(1).lower()
        key = block.group(2).strip()
        body = block.group(3)

        fields = {"_type": entry_type, "_key": key}

        # Parse   fieldname = { possibly {nested} value }
        # We do this by iterating through the body to find brace-balanced values.
        pos = 0
        while pos < len(body):
            m = re.search(r'(\w+)\s*=\s*', body[pos:])
            if not m:
                break
            fname = m.group(1).lower()
            start = pos + m.end()  # position right after '='

            # Skip whitespace then find the opening brace
            j = start
            while j < len(body) and body[j] in ' \t\n\r':
                j += 1
            if j >= len(body) or body[j] != '{':
                pos = start
                continue

            # Walk forward tracking brace depth
            depth = 0
            k = j
            while k < len(body):
                if body[k] == '{':
                    depth += 1
                elif body[k] == '}':
                    depth -= 1
                    if depth == 0:
                        break
                k += 1

            raw_value = body[j:k + 1]  # includes outer { }
            fields[fname] = _clean_value(raw_value)
            pos = k + 1

        entries.append(fields)

    # Sort newest-first
    entries.sort(
        key=lambda e: (int(e.get("year", 0)), int(e.get("month", 0))),
        reverse=True,
    )
    return entries


# ---------------------------------------------------------------------------
# Author formatting
# ---------------------------------------------------------------------------

def _bibtex_name_to_display(part):
    """
    Convert a single BibTeX author name to display form.
    'Last, First Middle' → 'First Middle. Last'  (adds period to bare initials)
    'First Last'         → 'First Last'
    """
    part = re.sub(r'\s+', ' ', part).strip()
    # Remove any stray BibTeX braces
    part = re.sub(r'\{([^}]*)\}', r'\1', part)

    if "," in part:
        last, rest = part.split(",", 1)
        last = last.strip()
        first_parts = rest.strip().split()
        # Add a period after bare single-letter initials
        formatted = []
        for token in first_parts:
            if re.fullmatch(r'[A-Z]', token):
                formatted.append(token + ".")
            else:
                formatted.append(token)
        return " ".join(formatted) + " " + last
    else:
        return part


def format_authors(author_str):
    """Convert a BibTeX author string to display HTML, highlighting ME."""
    # Normalise multi-line whitespace first
    author_str = re.sub(r'\s+', ' ', author_str).strip()
    parts = [a.strip() for a in author_str.split(" and ")]

    display = []
    for part in parts:
        name = _bibtex_name_to_display(part)
        # Check if this is the site owner
        normed = re.sub(r'\s+', ' ', part.strip())
        if normed == ME_BIBTEX:
            display.append(f'<span class="me">{ME_DISPLAY}</span>')
        else:
            display.append(name)
    return ", ".join(display)


# ---------------------------------------------------------------------------
# HTML rendering
# ---------------------------------------------------------------------------

def _clean_title(title):
    """Strip BibTeX braces from a title for display."""
    return re.sub(r'\{([^}]*)\}', r'\1', title)


def _render_bibtex(entry):
    """Render a clean BibTeX block (with commas) for the Bib toggle."""
    etype = entry['_type']
    key = entry['_key']
    skip = {'_type', '_key', 'url'}

    # Reconstruct field values with proper BibTeX escaping
    lines = [f"@{etype}{{{key},"]
    items = [
        (k, v) for k, v in entry.items()
        if k not in skip and not k.startswith('_')
    ]
    for i, (k, v) in enumerate(items):
        comma = "," if i < len(items) - 1 else ""
        lines.append(f"  {k:<8}= {{{v}}}{comma}")
    lines.append("}")
    return "\n".join(lines)


def render_pub_html(entry, id_suffix=""):
    """Render a single <li> publication entry."""
    key = entry['_key']
    lid = key + id_suffix

    title = _clean_title(entry.get("title", ""))
    authors_html = format_authors(entry.get("author", ""))

    journal = entry.get("journal") or entry.get("booktitle", "")
    year = entry.get("year", "")
    month = MONTHS.get(entry.get("month", ""), "")
    date = f"{month} {year}".strip() if month else year
    venue_html = f"<em>{journal}</em>, {date}" if date else f"<em>{journal}</em>"

    url = entry.get("url", "")
    html_btn = (
        f'\n                <a class="btn" href="{url}" target="_blank">HTML</a>'
        if url else ""
    )

    bib_raw = _render_bibtex(entry)

    return f"""\
        <li>
          <div class="pub-entry">
            <div class="pub-body">
              <div class="pub-abbr">{journal}</div>
              <div class="pub-title">{title}</div>
              <div class="pub-authors">{authors_html}</div>
              <div class="pub-venue">{venue_html}</div>
              <div class="pub-links">{html_btn}
                <a class="btn" onclick="toggle('bib-{lid}')">Bib</a>
              </div>
              <div class="pub-bib" id="bib-{lid}">
                <pre>{bib_raw}</pre>
              </div>
            </div>
          </div>
        </li>"""


def inject_html(html_path, new_list_html):
    """Replace the <ol class="bibliography">...</ol> block in an HTML file."""
    text = Path(html_path).read_text()
    new_block = (
        '<ol class="bibliography">\n\n'
        + new_list_html
        + '\n\n      </ol>'
    )
    updated = re.sub(
        r'<ol class="bibliography">.*?</ol>',
        new_block,
        text,
        flags=re.DOTALL,
    )
    Path(html_path).write_text(updated)
    print(f"  Updated {html_path}")


# ---------------------------------------------------------------------------
# Optional: fetch from Google Scholar
# ---------------------------------------------------------------------------

def fetch_from_scholar(scholar_id, existing_titles):
    """Fetch papers not already in the .bib via the scholarly library."""
    try:
        from scholarly import scholarly as sch
    except ImportError:
        print("ERROR: scholarly not installed. Run:  pip install scholarly")
        return []

    print(f"Fetching from Google Scholar ({scholar_id}) …")
    author = sch.search_author_id(scholar_id)
    sch.fill(author, sections=["publications"])

    new_entries = []
    for pub in author.get("publications", []):
        sch.fill(pub)
        bib = pub.get("bib", {})
        title = bib.get("title", "")
        if title.lower() in existing_titles:
            continue
        entry = {
            "_type": "article",
            "_key": f"scholar_{bib.get('pub_year', 'xx')}_{len(new_entries)}",
            "title": title,
            "author": bib.get("author", ""),
            "journal": bib.get("journal", bib.get("booktitle", "")),
            "year": str(bib.get("pub_year", "")),
            "url": pub.get("pub_url", ""),
        }
        new_entries.append(entry)
        print(f"    + {title[:70]}")
    return new_entries


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true",
        help="Also pull new papers from Google Scholar (requires: pip install scholarly)",
    )
    args = parser.parse_args()

    base = Path(__file__).parent
    bib_path = base / "publications.bib"

    entries = parse_bib(bib_path)

    if args.fetch:
        SCHOLAR_ID = "zlZ0Kp0AAAAJ"
        existing = {e.get("title", "").lower() for e in entries}
        new = fetch_from_scholar(SCHOLAR_ID, existing)
        entries.extend(new)
        # Re-sort after adding new entries
        entries.sort(
            key=lambda e: (int(e.get("year", 0)), int(e.get("month", 0))),
            reverse=True,
        )
        if new:
            print(f"  {len(new)} new paper(s) added — review publications.bib and re-run to finalise.")

    # publications.html — all entries
    pub_items = "\n\n".join(render_pub_html(e, "-pub") for e in entries)
    inject_html(base / "publications.html", pub_items)

    # index.html — featured paper specified by INDEX_PUB_KEY
    featured = [e for e in entries if e.get("_key") == INDEX_PUB_KEY]
    sel_items = "\n\n".join(render_pub_html(e) for e in featured[:1])
    inject_html(base / "index.html", sel_items)

    print("Done.")


if __name__ == "__main__":
    main()
