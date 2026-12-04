"""Original one-shot layers for the December skill timelines, in seconds and Hz."""
import zlib

import numpy as np


# Each layer is (voice, onset, length, starting frequency, ending frequency, gain).
# Wall and mark cues start at contact. Kassadin's orb rings at the painted impact.
SCORE = {
    "b:zed_cut": [("edge", 0, .13, 2800, 520, .8)],
    "b:zed_burst": [("edge", 0, .12, 650, 2300, .6), ("edge", .08, .18, 3100, 480, .9),
                    ("thud", .09, .32, 154, 61, .8)],
    "b:zed_smoke": [("air", 0, .28, 460, 113, .85), ("hollow", .04, .21, 320, 130, .4)],
    "b:morde_siphon": [("hollow", 0, .46, 91, 268, .7), ("air", .09, .38, 195, 501, .6)],
    "b:morde_guard": [("metal", 0, .48, 247, 237, .65), ("hollow", .045, .44, 124, 117, .45)],
    "b:morde_claim": [("metal", 0, .44, 178, 144, .62), ("hollow", .12, .42, 98, 77, .7)],
    "b:morde_rise": [("air", 0, .48, 200, 665, .54), ("hollow", .03, .59, 68, 163, .77),
                     ("metal", .26, .38, 293, 305, .42)],
    "b:kass_orb": [("hollow", 0, .32, 225, 690, .67), ("metal", .36, .27, 713, 318, .72)],
    "mark:zedMarks": [("edge", 0, .09, 1350, 920, .7)],
    "mark:mordeClaim": [("metal", 0, .16, 281, 249, .7)],
    "b:hunter_wall": [("thud", 0, .22, 186, 59, 1), ("edge", .015, .14, 2300, 840, .57)],
    "b:idol_echo": [("bell", 0, .21, 659, 659, .68), ("bell", .105, .24, 988, 988, .46)],
    "b:dj_unlock": [("bell", 0, .18, 440, 440, .60), ("bell", .08, .20, 554, 554, .65),
                    ("bell", .16, .28, 740, 740, .70)],
    "b:dj_crit": [("pluck", 0, .13, 554, 554, .8), ("pluck", .094, .18, 831, 831, .73)],
    "b:dj_dodge": [("air", 0, .19, 430, 990, .6), ("bell", .04, .16, 988, 1319, .5)],
    "b:dj_focus": [("pluck", 0, .11, 370, 370, .70), ("pluck", .065, .13, 554, 554, .66)],
    "b:dj_bless": [("bell", 0, .35, 554, 554, .58), ("bell", .09, .42, 698, 698, .58)],
    "winter:soul_cleanse": [("air", 0, .30, 270, 750, .55), ("bell", .10, .31, 587, 600, .48)],
    "mark:fiddleGhost": [("hollow", 0, .18, 143, 102, .65)],
    "b:fiddle_hex": [("hollow", 0, .37, 267, 117, .74)],
    "b:fiddle_break": [("edge", 0, .15, 1050, 293, .52), ("hollow", .065, .43, 247, 117, .7)],
    "b:fiddle_silence": [("air", 0, .19, 950, 195, .8), ("thud", .11, .15, 118, 69, .6)],
    "b:kayle_ascend": [("bell", 0, .46, 440, 440, .56), ("bell", .085, .48, 660, 660, .56),
                       ("bell", .17, .52, 880, 880, .6)],
    "winter:santa_stack": [("bell", 0, .17, 784, 784, .46), ("bell", .07, .21, 1175, 1175, .40)],
    "winter:frost_arrow": [("air", 0, .22, 1050, 1920, .64), ("bell", .04, .17, 1420, 1120, .40)],
    "winter:dagger": [("edge", 0, .09, 2320, 790, .72), ("metal", .025, .09, 988, 620, .33)],
    "winter:void_bolt": [("hollow", 0, .20, 294, 620, .65), ("air", .07, .14, 603, 1040, .48)],
    "empyrean:draw": [("air", 0, .42, 185, 840, .52), ("bell", .12, .33, 493, 987, .36)],
    "empyrean:pierce": [("edge", 0, .10, 2340, 740, .72), ("air", .035, .29, 1500, 290, .58)],
    "empyrean:chain": [("metal", 0, .14, 1245, 660, .55), ("metal", .08, .13, 1568, 784, .46),
                       ("hollow", .18, .21, 370, 165, .58)],
    "empyrean:burst": [("bell", 0, .19, 1568, 1175, .42), ("edge", .032, .14, 1175, 392, .55)],
    "winter:siphon_open": [("air", 0, .43, 118, 421, .7), ("hollow", .045, .42, 92, 158, .7)],
}


def render(cue, rate):
    layers = SCORE[cue]
    end = max(at + length for _, at, length, *_ in layers)
    mix = np.zeros(round(end * rate) + 2)
    rng = np.random.default_rng(zlib.crc32(cue.encode()))
    for voice, at, length, low, high, gain in layers:
        t = np.arange(round(length * rate)) / rate
        progress = t / length
        phase = np.cumsum(low * (high / low) ** progress) * (2 * np.pi / rate)
        if voice in ("air", "edge"):
            noise = rng.standard_normal(len(t))
            # A narrow, moving noise band follows the gesture.
            bandwidth = 170 if voice == "air" else 1150
            kernel = np.exp(-np.arange(int(rate / bandwidth * 4)) * bandwidth / rate)
            grain = np.convolve(noise, kernel / np.sqrt(sum(kernel**2)), mode="same")
            wave = grain * np.sin(phase)
        elif voice == "metal":
            wave = np.sin(phase) + .53*np.sin(2.72*phase) + .31*np.sin(4.13*phase)
        elif voice == "hollow":
            wave = np.sin(phase + .95*np.sin(phase*1.52)) * (.8 + .2*np.sin(2*np.pi*11*t))
        elif voice == "bell":
            wave = np.sin(phase) + .29*np.exp(-7*progress)*np.sin(3.06*phase)
        elif voice == "pluck":
            wave = np.sin(phase) + .5*np.sin(2*phase) + .23*np.sin(3*phase)
        else:
            wave = np.sin(phase) + .26*np.exp(-12*progress)*np.sin(3*phase)
        attack = .050 if voice in ("air", "hollow") else .005
        envelope = np.minimum(t / attack, 1) * np.exp(-3*progress) * np.minimum((length-t)/.025, 1)
        start = round(at * rate)
        mix[start:start+len(t)] += wave * gain * envelope
    level = .35 if cue.startswith("mark:") else .68
    return np.rint(32767 * level * np.tanh(1.6 * mix)).astype("<i2")
