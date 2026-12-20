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


if __name__ == "__main__":
    unittest.main()
