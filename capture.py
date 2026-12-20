"""Capture the public GitHub objects behind this catalogue, using gh's read permission."""
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def query(body):
    for attempt in range(3):
        try:
            response = subprocess.run(
                ["gh", "api", "graphql", "--input", "-"],
                input=json.dumps({"query": "query {" + body + "}"}).encode(),
                stdout=subprocess.PIPE, check=True, timeout=180)
            break
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))
    obj = json.loads(response.stdout)
    if obj.get("errors"):
        raise ValueError(obj["errors"])
    return obj["data"]


def repositories():
    cursor = None
    names = set()
    while True:
        page = query('user(login:"0thernes"){repositories(first:100,privacy:PUBLIC,'
                     'ownerAffiliations:OWNER,after:' + json.dumps(cursor) +
                     '){nodes{name isFork} pageInfo{hasNextPage endCursor}}}')["user"]["repositories"]
        for item in page["nodes"]:
            if not item["isFork"] and re.fullmatch(r"erdos-?142-[a-z0-9-]+", item["name"]):
                names.add(item["name"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    if not names:
        raise ValueError("Empty public inventory")
    return sorted(names)


def snapshot():
    now = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    start = now()
    names = repositories()
    rows = []
    for i in range(0, len(names), 35):
        fields = """name isPrivate isArchived
          defaultBranchRef{name target{... on Commit{oid committedDate
          statusCheckRollup{state} signature{isValid state}}}}
          latestRelease{tagName publishedAt tagCommit{oid}}"""
        batch = names[i:i+35]
        data = query(" ".join(
            'r%d:repository(owner:"0thernes",name:"%s"){%s}' % (j, name, fields)
            for j, name in enumerate(batch)))
        for j, name in enumerate(batch):
            repo = data["r%d" % j]
            if repo["name"] != name or repo["isPrivate"]:
                raise ValueError("Public repository changed during retrieval")
            ref = repo["defaultBranchRef"]
            target = ref["target"]
            release = repo["latestRelease"]
            sig = target["signature"]
            rollup = target["statusCheckRollup"]
            rows.append(dict(name=name, branch=ref["name"], commit=target["oid"],
                             date=target["committedDate"], archived=repo["isArchived"],
                             signature=sig, checks=rollup["state"] if rollup else None,
                             release=release))
        print(len(rows), "of", len(names), file=sys.stderr, flush=True)
    requests = []
    for owner, repo, numbers in [
        ("teorth", "optimizationproblems", (946, 1130, 1134, 1139, 1149, 1150, 1151)),
        ("google-deepmind", "formal-conjectures", (10614,))]:
        selection = ' '.join('p%d:pullRequest(number:%d){number state mergedAt closedAt url}' % (n,n)
                             for n in numbers)
        data = query('repository(owner:"%s",name:"%s"){%s}' % (owner, repo, selection))["repository"]
        requests.extend(data["p%d" % n] for n in numbers)
    return dict(started=start, captured=now(), repositories=rows, pull_requests=requests)


if __name__ == "__main__":
    output = json.dumps(snapshot(), ensure_ascii=False, indent=2) + "\n"
    Path(sys.argv[1] if len(sys.argv) > 1 else "observations.json").write_text(
        output, encoding="utf8", newline="\n")
