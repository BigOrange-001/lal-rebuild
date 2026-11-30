"""Render the local hero Foley bank with NumPy and LAME. Keys are visual timeline names."""
import argparse
import io
import json
import re
import shutil
import struct
import subprocess
import wave
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "client/src"
RATE = 32000
TAU = 2 * np.pi

# Each instrument has its own modal resonances, unpitched band, damping, and noise mix.
# Inharmonic modes give metal/stone a struck body; close tuned partials give buffs a voice.
VOICES = {
    "steel": (435, (1, 2.74, 4.16), 3100, .16, .48),
    "ice": (875, (1, 1.51, 2.81, 4.12), 4900, .23, .32),
    "brass": (236, (1, 2.03, 3, 4.08), 1400, .24, .28),
    "clock": (720, (1, 2.63, 4.2), 2900, .065, .32),
    "water": (335, (1, 1.96, 3), 1250, .10, .58),
    "venom": (288, (1, 1.09, 2.78), 3600, .12, .63),
    "stone": (133, (1, 1.44, 2.63), 760, .12, .68),
    "sand": (254, (1, 2.27, 3.71), 2350, .09, .78),
    "void": (176, (1, 1.057, 1.498, 3.02), 1020, .28, .27),
    "plasma": (448, (1, 1.49, 2.01), 2650, .13, .32),
    "harp": (523, (1, 2, 3, 5), 2180, .36, .07),
    "choir": (352, (1, 1.501, 2.006, 3), 1700, .30, .10),
    "wind": (330, (1, 1.99), 1900, .16, .80),
    "wood": (286, (1, 2.81, 4.9), 1300, .08, .33),
    "drum": (148, (1, 1.59, 2.14), 800, .14, .43),
    "fire": (182, (1, 1.4, 2.09), 2200, .13, .75),
    "shadow": (202, (1, 1.07, 2.49), 1550, .22, .47),
    "disco": (370, (1, 2, 3, 4), 2500, .15, .10),
    "rifle": (162, (1, 2.72, 4.1), 2800, .06, .80),
    "beast": (123, (1, 1.51, 2, 3.09), 750, .23, .47),
}
# Prefixes within each group refer to heroes, including their summons.
PALETTES = {
    "a": "sona:harp judge:wood verdict:brass zed:steel shadow:shadow teemo:wood egg:wood blitz:plasma ez:drum karma:choir",
    "b": "tahm:water malz:void void:venom lee:drum ryze:void cait:rifle vayne:steel fb:choir",
    "c": "v:shadow w:water g:venom t:plasma m:wood k:void y:wind z:wood e:disco",
    "d": "g:brass a:harp r:steel n:ice f:shadow e:drum k:clock",
    "e": "a:plasma s:shadow k:choir g:rifle",
    "t": "trynd:steel renekton:sand aatrox:shadow illaoi:water jayce:plasma sejuani:ice amumu:void malphite:stone alistar:beast gragas:wood zac:water nunu:ice rammus:stone poppy:brass",
}
GROUP_VOICE = dict(k="plasma", m="steel", f="water", w="ice", demon="shadow", night="wind")
ATLAS = dict(zip("1201 1203 1204 1206 1207 1209 1210 1211 1213 1214 1215 1216 1218 1219 1221 1228 1227 1140".split(),
                 "brass void plasma steel harp wood steel rifle drum wood drum ice shadow wind drum harp water clock".split()))
# Named mark and legacy atlas voices, including keys that share a sprite.
MARKS = {
    "clock": "time_rings time record phase k_phase k_record k_res",
    "choir": "guard cleanse rebirth growth aura_guard k_guard k_ascend zone channel summon",
    "steel": "exposed shadow rings y_wind r_awake r_dance moon awake dance counter",
    "wood": "egg egg_ready bomb s_zongzi s_mush trap",
    "drum": "ball shot sonic e_command e_bear e_summon bear command hammer",
    "wind": "airborne windmark y_guard y_mark y_air windGuard night_wave night_slash night_finish",
    "shadow": "contract crows f_crows s_vayne sap grey",
    "void": "s_kass", "venom": "s_snake infection root ftaTentacle", "ice": "cold n_core n_frost n_cold frost",
    "harp": "aura_heal charmed a_charm", "brass": "g_guard ward",
    "plasma": "beacon share a_stand a_charge charge plasma1 plasma2 plasma3 plasma4",
    "rifle": "wanted g_grit hunt",
}
MARK_VOICE = {name: voice for voice, names in MARKS.items() for name in names.split()}
# Signature moments. Offsets are seconds from the visible effect's start.
# Entries are (time, voice, pitch multiplier, level); these replace the generic articulation.
SCORES = {
    "t:master_spear": [(0,"wind",1.5,.62),(.40,"wood",1.8,1),(.413,"steel",1.3,.45)],
    "t:master_shark": [(0,"water",.7,.8),(.10,"stone",.75,.9),(.22,"beast",.84,1),(.28,"wood",1.7,.63),(.39,"water",1.65,.48),(.48,"water",2,.3)],
    "t:master_sand": [(0,"sand",.75,.65),(.07,"sand",1,.7),(.16,"sand",1.38,.8),(.26,"brass",1.2,.75)],
    "t:master_wall": [(i*.047,"brass",.88+i*.07,.7) for i in range(5)]+[(.34,"stone",.78,.9)],
    "t:master_clock": [(0,"clock",1,.85),(.15,"clock",1.32,.8),(.26,"clock",1.52,.7),(.33,"clock",1.8,.6),(.42,"void",1.8,.65)],
    "t:master_cage": [(i*.045,"void",1.6-i*.12,.6) for i in range(6)]+[(.31,"steel",.72,.9)],
    "t:master_sanctuary": [(0,"choir",1,.7),(.10,"harp",1.5,.65),(.24,"choir",2,.5),(.42,"harp",2.5,.35)],
    "k:rain": [(0,"plasma",1.55,.72),(.034,"wind",1.5,.3),(.34,"water",1.8,.76),(.352,"plasma",.83,.82)],
    "b:cait_snipe": [(0,"clock",1.6,.35),(.20,"clock",1.9,.35),(.43,"plasma",2.2,.35),(.62,"rifle",.88,1),(.635,"drum",.7,.9),(.73,"steel",2,.32)],
    "b:lee_kick": [(0,"fire",1.2,.4),(.10,"wind",1.1,.7),(.24,"drum",.76,1),(.25,"beast",.9,.64),(.31,"wind",.86,.5)],
    "b:tahm_gold": [(0,"water",.74,.7),(.13,"brass",2,.65),(.20,"brass",2.5,.55),(.29,"brass",3,.43)],
    "d:fswarm": [(0,"wind",.7,.62),(.09,"beast",2.6,.65),(.17,"shadow",.73,.84),(.23,"beast",2.1,.6),(.37,"wind",1.4,.52)],
    "d:ecracker": [(0,"fire",1.7,.6),(.07,"wood",2,.8),(.16,"fire",1.3,.7),(.23,"drum",1.15,.82)],
    "d:nshatter": [(0,"ice",.85,.75),(.06,"ice",1.9,.75),(.087,"ice",2.5,.64),(.128,"ice",3,.5),(.21,"wind",1.5,.35)],
    "e:sbox": [(0,"wood",1.2,.78),(.086,"clock",.9,.58),(.205,"shadow",2,.68),(.27,"wood",1.8,.73)],
    "e:gshell": [(0,"steel",1.6,.55),(.084,"rifle",.77,1),(.092,"drum",.76,.9),(.28,"brass",2.9,.42)],
    "a:ezJuggle": [(0,"drum",1.58,.7),(.18,"drum",1.75,.62),(.32,"drum",1.95,.57)],
    "a:blitzGrab": [(0,"brass",1.4,.57),(.043,"steel",2,.62),(.135,"clock",1.42,.5),(.23,"steel",.83,.8)],
    "m:fmvp": [(0,"brass",1,.76),(.10,"brass",1.25,.68),(.20,"brass",1.5,.65),(.32,"ice",1.5,.46),(.43,"harp",2,.43)],
    "w:lance": [(0,"ice",.88,.58),(.08,"wind",1.6,.65),(.25,"steel",1.5,.9),(.265,"ice",1.7,.75),(.31,"ice",2.55,.5)],
    "t:gragas_cask": [(0,"wood",.75,.8),(.08,"water",.92,.53),(.25,"drum",.8,.95),(.26,"wood",1.4,.79),(.32,"water",1.7,.56)],
    "t:zac_bounce": [(0,"water",.63,.69),(.11,"water",1.7,.77),(.28,"drum",1.3,.65),(.31,"water",1.91,.6)],
    "t:nunu_zero": [(0,"wind",.68,.68),(.13,"ice",.75,.56),(.22,"ice",1.19,.65),(.34,"drum",.7,.94),(.36,"ice",1.67,.8)],
    "t:jayce_shock": [(0,"plasma",1.4,.62),(.08,"plasma",2,.52),(.25,"rifle",.9,.9),(.263,"plasma",.76,.83)],
    "demon:slash": [(0,"fire",1.4,.55),(.065,"wind",.9,.63),(.18,"steel",.95,.94),(.23,"fire",.74,.64)],
    "demon:warcry": [(0,"beast",.8,.84),(.09,"fire",.8,.59),(.21,"shadow",.77,.89),(.28,"beast",1.5,.5)],
    "night:whirl": [(0,"wind",.75,.6),(.075,"wind",1.16,.8),(.16,"shadow",1.1,.57),(.27,"wind",1.5,.66)],
    "a:sonaEncore": [(0,"harp",1,.8),(.09,"harp",1.25,.8),(.18,"harp",1.5,.8),(.33,"harp",2,.68)],
    "d:kchrono": [(0,"clock",1.6,.62),(.09,"clock",1.34,.69),(.21,"clock",1,.75),(.38,"void",1.5,.8)],
    "f:feast": [(0,"wood",1.25,.6),(.06,"brass",2.1,.42),(.12,"wind",1.28,.32),(.24,"harp",1.5,.58),(.38,"water",1.55,.5)],
    "m:hook": [(0,"steel",1.8,.67),(.075,"wind",1.35,.54),(.25,"steel",.84,.95),(.28,"brass",1.3,.49)],
}


def function_body(source, name):
    return re.search(r"function " + name + r"\(.*?\n      }", source, re.S)[0]


def cues():
    for path in sorted(SRC.glob("*.aspart")):
        source = path.read_text("utf8")
        for group in re.findall(r"function heroFxLife([A-Z])106\(", source):
            for name in dict.fromkeys(re.findall(r'"(\w+)"', function_body(source, f"heroFxLife{group}106"))):
                yield group.lower(), name
    for name in "aura edge slash cleave crit warcry rally weak fury calm mend".split():
        yield "demon", name
    for name in ("night", "whirl"):
        yield "night", name
    for name in MARK_VOICE:
        yield "mark", name
    atlas = function_body((SRC / "native_effect_profiles_104.aspart").read_text("utf8"), "fxProfile104")
    for name in re.findall(r'case "(\w+)"', atlas):
        yield "atlas", name


def voice_for(group, name):
    if group in GROUP_VOICE:
        return GROUP_VOICE[group]
    if group == "mark":
        return MARK_VOICE[name]
    if group == "atlas":
        return ATLAS.get(name.split("_")[0]) or MARK_VOICE[name]
    for pair in PALETTES[group].split():
        prefix, voice = pair.split(":")
        if name.startswith(prefix):
            return voice
    raise ValueError((group, name))


def articulation(group, name, voice):
    n = name.lower()
    if group == "mark":
        return [(0, voice, 1.4, .65)]
    if re.search("heal|mend|guard|shield|bless|ward|bathe|aegis|calm|pur|share|feed|heart|rally", n):
        return [(0,voice,.95,.65),(.095,"harp",1.25,.5),(.20,voice,1.5,.48)]
    if re.search("ult|storm|nova|quake|final|worldie|verdict|apex|fmvp|dominus|zero|feast|swarm|king|roar|fury|super|flood|reborn", n):
        return [(0,voice,.74,.65),(.075,voice,1,.58),(.17,voice,1.5,.53),(.25,"drum",.81,.92),(.26,voice,.9,1),(.39,voice,1.5,.46)]
    if re.search("dash|phase|fade|walk|wings|tumble|wind|blink|whirl|spin|night|sweep", n):
        return [(0,"wind",.8,.62),(.06,voice,1.4,.72),(.16,voice,.9,.53)]
    if re.search("bolt|shot|dart|spit|throw|lance|kick|slam|shard|precise|slash|basic|splash|impale|spout|drizzle|spray|crash|bubble|engage", n):
        contact = .25 if group in ("f","m","w","t") else .17
        return [(0,voice,1.45,.69),(.025,"wind",1.3,.29),(contact,voice,.91,.92),(contact+.015,"drum",1.5,.32)]
    if re.search("cast|summon|dance|encore|stage|solo|juggle|groove|star|parade", n):
        return [(0,voice,1,.78),(.09,voice,1.25,.63),(.20,voice,1.5,.71),(.34,voice,2,.45)]
    return [(0,voice,1.16,.75),(.065,voice,.92,.5),(.15,voice,1.5,.37)]


def render(group, name):
    key = group + ":" + name
    rng = np.random.default_rng(zlib.crc32(key.encode()))
    score = SCORES.get(key) or articulation(group, name, voice_for(group, name))
    tuning = 2 ** (rng.choice([-3,-2,0,2,4]) / 12)
    mix = np.zeros(int((score[-1][0]+2.0)*RATE))
    for at, voice, pitch, level in score:
        root, modes, band, decay, hiss = VOICES[voice]
        t = np.arange(int(decay*5*RATE))/RATE
        freq = root*pitch*tuning
        bend = {"water": .95, "disco": .34, "plasma": -.42, "wind": -.32, "drum": .58, "beast": .35}.get(voice,.025)
        phase = TAU*freq*(t+bend*.045*(1-np.exp(-t/.045)))
        if voice in ("void","beast","venom","plasma"):
            phase += (.8 if voice=="beast" else .45)*np.sin(TAU*freq*.49*t)*np.exp(-t/.14)
        modes_mix = sum(np.sin(phase*r)*np.exp(-t*(1+i*.55)/decay)/(1+i*.65) for i,r in enumerate(modes))
        # Filter noise in frequency space so each material has its own transient band.
        bins = np.fft.rfftfreq(len(t),1/RATE)
        centre = band * pitch**.45
        filt = np.exp(-.5*((bins-centre)/(.56*centre))**2)*np.minimum(1,bins/125)
        noise = np.fft.irfft(np.fft.rfft(rng.normal(size=len(t)))*filt,n=len(t))
        noise /= max(.01,np.std(noise))
        if voice in ("sand","fire","stone","water"):
            noise *= .55+.45*np.sin(TAU*(31*t+60*t*t))**4
        attack = .035 if voice in ("choir","wind","void") else .002
        sig = (1-np.exp(-t/attack))*((1-hiss)*modes_mix+hiss*noise*.65*np.exp(-t/(decay*.65)))
        sig[-min(len(sig),320):] *= np.linspace(1,0,min(len(sig),320))
        if key in ("t:master_clock", "d:kchrono", "d:kback", "d:kfade") and voice in ("clock","void"):
            # Reverse the resonant decay into the tick for the rewind motif.
            swell = sig[:min(len(sig),int(.12*RATE))][::-1].copy()
            swell *= np.sin(np.linspace(0,np.pi,len(swell)))
            sig[:len(swell)] += .85*swell
        start = round(at*RATE)
        mix[start:start+len(t)] += level*sig
    # Early reflections give depth while keeping the direct attack intact on a mono phone.
    for ms, gain in ((31,.11),(57,.062)):
        delay = RATE*ms//1000
        mix[delay:] += mix[:-delay].copy()*gain
    audible = np.flatnonzero(np.abs(mix) > .001)
    mix = mix[:min(len(mix),audible[-1]+321)]
    mix[-320:] *= np.linspace(1,0,320)
    # Leave mix headroom and avoid normalising quiet mark ticks up to finisher level.
    gain = .30 if group=="mark" else .76 if len(score)>=5 else .57
    mix = np.tanh(mix*1.45)*gain
    return (mix*32767).astype("<i2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lame", default=shutil.which("lame") or "lame")
    args = parser.parse_args()
    index, payload = {}, bytearray()
    for group,name in cues():
        key = group+":"+name
        samples = render(group,name)
        wav = io.BytesIO()
        with wave.open(wav,"wb") as w:
            w.setparams((1,2,RATE,0,"NONE",""))
            w.writeframes(samples.tobytes())
        encoded = subprocess.run([args.lame,"--silent","--noreplaygain","-b","64","-","-"],input=wav.getvalue(),stdout=subprocess.PIPE,check=True).stdout
        index[key] = [len(payload),len(encoded)]
        payload.extend(encoded)
    header = json.dumps(index,separators=(",",":")).encode()
    dest = ROOT / "client/resources/app/assets/audio/hero_fx106.bank"
    dest.write_bytes(struct.pack(">I",len(header))+header+payload)
    print(f"{len(index)} cues, {dest.stat().st_size} bytes")


if __name__ == "__main__":
    main()
