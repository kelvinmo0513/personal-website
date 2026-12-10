#!/usr/bin/env python3
"""
Build script for Kelvin Mo's personal website.

Usage:
    python3 build_publications.py

Reads publications.bib and regenerates the publications sections in both
index.html and publications.html (between the <!-- pubs:start/end --> markers). To add a new publication, add a BibTeX
entry to publications.bib and re-run this script.

To also fetch any new papers from Google Scholar (requires scholarly):
    pip install scholarly
    python3 build_publications.py --fetch
"""

import re
import html
import argparse
from itertools import groupby
from pathlib import Path

# BibTeX "Last, First M" form of the site owner
ME_BIBTEX = "Mo, Kelvin C"
# BibTeX keys of the papers to feature in the index.html Selected Publications section
INDEX_PUB_KEYS = ["mo2024ccl8"]
# Display name (how it appears in HTML)
ME_DISPLAY = "Kelvin C. Mo"
# Author lists longer than this collapse (keeping the first AUTHOR_HEAD, me, and the last)
AUTHOR_COLLAPSE_AT = 8
AUTHOR_HEAD = 3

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
    """Convert a BibTeX author string to a list of display HTML names, highlighting ME."""
    # Normalise multi-line whitespace first
    author_str = re.sub(r'\s+', ' ', author_str).strip()
    parts = [a.strip() for a in author_str.split(" and ")]

    display = []
    for part in parts:
        # Check if this is the site owner
        if part == ME_BIBTEX:
            display.append(f'<span class="me">{ME_DISPLAY}</span>')
        else:
            display.append(_bibtex_name_to_display(part))
    return display


def render_authors(names):
    """
    Render the author line. Long lists collapse to the first few authors,
    the site owner (with neighbours elided), and the last author; a button
    expands the full list.
    """
    if len(names) <= AUTHOR_COLLAPSE_AT:
        return ", ".join(names)

    me = next((i for i, n in enumerate(names) if 'class="me"' in n), None)
    keep = set(range(AUTHOR_HEAD)) | {len(names) - 1}
    if me is not None:
        keep.add(me)

    short, prev = [], -1
    for i in sorted(keep):
        if i > prev + 1:
            short.append("&hellip;")
        short.append(names[i])
        prev = i
    hidden = len(names) - len(keep)
    label = f"+{hidden} authors"
    return (
        f'<span class="short">{", ".join(short)}</span>'
        f'<span class="full">{", ".join(names)}</span> '
        f'<button class="chip" data-toggle="authors" data-label="{label}" '
        f'aria-expanded="false">{label}</button>'
    )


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


def render_pub_html(entry):
    """Render a single <li> publication entry."""
    title = _clean_title(entry.get("title", ""))
    names = format_authors(entry.get("author", ""))
    authors_html = render_authors(names)
    first = 'class="me"' in names[0] if names else False

    journal = entry.get("journal") or entry.get("booktitle", "")
    year = entry.get("year", "")
    month = MONTHS.get(entry.get("month", ""), "")
    date = f"{month} {year}".strip() if month else year

    url = entry.get("url", "")
    title_html = (
        f'<a href="{url}" target="_blank" rel="noopener">{title}</a>' if url else title
    )
    link_btn = (
        f'\n            <a class="chip" href="{url}" target="_blank" rel="noopener">Paper &nearr;</a>'
        if url else ""
    )

    bib_raw = html.escape(_render_bibtex(entry), quote=False)
    classes = "pub first" if first else "pub"

    return f"""\
        <li class="{classes}">
          <div class="pub-meta">
            <span class="venue">{journal}</span>
            <span class="pub-date">{date}</span>
          </div>
          <div class="pub-body">
            <h3 class="pub-title">{title_html}</h3>
            <p class="pub-authors">{authors_html}</p>
            <div class="pub-actions">{link_btn}
              <button class="chip" data-toggle="bib" aria-expanded="false">BibTeX</button>
            </div>
            <div class="pub-bib"><div><pre>{bib_raw}</pre></div></div>
          </div>
        </li>"""


def render_list(entries):
    items = "\n\n".join(render_pub_html(e) for e in entries)
    return f'<ol class="bibliography">\n\n{items}\n\n      </ol>'


def render_by_year(entries):
    """Group entries into year sections (entries are already newest-first)."""
    groups = []
    for year, group in groupby(entries, key=lambda e: e.get("year", "")):
        groups.append(
            f'    <section class="year-group">\n'
            f'      <h2>{year}</h2>\n'
            f'      {render_list(list(group))}\n'
            f'    </section>'
        )
    return "\n\n".join(groups)


def render_summary(entries):
    years = [int(e["year"]) for e in entries if e.get("year", "").isdigit()]
    n_first = sum(
        1 for e in entries
        if re.sub(r'\s+', ' ', e.get("author", "")).strip().startswith(ME_BIBTEX)
    )
    span = f"{min(years)}&ndash;{max(years)}" if years else ""
    return (
        f'<p>{len(entries)} papers and abstracts, {span}. '
        f'{n_first} as first author.</p>'
    )


def inject_html(html_path, marker, new_html):
    """Replace the content between <!-- marker:start --> and <!-- marker:end -->."""
    text = Path(html_path).read_text()
    pattern = re.compile(
        rf'(<!-- {marker}:start -->).*?(\s*<!-- {marker}:end -->)', re.DOTALL
    )
    if not pattern.search(text):
        raise SystemExit(f"Marker '{marker}' not found in {html_path}")
    text = pattern.sub(lambda m: m.group(1) + "\n" + new_html + m.group(2), text)
    Path(html_path).write_text(text)
    print(f"  Updated {html_path} [{marker}]")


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

    # publications.html — all entries, grouped by year
    pubs_page = base / "publications.html"
    inject_html(pubs_page, "pubsummary", "      " + render_summary(entries))
    inject_html(pubs_page, "pubs", render_by_year(entries))

    # index.html — featured papers specified by INDEX_PUB_KEYS
    featured = [e for k in INDEX_PUB_KEYS for e in entries if e.get("_key") == k]
    inject_html(base / "index.html", "pubs", "    " + render_list(featured))

    print("Done.")


if __name__ == "__main__":
    main()
