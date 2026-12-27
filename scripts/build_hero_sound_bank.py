"""Rescore hero cues from measured spell spectra. The game plays the finished MP3 bank.

The score names each reference event and its time on the battle presentation clock.
profiles.npz contains quantized spectral envelopes, without PCM or phase. To measure
a new reference, call measure() on mono PCM at RATE before adding it to the archive.
"""
import argparse
import io
import shutil
import struct
import subprocess
import wave
import zlib
import json
from pathlib import Path

import numpy as np

import december_sound_106
import champion_trio_sound

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "config/reconstruction/hero-sound"
DEST = ROOT / "client/resources/app/assets/audio/hero_fx106.bank"
RATE = 32000
SIZE = 1024
HOP = 256
WINDOW = np.hanning(SIZE)
# Keep uniformly spaced bins for bass detail and broader bands for high-frequency texture.
BANDS = np.unique(np.rint(np.geomspace(1, SIZE//2+1, 260)).astype(int)-1)
BINS = np.arange(SIZE//2+1)


def measure(signal):
    signal = signal - np.mean(signal)
    peak = np.max(np.abs(signal))
    if peak < .0001:
        raise ValueError("silent reference")
    active = np.flatnonzero(np.abs(signal) >= peak*.012)
    start = max(0, active[0]-RATE//200)
    signal = signal[start:min(active[-1]+RATE//40, start+int(RATE*1.7))]
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(signal, (HOP, SIZE)), SIZE)[::HOP]
    magnitude = abs(np.fft.rfft(frames*WINDOW))
    # Integrate each band so narrow resonances survive the upper-octave reduction.
    band_power = np.add.reduceat(magnitude**2, BANDS, axis=1)
    rms = np.sqrt(band_power/np.diff(np.r_[BANDS, len(BINS)]))
    db = 20*np.log10(np.maximum(rms/rms.max(), 1e-4))
    return np.rint(np.clip(db+80, 0, 80)*2).astype(np.uint8)


def reconstruct(profile, rng, pitch, speed, duration):
    centres = (BANDS+np.r_[BANDS[1:]-1, BINS[-1]])*.5
    frames = np.arange(0, len(profile), speed)[:max(4, int(duration*RATE/HOP))]
    spectra = profile[np.minimum(frames.astype(int),len(profile)-1)].astype(float)
    mag = np.array([10**((np.interp(BINS/pitch,centres,db,right=0)*.5-80)/20) for db in spectra])
    phase = np.exp(2j*np.pi*rng.random(mag.shape))
    # Reconstruct coherent attacks from magnitude constraints and a fresh phase seed.
    indices = np.arange(len(frames))[:,None]*HOP + np.arange(SIZE)
    length = indices[-1,-1]+1
    norm = np.bincount(indices.ravel(), np.broadcast_to(WINDOW**2, indices.shape).ravel(), minlength=length)
    for iteration in range(10):
        chunks = np.fft.irfft(mag*phase)*WINDOW
        audio = np.bincount(indices.ravel(),chunks.ravel(),minlength=length)/np.maximum(.09,norm)
        if iteration != 9:
            stft = np.fft.rfft(audio[indices]*WINDOW)
            phase = stft/np.maximum(1e-10,abs(stft))
    audio = audio[HOP:][:int(duration*RATE)]
    fade = min(len(audio)//2, int(.055*RATE))
    audio[-fade:] *= np.cos(np.linspace(0,np.pi/2,fade))**2
    audio[:48] *= np.linspace(0,1,48)
    return audio/max(.00001,np.percentile(abs(audio),99.85))


def read_score():
    score = {}
    for line in (DESIGN/"score.txt").read_text("utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        cue,*events = line.split()
        if cue in score:
            raise ValueError("duplicate cue "+cue)
        score[cue] = [(event,float(at)) for event,at in (field.rsplit("@",1) for field in events)]
    return score


def render(cue, layers, profiles):
    rng = np.random.default_rng(zlib.crc32(cue.encode()))
    mark = cue.startswith("mark:")
    duration = .24 if mark else 1.18
    if cue == "e:sdagger":
        duration = .29
    end = int((layers[-1][1]+duration)*RATE)+1
    mix = np.zeros(end)
    for index,(event,at) in enumerate(layers):
        # Clear space for the next attack, retaining a short overlap at contact.
        limit = min(duration,layers[index+1][1]-at+.075) if index+1<len(layers) else duration
        pitch = rng.uniform(.93,1.07)
        if cue.startswith("mark:plasma"):
            pitch *= 2**((int(cue[-1])-2)*2/12)
        signal = reconstruct(profiles[event],rng,pitch,rng.uniform(.92,1.12),limit)
        start = round(at*RATE)
        mix[start:start+len(signal)] += signal*(.82 if index+1<len(layers) else 1)
    active = np.flatnonzero(abs(mix)>.001)
    if not len(active):
        raise ValueError("silent cue "+cue)
    mix = mix[:min(len(mix),active[-1]+160)]
    # Keep quieter buffs readable but leave headroom for synchronous melee and missiles.
    gain = .38 if mark else .79 if cue.startswith(("proc:","cast:")) else .68
    mix = np.tanh(1.18*mix)*gain
    return np.rint(mix*32767).astype("<i2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lame", default=shutil.which("lame") or "lame")
    parser.add_argument("--ffmpeg", help="Use ffmpeg with libmp3lame instead of the LAME CLI")
    parser.add_argument("--december-only", action="store_true", help="Keep the shipped pre-December MP3s byte-for-byte")
    parser.add_argument("--summit-only", action="store_true", help="Rebuild only the three Summit champions")
    args = parser.parse_args()
    index, payload = {}, bytearray()
    encoder = ([args.ffmpeg, "-loglevel", "error", "-i", "pipe:0", "-c:a", "libmp3lame",
                "-b:a", "64k", "-write_xing", "0", "-id3v2_version", "0", "-f", "mp3", "pipe:1"]
               if args.ffmpeg else [args.lame, "--silent", "--noreplaygain", "-b", "64", "-", "-"])

    def append(key, encoded):
        index[key] = [len(payload), len(encoded)]
        payload.extend(encoded)

    def encode(key, samples):
        wav = io.BytesIO()
        with wave.open(wav, "wb") as w:
            w.setparams((1, 2, RATE, 0, "NONE", ""))
            w.writeframes(samples.tobytes())
        encoded = subprocess.run(encoder, input=wav.getvalue(), stdout=subprocess.PIPE, check=True).stdout
        append(key, encoded)

    legacy = read_score()
    if legacy.keys() & december_sound_106.SCORE.keys():
        raise ValueError("duplicate cue across scores")
    if args.summit_only or args.december_only:
        bank = DEST.read_bytes()
        size = int.from_bytes(bank[:4], "big")
        entries = json.loads(bank[4:4+size])
        for key in (entries if args.summit_only else legacy):
            if key.startswith('z:'):
                continue
            offset, length = entries[key]
            start = 4 + size + offset
            clip = bank[start:start+length]
            if len(clip) != length or not clip.startswith(b"\xff\xfb"):
                raise ValueError("invalid MP3 for " + key)
            append(key, clip)
    else:
        with np.load(DESIGN/"profiles.npz", allow_pickle=False) as profiles:
            for key, layers in legacy.items():
                encode(key, render(key, layers, profiles))
    for key in (() if args.summit_only else december_sound_106.SCORE):
        encode(key, december_sound_106.render(key, RATE))
    recordings = DESIGN / "recordings"
    for key in (() if args.summit_only else json.loads((recordings / "events.json").read_text("utf-8"))):
        if key in index:
            raise ValueError("duplicate sampled cue " + key)
        clip = (recordings / (key.replace(":", "_") + ".mp3")).read_bytes()
        append(key, clip)
    for key in champion_trio_sound.CUES:
        encode("z:" + key, champion_trio_sound.render(key, RATE))
    header = json.dumps(index,separators=(",",":")).encode()
    DEST.write_bytes(struct.pack(">I",len(header))+header+payload)
    print(f"{len(index)} cues, {DEST.stat().st_size} bytes")


if __name__ == "__main__":
    main()
