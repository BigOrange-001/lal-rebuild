"""Mix the six-star Knight's own bank sounds with one dry, four-hit SFX take.

Use --foley with the isolated parry, slash, impact and shimmer reel. The final
MP3s are checked in so building the game does not require the original take.
Run build_hero_sound_bank.py --december-only after changing the mix.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from build_hero_sound_bank import DESIGN, DEST, RATE

# Duration, accent time, then layers as (source, cut in, cut out, start, gain).
# Keep the first sword transient at .16 and the plunge at .45 including MP3 priming.
CUES = {
    "vow:bind": (.64, .08, [
        ("d:gvow", .09, .64, .025, .34), ("foley", 0, .52, .03, 1.3)]),
    "vow:block": (.43, .05, [
        ("d:gaegis", .04, .36, .04, .36), ("foley", 0, .41, 0, 2.15)]),
    "vow:slash": (.71, .16, [
        ("d:glion", .05, .76, 0, .58), ("foley", 2.12, 2.48, 0, 1.6)]),
    "vow:shield": (.51, .10, [
        ("d:gmane", .03, .54, 0, .38), ("foley", 6.28, 6.70, .02, .18)]),
    "vow:verdict": (1.48, .45, [
        ("d:gverdict", .055, .47, 0, .57), ("foley", 2.09, 2.46, .22, .63),
        ("d:gverdict", .47, 1.49, .355, .60), ("foley", 3.79, 4.92, .35, 1.25)]),
    "vow:triumph": (.86, .16, [
        ("d:gpurge", .065, .85, 0, .36), ("foley", 6.28, 7.14, 0, .68)]),
    "mark:g_will": (.24, .06, [("foley", .005, .245, 0, 1.1)]),
    "mark:g_villain": (.29, .08, [("d:glion", .405, .695, 0, .32)]),
}


def convert(ffmpeg, args, raw):
    return subprocess.run([str(ffmpeg), "-v", "error", *args], input=raw,
                          stdout=subprocess.PIPE, check=True).stdout


def render(foley, ffmpeg):
    data = DEST.read_bytes()
    header = int.from_bytes(data[:4], "big") + 4
    index = json.loads(data[4:header])
    pcm = {}

    def source(key):
        if key not in pcm:
            if key == "foley":
                raw = foley.read_bytes()
            else:
                offset, size = index[key]
                raw = data[header+offset:header+offset+size]
            samples = convert(ffmpeg, ["-i", "pipe:0", "-ar", str(RATE), "-ac", "1", "-f", "f32le", "pipe:1"], raw)
            pcm[key] = np.frombuffer(samples, dtype="<f4")
        return pcm[key]

    recordings = DESIGN / "recordings"
    manifest = recordings / "events.json"
    events = json.loads(manifest.read_text("utf8"))
    for cue, (duration, accent, layers) in CUES.items():
        mix = np.zeros(round(RATE * duration))
        for key, begin, end, at, gain in layers:
            start = round(at * RATE)
            part = source(key)[round(begin * RATE):round(end * RATE)] * gain
            if len(part) != round((end - begin) * RATE):
                raise ValueError("Missing source material for " + cue)
            part[:96] *= np.linspace(0, 1, 96)
            tail = min(round(RATE * .105), len(part)//3)
            part[-tail:] *= np.cos(np.linspace(0, np.pi/2, tail)) ** 2
            mix[start:start+len(part)] += part
        raw = (.96*np.tanh(mix)).astype("<f4").tobytes()
        clip = convert(ffmpeg, ["-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
                                "-c:a", "libmp3lame", "-b:a", "64k", "-write_xing", "0",
                                "-id3v2_version", "0", "-f", "mp3", "pipe:1"], raw)
        (recordings / (cue.replace(":", "_") + ".mp3")).write_bytes(clip)
        events[cue] = dict(bank="GoldenVow", events=list(dict.fromkeys(row[0] for row in layers)),
                           accent_seconds=accent, duration_seconds=duration,
                           recipe="scripts/render_golden_vow.py")
    manifest.write_text(json.dumps(events, ensure_ascii=False, indent=2)+"\n", encoding="utf8", newline="\r\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--foley", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    options = parser.parse_args()
    render(options.foley, options.ffmpeg)
