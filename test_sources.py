"""Independent checks for the archived terminal rule and source links."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import json
import hashlib

import check_sources as audit


class SourceTests(unittest.TestCase):
    def test_full_board_draw(self):
        # The position is from the first MB5 issue. Bit 0 denotes square 0.
        maker, breaker = 0x2718D599, 0x58E72A66
        self.assertEqual((maker.bit_count(), breaker.bit_count()), (15, 16))
        self.assertEqual(maker & breaker, 0)
        self.assertEqual(maker | breaker, (1 << 31) - 1)
        after = maker | (1 << 31)
        lines = {sum(1 << x for x in range(i, j + 1, (j - i)//4))
                 for i in range(32) for j in range(i + 4, 32, 4)}
        self.assertEqual(len(lines), 112)
        self.assertFalse(any(after & line == line for line in lines))
        replies = [y for y in range(32) if not ((after | breaker) >> y & 1)]
        self.assertEqual(replies, [])
        # With no replies, even a continuation that always fails is universal.
        self.assertTrue(all(False for y in replies))
        self.assertFalse(bool(replies) and all(False for y in replies))

    def test_pinned_topics(self):
        rows = audit.collect(audit.ROOT)
        ids = [label for labels in rows.values() for label in labels if label.startswith("M")]
        self.assertEqual(sorted(ids), [f"M{i:02}" for i in range(1, 42)])

    def test_git_object_integrity(self):
        key = ("example", "demo", "0"*40, "notes.md")
        content = "A\n"
        item = dict(text=content, byteSize=2, isTruncated=False,
                    oid=hashlib.sha1(b"blob 2\0A\n").hexdigest())
        def response(*args, **kwargs):
            body = {"data":{"p0":{"object":item}}}
            return SimpleNamespace(stdout=json.dumps(body))
        with patch("check_sources.subprocess.run", side_effect=response):
            self.assertEqual(audit.remote([key])[key], item)
            for k, v in (("oid","f"*40), ("byteSize",1), ("text","B\n"), ("isTruncated",True)):
                with self.subTest(field=k), patch.dict(item, {k:v}):
                    with self.assertRaises(ValueError):
                        audit.remote([key])

    def test_invalid_line_ranges(self):
        prefix = "https://github.com/example/demo/blob/" + "1"*40 + "/README.md"
        key = audit.PATTERN.fullmatch(prefix).groups()[:4]
        for fragment in ("#L2", "#L2-L1", "#L1-L3"):
            with self.subTest(anchor=fragment), patch("check_sources.collect",return_value={prefix+fragment:["M01"]}), \
                 patch("check_sources.remote",return_value={key:{"text":"A\n"}}):
                with self.assertRaisesRegex(ValueError, "Line range"):
                    audit.inspect(audit.ROOT, None)

    def test_calculator_transcription(self):
        ref = ("0thernes", "erdos142-m03-m04-explicit-upper-bounds", "1"*40)
        cert = ref + ("lean/CertsM03M04.lean",)
        cover = ref + ("lean/KFreeUpperBounds.lean",)
        rows = [[k,k-1,k] for k in range(3,10)]
        data = "const blocks = " + json.dumps(rows) + ";"
        files = {
            cert: {"text": "\n".join(
                f"theorem r{k}_{b}_upper (A : Nat → Bool) (hA : IsKFree {k} {b} A) :\n"
                f" countIn {b} A ≤ {a} :=" for k,a,b in rows)},
            cover: {"text": "theorem block_cover {k M B : Nat} (_hM : M > 0) "
                     "(hBase : ∀ (A : Nat → Bool), IsKFree k M A → countIn M A ≤ B) "
                     "(N : Nat) (A : Nat → Bool) (hA : IsKFree k N A) : "
                     "countIn N A ≤ (N / M) * B + (N % M) :="},
        }
        audit.inspect_calculator(data,files)
        for edit in (data.replace("3, 2, 3","3, 1, 3"), data+ "\n"+data):
            with self.assertRaises(ValueError):
                audit.inspect_calculator(edit,files)
        files[cover]["text"] = files[cover]["text"].replace("N % M","0")
        with self.assertRaisesRegex(ValueError,"block_cover"):
            audit.inspect_calculator(data,files)

    def test_local_catalogue(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import audit_suite
        raw = ("<title>2 LEAN 4 CORE KERNELS · 5 L</title>\r\n"
               "const LEAN_SUITE_2 = [\r\n"
               "[1,'A.lean','m03',1,'text'],\r\n"
               "[2,'B.lean','m03',2,'text']\r\n];").encode()
        names, facts = audit_suite.catalogue(raw)
        self.assertEqual(facts["headline_minus_rows"],2)
        self.assertEqual(facts["categories"],{"m03":2})
        for before, after in [(b"B.lean",b"A.lean"),(b"[2,",b"[3,"),(b"_2 =",b"_1 ="),
                              (b"A.lean",b"../A.lean"),(b"1,'text'",b"0,'text'")]:
            with self.assertRaises(ValueError):
                audit_suite.catalogue(raw.replace(before,after))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for sub in ("other", ".lake"):
                (root/sub).mkdir()
            (root/"A.lean").write_bytes(b"example\n")
            (root/".lake"/"A.lean").write_bytes(b"ignored\n")
            self.assertEqual(audit_suite.compare(names,root),
                             dict(missing=1,unique=1,ambiguous=0,equal_line_count=1))
            (root/"other"/"A.lean").write_bytes(b"duplicate\n")
            (root/"B.lean").write_bytes(b"short\n")
            self.assertEqual(audit_suite.compare(names,root),
                             dict(missing=0,unique=1,ambiguous=1,equal_line_count=0))


if __name__ == "__main__":
    unittest.main()
