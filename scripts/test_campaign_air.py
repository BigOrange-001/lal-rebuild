"""Desktop isolation and saved campaign invariants. No AIR or interactive session required."""

import ctypes as ct
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from campaign_air.isolated import _bind, run_air


def desktop_name():
    user = ct.WinDLL("user32", use_last_error=True)
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    current = _bind(kernel, "GetCurrentThreadId", wt.DWORD)
    desktop = _bind(user, "GetThreadDesktop", wt.HDESK, wt.DWORD)
    name = _bind(user, "GetUserObjectInformationW", wt.BOOL, wt.HANDLE, ct.c_int,
                 ct.c_void_p, wt.DWORD, ct.POINTER(wt.DWORD))
    text = ct.create_unicode_buffer(512)
    size = wt.DWORD()
    if not name(desktop(current()), 2, text, ct.sizeof(text), ct.byref(size)):
        raise ct.WinError(ct.get_last_error())
    return text.value


class CampaignTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_private_desktop(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "probe.txt"
            parent = desktop_name()
            claimed = []
            run_air([sys.executable, "-B", Path(__file__).resolve(), "--probe", output],
                    cwd=folder, timeout=20, on_start=lambda pid, tid, desk: claimed.append(desk))
            self.assertEqual(desktop_name(), parent)
            self.assertNotEqual(claimed[0], parent)
            self.assertEqual(output.read_text("utf8"), claimed[0])

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_nonzero_exit_is_not_ignored(self):
        with self.assertRaises(subprocess.CalledProcessError) as exc:
            run_air([sys.executable, "-c", "raise SystemExit(7)"], cwd=Path.cwd(), timeout=20)
        self.assertEqual(exc.exception.returncode, 7)

    def test_archive(self):
        data = json.loads((Path(__file__).parent / "campaign_air/teams.json").read_text("utf8"))
        expected = [f"M_{chapter:03}_{stage}" for chapter in range(31, 61) for stage in range(1, 6)]
        self.assertEqual(list(data["stages"]), expected)
        for cid, row in data["stages"].items():
            with self.subTest(cid=cid):
                n = 1 + int(cid >= "M_040_1") + int(cid >= "M_050_1")
                for name in ("kits", "power", "enemies", "cards"):
                    self.assertEqual(len(row[name]), n)
                samples = [row, *row.get("checks", [])]
                self.assertEqual(len({sample["base"] for sample in samples}), len(samples))
                for sample in samples:
                    trials, wins = sample.get("trials", 100), sample["wins"]
                    waves = sample.get("waves", [wins])
                    self.assertEqual(len(waves), n)
                    self.assertGreater(trials, 0)
                    self.assertTrue(all(0 <= wins <= count <= trials for count in waves))
                    self.assertGreaterEqual(wins, sum(waves) - (n - 1) * trials)
                    if "won" in sample:
                        recorded = sample["won"]
                        self.assertEqual(recorded, sorted(set(recorded)))
                        self.assertEqual(len(recorded), wins)
                        self.assertTrue(all(1 <= i <= trials for i in recorded))
                self.assertTrue(all(len(team) == 5 for team in row["cards"]))
                for team in row.get("training", []):
                    self.assertFalse(any(unit.get("morph") for unit in team))
                self.assertTrue(set(row["kits"]) <= set(data["kits"]))
                for own, foe in zip(row["power"], row["enemies"]):
                    self.assertGreater(own, 0)
                    self.assertLessEqual(own * 100, foe)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--probe":
        Path(sys.argv[2]).write_text(desktop_name(), "utf8")
    else:
        unittest.main()
