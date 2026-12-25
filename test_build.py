"""Unit and adversarial tests for evidence scope. No network needed."""
import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
import subprocess

import build
import catalogue


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.names = []
        self.hrefs = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.names.append(a["id"])
        if tag == "a":
            self.hrefs.append(a["href"])
        if tag == "script" and "src" in a:
            self.scripts.append(a["src"])


class TestPage(unittest.TestCase):
    def setUp(self):
        self.obs, self.inv, self.topics = [json.loads(build.read(n+".json"))
                                           for n in ("observations","inventory","topics")]
        self.template = build.read("page.html.in")

    def generate(self):
        return build.render(self.obs, self.inv, self.topics, self.template)

    def reject(self):
        with self.assertRaises(ValueError):
            self.generate()

    def test_reject_crlf_before_hashing(self):
        with patch.object(Path, "read_bytes", return_value=b"license\r\n"):
            with self.assertRaisesRegex(ValueError, "LICENSE must use LF"):
                build.payload_bytes("LICENSE")
        with patch.object(Path, "read_bytes", return_value=b"license\n"):
            self.assertEqual(build.payload_bytes("LICENSE"), b"license\n")

    def test_document(self):
        html = self.generate()
        tree = Structure()
        tree.feed(html)
        self.assertFalse(tree.scripts)
        self.assertEqual(len(tree.names), len(set(tree.names)))
        for href in tree.hrefs:
            if href.startswith("#"):
                self.assertIn(href[1:],tree.names)
            elif not href.startswith("https://"):
                self.assertIn(href,("atlas-suite/index.html","observations.json","inventory.json","topics.json","SHA256SUMS","atlas-v56.html","atlas-v57.html","atlas-v58.html","atlas-v59.html","atlas-v60.html","atlas-v61.html","atlas-v62.html","atlas-v63.html","atlas-v64.html","atlas-v65.html","atlas-v66.html","atlas-v67.html","atlas-v68.html","atlas-v70.html","atlas-v71.html","atlas-v72.html","atlas-v74.html","atlas-v75.html","atlas-v76.html","atlas-v77.html","atlas-v78.html","atlas-v79.html","atlas-v80.html","atlas-v81.html","atlas-v82.html","atlas-v83.html","atlas-v84.html","atlas-v85.html","atlas-v86.html","atlas-v87.html","atlas-v88.html","atlas-v89.html","atlas-v90.html","atlas-v91.html","atlas-v92.html","atlas-v93.html","atlas-v94.html","atlas-v95.html","atlas-v96.html","atlas-v97.html","atlas-v98.html","atlas-v99.html","atlas-v100.html","atlas-v101.html","atlas-v102.html","atlas-v103.html","atlas-v104.html","atlas-v105.html","atlas-v106.html","atlas-v108.html","atlas-v109.html","LEAN_THEOREM_GLOSSARY_v62.json","LEAN_THEOREM_GLOSSARY_v62.md","LEAN_THEOREM_GLOSSARY_v63.json","LEAN_THEOREM_GLOSSARY_v63.md","LEAN_THEOREM_GLOSSARY_v65.json","LEAN_THEOREM_GLOSSARY_v65.md","LEAN_THEOREM_GLOSSARY_v66.json","LEAN_THEOREM_GLOSSARY_v66.md","LEAN_THEOREM_GLOSSARY_v67.json","LEAN_THEOREM_GLOSSARY_v67.md","LEAN_THEOREM_GLOSSARY_v70.json","LEAN_THEOREM_GLOSSARY_v70.md","LEAN_THEOREM_GLOSSARY_v71.json","LEAN_THEOREM_GLOSSARY_v71.md","LEAN_THEOREM_GLOSSARY_v72.json","LEAN_THEOREM_GLOSSARY_v72.md","LEAN_THEOREM_GLOSSARY_v75.json","LEAN_THEOREM_GLOSSARY_v75.md","LEAN_THEOREM_GLOSSARY_v77.json","LEAN_THEOREM_GLOSSARY_v77.md","LEAN_THEOREM_GLOSSARY_v83.json","LEAN_THEOREM_GLOSSARY_v83.md","LEAN_THEOREM_GLOSSARY_v85.json","LEAN_THEOREM_GLOSSARY_v85.md","LEAN_THEOREM_GLOSSARY_v87.json","LEAN_THEOREM_GLOSSARY_v87.md","LEAN_THEOREM_GLOSSARY_v88.json","LEAN_THEOREM_GLOSSARY_v88.md","LEAN_THEOREM_GLOSSARY_v89.json","LEAN_THEOREM_GLOSSARY_v89.md","LEAN_THEOREM_GLOSSARY_v90.json","LEAN_THEOREM_GLOSSARY_v90.md","LEAN_THEOREM_GLOSSARY_v91.json","LEAN_THEOREM_GLOSSARY_v91.md","LEAN_THEOREM_GLOSSARY_v92.json","LEAN_THEOREM_GLOSSARY_v92.md","LEAN_THEOREM_GLOSSARY_v93.json","LEAN_THEOREM_GLOSSARY_v93.md","LEAN_THEOREM_GLOSSARY_v95.json","LEAN_THEOREM_GLOSSARY_v95.md","LEAN_THEOREM_GLOSSARY_v96.json","LEAN_THEOREM_GLOSSARY_v96.md","LEAN_THEOREM_GLOSSARY_v99.json","LEAN_THEOREM_GLOSSARY_v99.md","LEAN_THEOREM_GLOSSARY_v100.json","LEAN_THEOREM_GLOSSARY_v100.md","LEAN_THEOREM_GLOSSARY_v103.json","LEAN_THEOREM_GLOSSARY_v103.md","LEAN_THEOREM_GLOSSARY_v104.json","LEAN_THEOREM_GLOSSARY_v104.md","LEAN_THEOREM_GLOSSARY_v105.json","LEAN_THEOREM_GLOSSARY_v105.md","LEAN_THEOREM_GLOSSARY_v106.json","LEAN_THEOREM_GLOSSARY_v106.md","LEAN_THEOREM_GLOSSARY_v108.json","LEAN_THEOREM_GLOSSARY_v108.md","LEAN_THEOREM_GLOSSARY_v109.json","LEAN_THEOREM_GLOSSARY_v109.md"))
        for n in range(1,42):
            self.assertIn(f"M{n:02}",tree.names)
        for r in self.obs["repositories"]:
            self.assertIn(f'https://github.com/0thernes/{r["name"]}/tree/{r["commit"]}',tree.hrefs)
        for text in ("LIVE VERIFIED","TRIPLE CROWN","#1 WORLDWIDE","ALL #1","@@"):
            self.assertNotIn(text,html)
        self.assertIn("aN + b²", html)

    def test_companion_coverage(self):
        self.assertEqual(len(catalogue.COMPANIONS), 4)
        self.assertTrue(all(catalogue.in_scope(name) for name in catalogue.COMPANIONS))
        self.assertFalse(catalogue.in_scope("capset-4a-world-record-lean4/../other"))
        self.assertFalse(catalogue.in_scope("optimizationproblems"))
        name = "openai-family159-forensic-audit"
        self.inv.pop(name)
        self.obs["repositories"] = [r for r in self.obs["repositories"] if r["name"] != name]
        self.reject()

    def test_repository_missing(self):
        self.inv.pop(next(iter(self.inv)))
        self.reject()

    def test_bad_oid(self):
        self.obs["repositories"][0]["commit"] = "../bad"
        self.reject()

    def test_wrong_tree(self):
        self.obs["repositories"][0]["commit"] = "0"*40
        self.reject()

    def test_duplicate_repository(self):
        self.obs["repositories"].append(self.obs["repositories"][0])
        self.reject()

    def test_unknown_checks(self):
        self.obs["repositories"][0]["checks"] = None
        self.assertIn("No rollup",self.generate())
        self.obs["repositories"][0]["checks"] = "UNVERIFIED"
        self.reject()

    def test_count_limit(self):
        self.inv[next(iter(self.inv))]["groups"]["Lean"] = -1
        self.reject()

    def test_metric_order(self):
        self.topics[1] = self.topics[0]
        self.reject()

    def test_unpinned_source(self):
        self.topics[0]["url"] = "https://github.com/0thernes/erdos-142-atlas/blob/main/ATLAS.md"
        self.reject()

    def test_unsafe_link(self):
        self.topics[0]["url"] = "javascript:bad"
        self.reject()

    def test_escape(self):
        self.topics[0]["name"] = "<button>edit</button>"
        self.assertIn("&lt;button&gt;edit&lt;/button&gt;",self.generate())

    def test_pr_merge(self):
        self.obs["pull_requests"][0]["mergedAt"] = None
        self.reject()

    def test_pr_link(self):
        self.obs["pull_requests"][0]["url"] += "1"
        self.reject()

    def test_historical_consolidations(self):
        states = {pr["number"]:pr["state"] for pr in self.obs["pull_requests"]}
        for n in (1130,1139,1134):
            self.assertEqual(states[n],"CLOSED")
        for n in (946,1149,1150,1151):
            self.assertEqual(states[n],"MERGED")

    def test_reversed_timestamp(self):
        self.obs["captured"]="2020-01-01T00:00:00Z"
        self.reject()


class TestInventory(unittest.TestCase):
    def test_order_independent_and_sensitive(self):
        rows=[("A.lean","1"*40),("docs/notes.tex","2"*40),("CITATION.cff","3"*40)]
        a=catalogue.summarise(rows)
        self.assertEqual(a,catalogue.summarise(rows[::-1]))
        self.assertEqual(a["groups"]["Lean"],1)
        self.assertEqual(a["groups"]["TeX"],1)
        self.assertEqual(a["groups"]["Citation"],1)
        rows[0]=("A.lean","4"*40)
        self.assertNotEqual(a["inventory"],catalogue.summarise(rows)["inventory"])

    def test_truncated(self):
        proc=subprocess.CompletedProcess([],0,b'{"truncated":true,"tree":[]}')
        with patch.object(subprocess,"run",return_value=proc), self.assertRaises(ValueError):
            catalogue.api_tree("erdos-142-atlas","0"*40)

    def test_regular_files_only(self):
        raw=b"100644 blob "+b"a"*40+b"\tA.lean\0"+b"120000 blob "+b"b"*40+b"\tLink.lean\0"
        raw+=b"160000 commit "+b"c"*40+b"\tsubmodule\0"
        with patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,raw)):
            self.assertEqual(catalogue.git_tree(Path("."),"0"*40),[["A.lean","a"*40]])

    def test_bad_input(self):
        for rows in ([],[("a","1"*40)]*2,[("A","invalid")]):
            with self.assertRaises(ValueError):
                catalogue.summarise(rows)


if __name__ == "__main__":
    unittest.main()
