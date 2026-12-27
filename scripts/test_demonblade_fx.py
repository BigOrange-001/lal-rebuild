"""Run the Demonblade effect timeline (the AS core, types stripped) in Node."""
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts')]
from test_skin_revision_native_104 import balanced
from test_dragonmancer_kaisa_native import strip_as_comments

FX = ROOT / 'client/src/demonblade_tryndamere_fx.aspart'
TEXTURES = ['glow', 'ember', 'spark', 'slash', 'ring', 'sigil', 'flame', 'shard', 'smoke', 'ray', 'fiend']
KINDS = ['slash', 'cleave', 'crit', 'warcry', 'rally', 'weak', 'fury', 'aura', 'edge', 'calm', 'mend']


def translate():
    code = FX.read_text('utf-8')
    core = strip_as_comments(code[code.index('// BEGIN DEMON FX CORE 105'):code.index('// END DEMON FX CORE 105')])
    out = ['const DEMON_FX_GROUND105=.42;']
    for match in re.finditer(r'(?:private|public) static function (\w+)\((.*?)\)\s*:\s*[\w.]+\s*\{', core, re.S):
        if match[1].startswith('demonFxPaint') or match[1] in ('demonFxCrescent105', 'demonFxDraw105'):
            continue  # Painting needs flash.display; the harness renders it.
        start = match.end() - 1
        body = core[start + 1:balanced(core, start)]
        args = re.sub(r':[\w.]+', '', match[2])
        body = re.sub(r'\bvar (\w+)\s*:[\w.]+', r'var \1', body)
        out.append(f'function {match[1]}({args}){{{body}}}')
    return '\n'.join(out)


SCRIPT = '''
const assert=require('assert');
%s
const textures=new Set(%s),kinds=%s;let checked=0;
for(const kind of kinds){
 const life=demonFxLife105(kind),looping=life<0,end=looping?6:life;
 let peak=0,seen=0;
 for(let t=0;t<=end+1e-9;t+=1/60){
  const out=[];demonFxSprites105(kind,t,240,520,240,300,7,out);
  peak=Math.max(peak,out.length);seen+=out.length;
  for(const p of out){
   assert.ok(textures.has(p.k),kind+' '+p.k);
   for(const key of ['x','y','sx','sy','r','a','fy'])assert.ok(Number.isFinite(p[key]),kind+' '+key+' '+t);
   assert.ok(p.a>0&&p.a<=1,kind+' alpha '+p.a);
   assert.ok(Math.abs(p.x-240)<700&&Math.abs(p.y-420)<700,kind+' on screen');
   checked++;
  }
 }
 // A mobile-friendly budget per effect.
 assert.ok(seen>0,kind+' draws nothing');assert.ok(peak<=90,kind+' peak '+peak);
 if(!looping){const out=[];demonFxSprites105(kind,life,240,520,240,300,7,out);
  assert.ok(out.every(p=>p.a<.35),kind+' still bright at the end');}
}
// The same seed draws the same frame.
const one=[],two=[];demonFxSprites105('fury',.4,0,0,0,-200,3,one);demonFxSprites105('fury',.4,0,0,0,-200,3,two);
assert.deepEqual(one,two);
// Five pairs of additive rays unfold in sequence. Only the mask is solid art.
function rays(t){
 const out=[];demonFxSprites105('aura',t,240,520,240,520,7,out);
 return out.filter(p=>p.k==='ray');
}
assert.ok(one.some(p=>p.k==='ray'&&p.add));
assert.ok(rays(.085).length>0 && rays(.085).length<10);
for(const t of [.24,.55,1.6,3,6,20]){
 const parts=rays(t);
 assert.equal(parts.length,10);
 for(let i=0;i<10;i+=2){
  const l=parts[i], r=parts[i+1];
  assert.ok(l.sx<0&&r.sx>0&&l.add&&r.add);
  assert.equal(l.sx,-r.sx);assert.equal(l.r,-r.r);
  assert.ok(Math.abs(l.x+r.x-480)<1e-6&&l.y===r.y);
 }
}
assert.ok(rays(.24)[1].sx>1.7*rays(3)[1].sx);
assert.ok(rays(.085)[1].sx<rays(.24)[1].sx);
function mask(t){
 const out=[];demonFxSprites105('aura',t,240,520,240,520,7,out);
 return out.find(p=>p.k==='fiend');
}
for(const t of [.46,.46+2*Math.PI/3.8]){
 assert.ok(mask(t).a>.6&&mask(t).a<.8&&!mask(t).add);
 assert.ok(mask(t+Math.PI/3.8).a<.08);
 assert.ok(mask(t).y-96*mask(t).sy>=520-52);
}
console.log('Demonblade effect sprites checked: '+checked);
'''


class DemonbladeEffectTests(unittest.TestCase):
    def test_every_effect_stays_finite_bounded_and_on_screen(self):
        import json
        source = SCRIPT % (translate(), json.dumps(TEXTURES), json.dumps(KINDS))
        run = subprocess.run(['node'], input=source, text=True, encoding='utf-8', capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stdout + '\n' + run.stderr)
        print(run.stdout.strip())

    def test_painter_covers_every_texture_the_timeline_uses(self):
        code = FX.read_text('utf-8')
        used = set(re.findall(r'demonFxPut105\(out,"(\w+)"', code)) | {'ember', 'spark', 'ring', 'flame', 'smoke'}
        self.assertEqual(used, set(TEXTURES))
        for name in TEXTURES:
            self.assertIn(f'case "{name}": return [', code)
        self.assertNotIn('$assetManager', code[:code.index('// END DEMON FX CORE 105')])

    def test_rage_plays_once_and_survives_hit_bursts_until_stopped(self):
        from test_nightbringer_yasuo_effects import method
        avatar = (ROOT / 'client/src/stages/137_Avatar.as').read_text('utf-8')
        script = '''
const assert=require("node:assert/strict");
const battle={}, GameMap={currentMap:battle}, played=[], demonFxLive105=[];
const demonFxReady105=()=>true, heroSound106=key=>played.push(key);
const demonFxOrigin105=unit=>unit, demonFxLayer105={addChild(){}};
let demonFxSeed105=0;
function Sprite(obj){if(obj)return obj; this.removeFromParent=()=>{}}
function start(kind,source,target,battle){START}
function end(kind,source,battle){END}
function demonFxDrop105(index){DROP}
const actor={x:3,y:10}, other={x:5,y:12};
start("fury",actor,actor,battle);
start("aura",actor,actor,battle);
start("aura",actor,actor,battle);
assert.deepEqual(played,["demon:fury"]);
assert.ok(demonFxLive105.every(fx=>fx.follow));
const aura=demonFxLive105[1];
for(let i=0;i<30;i++)start("crit",actor,other,battle);
assert.equal(demonFxLive105.length,24);
assert.ok(demonFxLive105.includes(aura));
end("aura",actor,{});end("aura",other,battle);
assert.ok(!aura.stop);
end("aura",actor,battle);start("calm",actor,actor,battle);
assert.ok(aura.stop);
assert.equal(played.at(-1),"demon:calm");
'''
        for marker, name in [('START', 'demonFxStart105'), ('END', 'demonFxEnd105'), ('DROP', 'demonFxDrop105')]:
            script = script.replace(marker, method(avatar, name))
        run = subprocess.run(['node'], input=translate() + script, text=True, encoding='utf-8', capture_output=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_battle_teardown_releases_demonblade_effect_state(self):
        from test_vital_bar_104 import method
        layer = (ROOT / 'client/src/stages/177_GameMapLayer.as').read_text('utf-8')
        self.assertIn('Avatar.clearEffects104();\n         Avatar.demonFxClear105();\n         juggler.purge();', layer)
        clear = method('client/src/stages/137_Avatar.as', 'demonFxClear105')
        script = "const clear=" + clear + ";" + '''
const assert=require('assert');
let effect={demonFxLayer105:{removeFromParent(dispose){assert.equal(dispose,true);}},
            demonFxMap105:{},demonFxLive105:[{source:{},target:{}}]};
clear.call(effect);
assert.equal(effect.demonFxLayer105,null);
assert.equal(effect.demonFxMap105,null);
assert.deepEqual(effect.demonFxLive105,[]);
'''
        run = subprocess.run(['node'], input=script, text=True, encoding='utf-8', capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_preview_harness_takes_the_core_verbatim(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from demonblade_fx_preview import harness_source
        code = FX.read_text('utf-8')
        core = code[code.index('      // BEGIN DEMON FX CORE 105\n'):code.index('      // END DEMON FX CORE 105\n')]
        self.assertIn(core, harness_source())


if __name__ == '__main__':
    unittest.main()
