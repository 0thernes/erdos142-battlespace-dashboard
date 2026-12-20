"""Check a local atlas catalogue as data. Never run HTML or Lean from the input."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

SUITE = re.compile(r"^const LEAN_SUITE_(\d+) = \[\n(.*?)^\];", re.M | re.S)
ROW = re.compile(r"\s*\[(\d+),'([A-Za-z0-9_]+\.lean)','([a-z0-9]+)',(\d+),'.*'\],?\s*")
HEADER = re.compile(r"<title>[^<]*?([0-9,]+) LEAN 4 CORE KERNELS · ([0-9,]+) L\b")


def catalogue(data):
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    suites = SUITE.findall(text)
    headers = HEADER.findall(text)
    if len(suites) != 1 or len(headers) != 1:
        raise ValueError("Expected one atlas title and one Lean catalogue")
    count, body = suites[0]
    claimed, total = (int(n.replace(",", "")) for n in headers[0])
    rows = {}
    groups = Counter()
    for index, line in enumerate(body.splitlines(), 1):
        match = ROW.fullmatch(line)
        if not match or int(match[1]) != index or int(match[4]) < 1:
            raise ValueError(f"Unexpected catalogue entry {index}")
        name = match[2]
        if name in rows:
            raise ValueError(f"Repeated filename at entry {index}")
        rows[name] = int(match[4])
        groups[match[3]] += 1
    if not rows or len(rows) != int(count) or len(rows) != claimed:
        raise ValueError("Catalogue size disagrees with declaration or title")
    listed = sum(rows.values())
    return rows, dict(sha256=sha256(data).hexdigest(), distinct_names=len(rows),
                      categories=dict(groups), headline_lines=total, row_lines=listed,
                      headline_minus_rows=total-listed)


def ordinary(path):
    info = path.lstat()
    return not (path.is_symlink() or getattr(info, "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def compare(rows, root):
    if not root.is_dir() or not ordinary(root):
        raise ValueError("Expected a regular directory")
    matches = Counter()
    sizes = {}

    def failed(error):
        raise error

    for directory, dirs, files in os.walk(root, onerror=failed):
        folder = Path(directory)
        dirs[:] = [d for d in dirs if d not in (".git", ".lake") and ordinary(folder/d)]
        for name in rows.keys() & set(files):
            path = folder/name
            if ordinary(path) and path.is_file():
                matches[name] += 1
                sizes[name] = len(path.read_bytes().splitlines())
    singles = [n for n in matches if matches[n] == 1]
    return dict(missing=len(rows)-len(matches), unique=len(singles),
                ambiguous=len(matches)-len(singles),
                equal_line_count=sum(sizes[n] == rows[n] for n in singles))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("atlas", type=Path)
    parser.add_argument("--sources", type=Path, help="Optional directory containing Lean sources")
    args = parser.parse_args()
    names, result = catalogue(args.atlas.read_bytes())
    if args.sources:
        result["local_name_matches"] = compare(names, args.sources)
    print(json.dumps(result, indent=2, sort_keys=True))
