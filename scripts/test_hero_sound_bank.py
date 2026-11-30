"""Check that every registered hero timeline can read a complete MP3 from the shipped bank."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HeroSoundBank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = (ROOT / "client/resources/app/assets/audio/hero_fx106.bank").read_bytes()
        size = int.from_bytes(bank[:4], "big")
        cls.index = json.loads(bank[4:4+size])
        cls.payload = bank[4+size:]

    def test_all_entries_are_contiguous_mp3s(self):
        offset = 0
        for key, (start, size) in self.index.items():
            with self.subTest(key=key):
                self.assertEqual(start, offset)
                self.assertGreater(size, 0)
                self.assertEqual(self.payload[start:start+2], b"\xff\xfb")
            offset += size
        self.assertEqual(offset, len(self.payload))

    def test_visual_timeline_coverage(self):
        for path in (ROOT / "client/src").glob("*.aspart"):
            for match in re.finditer(r'function heroFxLife([A-Z])106\(.*?\n      }', path.read_text("utf8"), re.S):
                group = match[1].lower()
                for kind in re.findall(r'"(\w+)"', match[0]):
                    self.assertIn(group + ":" + kind, self.index)

    def test_specialized_state_marks(self):
        for path in (ROOT / "client/src").glob("*.aspart"):
            for body in re.findall(r'function heroFxState[A-Z]106\(.*?\n      }', path.read_text("utf8"), re.S):
                for name in re.findall(r'case "(\w+)"', body):
                    self.assertIn("mark:" + name, self.index)


if __name__ == "__main__":
    unittest.main()
