"""Build the self-contained observatory. The snapshot is historical, never live."""
import argparse
import hashlib
import json
import re
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import urlparse, quote

from catalogue import COMPANIONS, in_scope

ROOT = Path(__file__).resolve().parent
HISTORY = "79d31c73134c53274d277fd1e3affb82ce23d9c4"
GROUPS = ("Lean", "TeX", "PDF", "Workflows", "Citation", "Checksums")
FRONTS = (
    ("Adjacent ratios and rainbow progressions", [7,29]),
    ("Ternary cap sets", [15]),
    ("Finite affine spaces", [16,17]),
    ("Torus reducibility", [28]),
    ("Convex relaxations", [27]),
    ("Noncommutative groups and modular progressions", [18]),
    ("Bounded steps", [21,38]),
    ("Interval doubling and prefixes", [22,23]),
    ("Saturation", [24]),
    ("Positional games", [25]),
    ("Counting and zeros", [26]),
    ("Mixed van der Waerden thresholds", [20]),
    ("Shannon capacity of odd cycles", [31]),
    ("Pentagon equations and coding", [32]),
)
CHECKS = {"SUCCESS":"Success", "FAILURE":"Failed", "PENDING":"Pending",
          "ERROR":"Error", "EXPECTED":"Expected", None:"No rollup"}


def check(flag, message):
    if not flag:
        raise ValueError(message)


def sha(s, n=40):
    check(isinstance(s,str) and re.fullmatch("[0-9a-f]{%d}" % n, s), "Invalid Git or inventory digest")


def link(url, label):
    check(urlparse(url).scheme == "https" and urlparse(url).netloc, "Invalid link")
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def timestamp(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    check(t.utcoffset() is not None and not t.utcoffset().total_seconds(), "Expected UTC")
    return t


def repo_row(repo, tree):
    name = repo["name"]
    check(in_scope(name), "Unexpected repository name")
    commit = repo["commit"]
    sha(commit)
    sha(tree["inventory"], 64)
    check(commit == tree["commit"], f"Inventory belongs to a different revision of {name}")
    check(type(repo["archived"]) is bool, "Invalid archival status")
    check(repo["checks"] in CHECKS, "Unrecognized check state")
    date = timestamp(repo["date"]).date()
    base = "https://github.com/0thernes/" + name
    pinned = base + "/tree/" + commit
    sig = repo["signature"]
    if sig is not None:
        check(type(sig["isValid"]) is bool, "Invalid signature state")
    signed = "Valid signature" if sig and sig["isValid"] else ("Signature unverified" if sig else "No signature reported")
    status = CHECKS[repo["checks"]]
    release = repo["release"]
    release_cell = "None listed"
    if release:
        tag = release["tagName"]
        target = release["tagCommit"]
        if target:
            sha(target["oid"])
        state = ("Same commit" if target["oid"] == commit else "Different commit") if target else "Unresolved tag"
        release_cell = link(base + "/releases/tag/" + quote(tag, safe=""), tag) + "<small>" + state + "</small>"
    counts = tree["groups"]
    total = tree["files"]
    check(type(total) is int and total > 0 and set(counts) == set(GROUPS), "Incomplete inventory")
    check(all(type(n) is int and 0 <= n <= total for n in counts.values()), "Invalid count")
    labels = " ".join(k for k in GROUPS if counts[k])
    cells = "".join(f'<td class="num">{counts[g]:,}</td>' for g in GROUPS[:4])
    extra = " · Companion" if name in COMPANIONS else ""
    if repo["archived"]:
        extra += " · Archived"
    note = f'{total:,} files · {counts["Citation"]} CFF · {counts["Checksums"]} checksum lists'
    return (
        f'<tr data-row data-kind="{labels}" data-state="{status}">'
        f'<th scope="row">{link(pinned,name)}<small>{note}{extra}</small></th>'
        f'<td>{link(base+"/commit/"+commit,commit[:10])}<small>{date} · {signed}</small></td>'
        f'{cells}<td>{link(base+"/commit/"+commit+"/checks",status)}</td>'
        f'<td>{release_cell}</td></tr>'
    )


def pr_rows(requests):
    expected = {946,1130,1139,1134,1149,1150,1151,10614}
    check(len(requests) == len(expected) and {p["number"] for p in requests} == expected, "Incomplete PR set")
    refs = {}
    for p in requests:
        n = p["number"]
        slug = "google-deepmind/formal-conjectures" if n == 10614 else "teorth/optimizationproblems"
        check(p["url"] == f"https://github.com/{slug}/pull/{n}", "Unexpected PR URL")
        check(p["state"] in ("OPEN","CLOSED","MERGED"), "Unknown PR state")
        check(bool(p["mergedAt"]) == (p["state"] == "MERGED"), "PR merge conflict")
        check(bool(p["closedAt"]) == (p["state"] != "OPEN"), "PR closure conflict")
        label = {"MERGED":"merged","CLOSED":"closed without merge","OPEN":"open"}[p["state"]]
        refs[n] = link(p["url"], "#"+str(n)) + " " + label
    return refs


def render(snapshot, inventory, topics, template):
    start, end = (timestamp(snapshot[k]) for k in ("started","captured"))
    check(start <= end, "Reversed capture interval")
    repos = snapshot["repositories"]
    names = [r["name"] for r in repos]
    check(names == sorted(set(names)) and set(names) == set(inventory), "Repository coverage mismatch")
    check({"erdos-142-atlas","erdos-142-frontier-dossier","erdos142-battlespace-dashboard"} <= set(names),
          "Missing core project")
    check(COMPANIONS <= set(names), "Missing companion project")
    rows = "".join(repo_row(r, inventory[r["name"]]) for r in repos)
    ids = [f"M{i:02}" for i in range(1,42)]
    check([r["id"] for r in topics] == ids, "Missing, duplicated or unordered metric")
    articles = []
    for item in topics:
        name, scope, url = (item[k] for k in ("name","scope","url"))
        check(name.strip() and scope.strip(), "Empty topic")
        if urlparse(url).hostname == "github.com":
            check(re.search(r"/(?:blob|tree)/[0-9a-f]{40}(?:/|#|$)",url), "Unpinned topic source "+url)
        mid=item["id"]
        archival = HISTORY in url
        articles.append(f'<article id="{mid}" data-row data-kind="{"Archive" if archival else "Study"}">'
                        f'<span class="code">{mid}</span><div><h3>{escape(name)}</h3><p>{escape(scope)}</p></div>'
                        f'{link(url, "Archive ↗" if archival else "Source ↗")}</article>')
    fronts = "".join(f'<li>{escape(title)} ' +
                     " ".join(f'<a href="#M{n:02}">M{n:02}</a>' for n in numbers) +
                     "</li>" for title,numbers in FRONTS)
    refs=pr_rows(snapshot["pull_requests"])
    counts=[sum(1 for row in inventory.values() if row["groups"][g]) for g in GROUPS]
    chips="".join(f'<option value="{g}">{g} ({n})</option>' for g,n in zip(GROUPS, counts))
    states = "".join(f'<option>{s}</option>' for s in sorted({CHECKS[r["checks"]] for r in repos}))
    values = dict(date=end.strftime("%d %b %Y at %H:%M UTC"), iso=snapshot["captured"],
                  rows=rows, repo_count=len(repos), topics="".join(articles), fronts=fronts,
                  filters=chips, states=states, lean=counts[0], tex=counts[1], pdf=counts[2],
                  history=HISTORY, **{"pr"+str(n):r for n,r in refs.items()})
    check(set(re.findall(r"@@(\w+)@@",template)) == set(values), "Template key mismatch")
    return re.sub(r"@@(\w+)@@",lambda m:str(values[m.group(1)]),template)


def read(name):
    return (ROOT/name).read_text("utf-8")


def page():
    return render(*(json.loads(read(name+".json")) for name in ("observations","inventory","topics")),
                  read("page.html.in"))


def payload_bytes(name):
    data = (ROOT / name).read_bytes()
    check(b"\r" not in data,
          f"{name} must use LF line endings. Restore the file from a clean Git checkout.")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs={"index.html":page().encode("utf-8")}
    files = ["observations.json","inventory.json","topics.json","page.html.in","build.py",
             "capture.py","catalogue.py","README.md","test_build.py","test_calc.cjs","CITATION.cff","LICENSE",
             "audit_suite.py","check_sources.py","test_sources.py",".github/workflows/verify.yml",".nojekyll",
             ".gitattributes",".gitignore","atlas-v56.html","atlas-v57.html","atlas-v58.html","atlas-v59.html","atlas-v60.html","atlas-v61.html","atlas-v62.html","atlas-v63.html","atlas-v64.html","atlas-v65.html","atlas-v66.html","atlas-v67.html","atlas-v68.html","atlas-v70.html","atlas-v71.html","atlas-v72.html","atlas-v74.html","atlas-v75.html","atlas-v76.html","atlas-v77.html","atlas-v78.html","atlas-v79.html","atlas-v80.html","atlas-v81.html","atlas-v82.html","atlas-v83.html","atlas-v84.html","atlas-v85.html","atlas-v86.html","atlas-v87.html","atlas-v88.html","atlas-v89.html","atlas-v90.html","atlas-v91.html","atlas-v92.html","atlas-v93.html","atlas-v94.html","atlas-v95.html","atlas-v96.html","atlas-v97.html","atlas-v98.html","atlas-v99.html","atlas-v100.html","atlas-v101.html","atlas-v102.html","atlas-v103.html","atlas-v104.html","atlas-v105.html","atlas-v106.html","atlas-v108.html","atlas-v109.html","LEAN_THEOREM_GLOSSARY_v62.json","LEAN_THEOREM_GLOSSARY_v62.md","LEAN_THEOREM_GLOSSARY_v63.json","LEAN_THEOREM_GLOSSARY_v63.md","LEAN_THEOREM_GLOSSARY_v65.json","LEAN_THEOREM_GLOSSARY_v65.md","LEAN_THEOREM_GLOSSARY_v66.json","LEAN_THEOREM_GLOSSARY_v66.md","LEAN_THEOREM_GLOSSARY_v67.json","LEAN_THEOREM_GLOSSARY_v67.md","LEAN_THEOREM_GLOSSARY_v70.json","LEAN_THEOREM_GLOSSARY_v70.md","LEAN_THEOREM_GLOSSARY_v71.json","LEAN_THEOREM_GLOSSARY_v71.md","LEAN_THEOREM_GLOSSARY_v72.json","LEAN_THEOREM_GLOSSARY_v72.md","LEAN_THEOREM_GLOSSARY_v75.json","LEAN_THEOREM_GLOSSARY_v75.md","LEAN_THEOREM_GLOSSARY_v77.json","LEAN_THEOREM_GLOSSARY_v77.md","LEAN_THEOREM_GLOSSARY_v83.json","LEAN_THEOREM_GLOSSARY_v83.md","LEAN_THEOREM_GLOSSARY_v85.json","LEAN_THEOREM_GLOSSARY_v85.md","LEAN_THEOREM_GLOSSARY_v87.json","LEAN_THEOREM_GLOSSARY_v87.md","LEAN_THEOREM_GLOSSARY_v88.json","LEAN_THEOREM_GLOSSARY_v88.md","LEAN_THEOREM_GLOSSARY_v89.json","LEAN_THEOREM_GLOSSARY_v89.md","LEAN_THEOREM_GLOSSARY_v90.json","LEAN_THEOREM_GLOSSARY_v90.md","LEAN_THEOREM_GLOSSARY_v91.json","LEAN_THEOREM_GLOSSARY_v91.md","LEAN_THEOREM_GLOSSARY_v92.json","LEAN_THEOREM_GLOSSARY_v92.md","LEAN_THEOREM_GLOSSARY_v93.json","LEAN_THEOREM_GLOSSARY_v93.md","LEAN_THEOREM_GLOSSARY_v95.json","LEAN_THEOREM_GLOSSARY_v95.md","LEAN_THEOREM_GLOSSARY_v96.json","LEAN_THEOREM_GLOSSARY_v96.md","LEAN_THEOREM_GLOSSARY_v99.json","LEAN_THEOREM_GLOSSARY_v99.md","LEAN_THEOREM_GLOSSARY_v100.json","LEAN_THEOREM_GLOSSARY_v100.md","LEAN_THEOREM_GLOSSARY_v103.json","LEAN_THEOREM_GLOSSARY_v103.md","LEAN_THEOREM_GLOSSARY_v104.json","LEAN_THEOREM_GLOSSARY_v104.md","LEAN_THEOREM_GLOSSARY_v105.json","LEAN_THEOREM_GLOSSARY_v105.md","LEAN_THEOREM_GLOSSARY_v106.json","LEAN_THEOREM_GLOSSARY_v106.md","LEAN_THEOREM_GLOSSARY_v108.json","LEAN_THEOREM_GLOSSARY_v108.md","LEAN_THEOREM_GLOSSARY_v109.json","LEAN_THEOREM_GLOSSARY_v109.md"]
    files += ["atlas-suite/README.md","atlas-suite/index.html","atlas-suite/SHA256SUMS"]
    payload = {name:payload_bytes(name) for name in files}
    payload.update(outputs)
    outputs["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name,data in sorted(payload.items())).encode()
    for name,data in outputs.items():
        if args.check:
            check((ROOT/name).read_bytes() == data, f"Stale {name}")
        else:
            (ROOT/name).write_bytes(data)
    print(f"Checked {len(payload)} payload hashes and rendered page." if args.check else "Generated index.html and SHA256SUMS.")
