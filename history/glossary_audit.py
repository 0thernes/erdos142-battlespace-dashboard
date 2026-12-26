"""Recount the public glossary entries while retaining the original editions."""
import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMERIC = ("files", "lines", "theorems", "lemmas", "total")
OLD_KEYS = ("total_lean_files", "total_lean_lines", "total_theorems",
            "total_lemmas", "total_declarations")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def index(value, values, label):
    check(type(value) is int and 0 <= value < len(values), label)
    return values[value]


def decode(document):
    """Return the same repository and declaration shapes for both encodings."""
    if "entries" in document:
        rows = [[r["repo"], r["gh"], r["tier"], *(r[k] for k in NUMERIC)]
                for r in document["repos"]]
        by_name = {r[0]: i for i, r in enumerate(rows)}
        check(len(by_name) == len(rows), "ambiguous repository key")
        entries = ((by_name[e["r"]], e["f"], e["l"], e["n"],
                    {"t": 0, "l": 1}[e["k"]]) for e in document["entries"])
        meta = {k: document[old] for k, old in zip(NUMERIC, OLD_KEYS)}
        meta["repos"] = document["total_repos_with_lean"]
        return rows, entries, meta

    def entries():
        for ri, fi, line, name, kind, gi in document["E"]:
            index(gi, document["G"], "group index")
            yield ri, index(fi, document["F"], "file index"), line, name, kind

    return document["R"], entries(), document["meta"]


def recount(document):
    rows, entries, meta = decode(document)
    check(len({r[1] for r in rows}) == len(rows), "duplicate repository")
    counts, positions = Counter(), set()
    for ri, path, line, name, kind in entries:
        row = index(ri, rows, "repository index")
        check(type(kind) is int and kind in (0, 1), "declaration kind")
        check(isinstance(path, str) and path and isinstance(name, str) and name, "empty entry")
        check(type(line) is int and 0 < line <= row[4], "line outside repository")
        key = (ri, path, line, name, kind)
        check(key not in positions, "duplicate source entry")
        positions.add(key)
        counts[ri, kind] += 1
    for i, row in enumerate(rows):
        check(len(row) == 8 and all(type(x) is int and x >= 0 for x in row[3:]),
              "repository row")
        check([counts[i, 0], counts[i, 1], counts[i, 0] + counts[i, 1]] == list(row[5:]),
              f"entry counts for {row[1]}")
    totals = {k: sum(r[i] for r in rows) for i, k in enumerate(NUMERIC, start=3)}
    totals["repos"] = len(rows)
    for name, group in (
        ("zero_ml", [r for r in rows if "Zero-Mathlib" in r[2]]),
        ("campaign", [r for r in rows if r[2].startswith("Campaign Zero-Mathlib")]),
        ("mathlib", [r for r in rows if "Zero-Mathlib" not in r[2]]),
    ):
        totals[name + "_repos"] = len(group)
        totals[name + "_decls"] = sum(r[7] for r in group)
    for key, value in totals.items():
        if key in (*NUMERIC, "repos") or key in meta:
            check(type(meta[key]) is int and meta[key] == value, f"metadata {key}")
    return totals


def audit(files):
    bound = {row["file"]: row["sha256"] for row in files}
    results = []

    def load(name):
        raw = (ROOT / name).read_bytes()
        check(hashlib.sha256(raw).hexdigest() == bound[name], "unbound glossary " + name)
        return raw

    for name in sorted(bound):
        match = re.fullmatch(r"LEAN_THEOREM_GLOSSARY_v([0-9]+)\.json", name)
        if not match:
            continue
        version = int(match[1])
        doc = json.loads(load(name))
        counts = recount(doc)
        markdown = name[:-4] + "md"
        report = dict(edition=version, source=name, sha256=bound[name], **counts)
        if markdown in bound:
            raw = load(markdown).decode("utf-8")
            report["markdown"] = markdown
            report["markdown_sha256"] = bound[markdown]
            header = raw.split("\n|", 1)[0]
            # Report only explicit theorem + lemma pairs. Do not infer the
            # denominator of a prose claim about a subset of repositories.
            pair = re.search(r"([\d,]+)\s+theorems\s*\+\s*([\d,]+)\s+lemmas\b",
                             header.replace("*", "").replace("\x60", ""), flags=re.I)
            if pair:
                t, l = (int(n.replace(",", "")) for n in pair.groups())
                report["markdown_pair"] = [t, l]
                report["entry_minus_pair"] = counts["total"] - t - l
            report["numbered_table_rows"] = len(re.findall(r"(?m)^\|\s*\d+\s*\|", raw))
        results.append(report)
    return sorted(results, key=lambda r: -r["edition"])


def render(results):
    lines = []
    for row in results:
        version = row["edition"]
        cells = [f'<a href="../{html.escape(row["source"])}">v{version} JSON</a>']
        if "markdown" in row:
            cells.append(f'<a href="../{html.escape(row["markdown"])}">Text</a>')
        else:
            cells.append("—")
        cells.extend(format(row[k], ",") for k in ("repos", "theorems", "lemmas", "total"))
        pair = row.get("markdown_pair")
        if pair is None:
            cells.append("No pair parsed")
        elif pair == [row["theorems"], row["lemmas"]]:
            cells.append("Matches")
        else:
            cells.append(f'{pair[0]:,} + {pair[1]:,} (gap {row["entry_minus_pair"]:+,})')
        lines.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    return (
        '<section id="glossaries"><h2>Glossary corrections</h2>'
        '<p>The v116 Markdown header carried forward the v115 breakdown. '
        'The JSON lists 122 repositories, 61,459 theorems and 993 lemmas. '
        'The last repository contributes 166 theorems, giving 62,452 entries. '
        'The earlier v83 summary also omits 274 theorems from its breakdown. '
        'Its JSON lists 92 repositories and 50,230 entries.</p>'
        '<p>The table counts glossary records. A declaration may occur across multiple projects '
        'or editions. The counts include each edition’s own scope, including local staging in v66. '
        'The gap subtracts the two printed header counts from the JSON total. '
        'Files and lines in the <a href="glossary-counts.json">audit data</a> come from '
        'repository rows. No Lean compilation or claim of originality is implied.</p>'
        '<details><summary>Compare ' + str(len(lines)) + ' archived glossaries</summary>'
        '<div class="scroll" tabindex="0" aria-label="Glossary counts"><table><thead>'
        '<tr><th>Source</th><th>Summary</th><th>Repositories</th><th>Theorems</th>'
        '<th>Lemmas</th><th>Entries</th><th>Printed breakdown</th></tr></thead>'
        '<tbody>' + "".join(lines) + '</tbody></table></div></details></section>'
    )


def outputs(files):
    results = audit(files)
    rows = {r["edition"]: r for r in results}
    for version, expected in [(83, (92, 49238, 992, 50230, 274)),
                              (116, (122, 61459, 993, 62452, 166))]:
        row = rows[version]
        check(tuple(row[k] for k in ("repos", "theorems", "lemmas", "total",
                                     "entry_minus_pair")) == expected, f"v{version} correction")
    return render(results), (json.dumps(results, ensure_ascii=False, indent=2) + "\n").encode()
