"""Read repository trees at recorded Git IDs. Never execute target repository code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import subprocess
import re
import time


COMPANIONS = frozenset({
    "capset-4a-world-record-lean4",
    "openai-family159-forensic-audit",
    "sa3-h3-world-record-lean4",
    "torus-reducible-3fibre-lrat-lean4",
})


def in_scope(name):
    return name in COMPANIONS or bool(re.fullmatch(r"erdos-?142-[a-z0-9-]+", name))


def git_tree(path, oid):
    proc = subprocess.run(["git", "--no-optional-locks", "--no-replace-objects",
        "-C", str(path), "ls-tree", "-rz", oid], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode:
        return None
    entries = []
    for record in proc.stdout.rstrip(b"\0").split(b"\0"):
        header, filename = record.split(b"\t", 1)
        mode, kind, blob = header.split(b" ")
        if mode in (b"100644", b"100755") and kind == b"blob":
            entries.append([filename.decode("utf-8"), blob.decode("ascii")])
    return entries


def api_tree(name, oid):
    for attempt in range(3):
        try:
            proc = subprocess.run(["gh", "api", f"repos/0thernes/{name}/git/trees/{oid}?recursive=1"],
                                  stdout=subprocess.PIPE, check=True, timeout=180)
            break
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))
    reply = json.loads(proc.stdout)
    if reply["truncated"]:
        raise ValueError(f"Truncated response for {name}. Use a local checkout.")
    return [[row["path"], row["sha"]] for row in reply["tree"]
            if row["type"]=="blob" and row["mode"] in ("100644", "100755")]


def summarise(entries):
    groups = {k:[] for k in ("Lean", "TeX", "PDF", "Workflows", "Citation", "Checksums")}
    if not entries or len({p for p,_ in entries}) != len(entries):
        raise ValueError("Empty tree or duplicate path")
    for path, blob in entries:
        if not re.fullmatch("[a-f0-9]{40}",blob) or not path or "\0" in path:
            raise ValueError("Invalid tree entry")
        p = PurePosixPath(path)
        low = p.name.lower()
        for kind in ("Lean","TeX","PDF"):
            if p.suffix.lower() == "."+kind.lower():
                groups[kind].append(path)
        if p.parent.as_posix()==".github/workflows" and p.suffix in (".yml",".yaml"):
            groups["Workflows"].append(path)
        if low=="citation.cff" and len(p.parts)==1:
            groups["Citation"].append(path)
        if low.endswith(".sha256") or low in ("sha256sums","sha256sums.txt"):
            groups["Checksums"].append(path)
    digest = sha256()
    for path, blob in sorted(entries):
        digest.update(blob.encode("ascii")+b"\t"+path.encode()+b"\0")
    return {"files":len(entries),"inventory":digest.hexdigest(),
            "groups":{k:len(v) for k,v in groups.items()}}


def collect(observations, paths, cache):
    index={}
    for i, row in enumerate(observations["repositories"],1):
        oid=row["commit"]
        name=row["name"]
        if not re.fullmatch("[a-f0-9]{40}",oid) or not in_scope(name):
            raise ValueError("Invalid GitHub revision or repository name")
        if name in index:
            raise ValueError("Duplicate repository")
        cached=cache/(oid+".json") if cache else None
        if cached and cached.is_file():
            index[name]=json.loads(cached.read_text("utf-8"))
            continue
        entries=None
        for path in paths.get(name,[]):
            entries=git_tree(path,oid)
            if entries:
                break
        if not entries:
            entries=api_tree(name,oid)
        item={"commit":oid, **summarise(entries)}
        index[name]=item
        if cached:
            cached.write_text(json.dumps(item),encoding="utf-8")
        print(i,name,item["files"],flush=True)
    if not index:
        raise ValueError("Empty capture")
    return index


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--observations",type=Path,default=Path("observations.json"))
    cli.add_argument("--output",type=Path,default=Path("inventory.json"))
    cli.add_argument("--paths",type=Path,help="Private JSON of repository names to arrays of checkout paths")
    cli.add_argument("--cache",type=Path,help="Optional local cache. Omit for an independent replay.")
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    if args.cache:
        args.cache.mkdir(exist_ok=True)
    paths=json.loads(args.paths.read_text("utf-8-sig")) if args.paths else {}
    data=collect(json.loads(args.observations.read_text("utf-8")),paths,args.cache)
    if args.check:
        if data!=json.loads(args.output.read_text("utf-8")):
            raise SystemExit("Committed inventory differs from Git objects")
    else:
        args.output.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8",newline="\n")
