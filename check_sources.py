"""Check the pinned GitHub files and line anchors in the observatory."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
PATTERN = re.compile(r"https://github\.com/([\w.-]+)/([\w.-]+)/blob/([0-9a-f]{40})/([^#\s)\"<>]+)(?:#L([1-9]\d*)(?:-L([1-9]\d*))?)?")
EVIDENCE = {"4a.md":("2.2304314751","2.2304323250"),
            "4b.md":("0.7580764741243","0.758076588229"),
            "4c.md":("2.505331884734","2.505332611","2.5053376")}


def collect(root):
    rows = {}
    topics = json.loads((root/"topics.json").read_text("utf-8"))
    for t in topics:
        url = t["url"]
        if url.startswith("https://github.com/"):
            if not PATTERN.fullmatch(url):
                raise ValueError("Unexpected topic link "+url)
            rows.setdefault(url,[]).append(t["id"])
    for page in ("index.html","README.md"):
        for match in PATTERN.finditer((root/page).read_text("utf-8")):
            if page not in rows.setdefault(match[0],[]):
                rows[match[0]].append(page)
    return rows


def remote(keys):
    result = {}
    for start in range(0,len(keys),8):
        group = keys[start:start+8]
        fields = []
        for i,(owner,repo,commit,path) in enumerate(group):
            expr=json.dumps(commit+":"+path)
            fields.append(f'p{i}:repository(owner:"{owner}",name:"{repo}")'+'{object(expression:'+expr+'){... on Blob {oid byteSize isTruncated text}}}')
        request = {"query":"query {"+" ".join(fields)+"}"}
        proc=subprocess.run(["gh","api","graphql","--input","-"],input=json.dumps(request),encoding="utf8",
                            stdout=subprocess.PIPE,check=True,timeout=180)
        response=json.loads(proc.stdout)
        if response.get("errors"):
            raise ValueError(response["errors"])
        for i,key in enumerate(group):
            item=response["data"][f"p{i}"]["object"]
            if not item or item.get("isTruncated") or not item.get("text"):
                raise ValueError(f"Unavailable text {key}")
            data=item["text"].encode("utf8")
            header=b"blob "+str(len(data)).encode()+b"\0"
            if len(data)!=item["byteSize"] or hashlib.sha1(header+data).hexdigest()!=item["oid"]:
                raise ValueError(f"Git blob digest mismatch {key}")
            result[key]=item
        print(f"Verified {len(result)} of {len(keys)} distinct source objects",flush=True)
    return result


def inspect(root,report):
    rows=collect(root)
    unique=sorted({PATTERN.fullmatch(url).groups()[:4] for url in rows})
    sources=remote(unique)
    evidence=[]
    for url,ids in rows.items():
        groups=PATTERN.fullmatch(url).groups()
        file=sources[groups[:4]]
        body=file["text"]
        lines=body.splitlines()
        first,last=groups[4:]
        sample=""
        if first:
            a,b=int(first),int(last or first)
            if not (1<=a<=b<=len(lines)):
                raise ValueError("Line range outside pinned file "+url)
            sample="\n".join(lines[a-1:b])
            if "/79d31c73134c53274d277fd1e3affb82ce23d9c4/" in url:
                for topic in ids:
                    if topic.startswith("M") and topic not in sample:
                        raise ValueError("Archived topic outside cited line "+url)
        if groups[0:2]==("teorth","optimizationproblems"):
            for number in EVIDENCE[Path(groups[3]).name]:
                if number not in body:
                    raise ValueError("Missing "+number+" in "+url)
        evidence.append(dict(labels=ids,url=url,blob=file["oid"],sha256=hashlib.sha256(body.encode()).hexdigest(),
                             lines=len(lines),selection=sample))
    count=sum(sum(bool(re.fullmatch(r"M\d\d",label)) for label in ids) for ids in rows.values())
    if count!=41:
        raise ValueError("Expected 41 pinned topic citations")
    if report:
        report.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(f"Checked {count} topic citations, {len(rows)} file links, {len(unique)} Git blobs, "
          f"{sum(bool(x['selection']) for x in evidence)} line anchors.")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=ROOT)
    cli.add_argument("--report",type=Path)
    args=cli.parse_args()
    inspect(args.root,args.report)
