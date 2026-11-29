"""Champion Camille's code-painted effects (group M): run the AS timelines (types stripped)
in Node, keep a light budget so nothing floods the screen, and check the client wiring.

run_timelines() is shared with scripts/test_big_fish_fx_106.py."""
from pathlib import Path
import json
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts')]
from test_skin_revision_native_104 import balanced  # noqa: E402
from test_dragonmancer_kaisa_native import strip_as_comments  # noqa: E402

FX = ROOT / 'client/src/champion_camille_fx_106.aspart'
CORE = ROOT / 'client/src/hero_fx_core_106.aspart'
AVATAR = ROOT / 'client/src/stages/137_Avatar.as'
FUNCTION = re.compile(r'(?:private|public) static function (\w+)\((.*?)\)\s*:\s*[\w.]+\s*\{', re.S)
KINDS = ['kick', 'trophy', 'hook', 'engage', 'precise', 'wild', 'smite', 'fmvp', 'rain', 'bathe']
SOLID = ['cup', 'gem', 'hook', 'cable', 'confetti', 'leaf']
# How much of each additive texture's box is actually lit (glow and rings are mostly empty).
COVERAGE = dict(glow=.2, dot=.3, spark=.25, streak=.55, ring=.1, crescent=.3, ribbon=.12, bolt=.2, crest=.15)
LANDS = '''
for(const [sx,sy,tx,ty] of scenes){
 if(Math.hypot(tx-sx,ty-sy)<50)continue;
 const end=[];heroFxSpritesM106('hook',HFX_M_HIT106-1e-6,sx,sy,tx,ty,3,end);
 const claw=end.find(s=>s.k==='hook');assert.ok(claw&&Math.hypot(claw.x-tx,claw.y-(ty-6))<2,'hook bites on the hit');
}
'''


def functions(code, skip=()):
    out = []
    for match in FUNCTION.finditer(code):
        if match[1] in skip:
            continue
        start = match.end() - 1
        body = code[start + 1:balanced(code, start)]
        args = re.sub(r':[\w.*]+', '', match[2])
        body = re.sub(r'\bvar (\w+)\s*:[\w.*]+', r'var \1', body)
        out.append(f'function {match[1]}({args}){{{body}}}')
    return out


def translate(fx_path, letter):
    fx = strip_as_comments(fx_path.read_text('utf-8'))
    core = strip_as_comments(CORE.read_text('utf-8'))
    pure = fx[fx.index(f'private static const HFX_{letter}_HIT106'):fx.index(f'private static const HFX_{letter}_FAST106')]
    out = ['const int=v=>v|0;', 'const uint=v=>v>>>0;']
    out += [f'const {name}={value};' for name, value in
            re.findall(rf'private static const (HFX_{letter}_\w+106):(?:Number|uint|int) = ([^;]+);', pure)]
    out += functions(core[core.index('public static function hfxRand106'):])
    out += functions(pure, skip=(f'heroFxPaint{letter}106',))
    return '\n'.join(out)


SCRIPT = '''
const assert=require('assert');
%(code)s
const L='%(letter)s';
const life=eval('heroFxLife'+L+'106'),sprites=eval('heroFxSprites'+L+'106'),size=eval('hfx'+L+'Size106');
const kinds=%(kinds)s;
const solid=new Set(%(solid)s);
// Additive light in "card areas" (a 90x90 unit card): sum of alpha x painted area x coverage.
const coverage=%(coverage)s;
const CARD=90*90;
function light(out){let sum=0;for(const s of out){if(!s.add)continue;const [w,h]=size(s.k);
 sum+=s.a*Math.abs(s.sx*w)*Math.abs(s.sy*h*s.fy)*coverage[s.k]/CARD;}return sum;}
const scenes=[[240,600,240,300],[100,600,380,200],[240,300,240,600],[300,520,120,360],[240,400,240,400]];
const report={};let checked=0;
for(const kind of kinds){
 const T=life(kind);assert.ok(T>0&&T<=1.5,kind+' life '+T);
 let peak=0,bright=0,maxCount=0;
 for(const [sx,sy,tx,ty] of scenes)for(let seed=1;seed<=4;seed++){
  let over=0;
  for(let t=0;t<=T+1e-9;t+=1/60){
   const out=[];sprites(kind,t,sx,sy,tx,ty,seed,out);
   maxCount=Math.max(maxCount,out.length);
   for(const s of out){
    assert.ok(size(s.k),kind+' texture '+s.k);
    assert.equal(s.add,!solid.has(s.k),kind+' '+s.k+' blend');
    assert.ok(solid.has(s.k)||coverage[s.k]!==undefined,kind+' coverage '+s.k);
    for(const key of ['x','y','sx','sy','r','a','fy'])assert.ok(Number.isFinite(s[key]),kind+' '+key+' '+t);
    assert.ok(Number.isFinite(s.c)&&s.c>=0&&s.c<=0xFFFFFF,kind+' tint '+s.c);
    assert.ok(s.a>0&&s.a<=1,kind+' alpha '+s.a);
    assert.ok(Math.abs(s.x-(sx+tx)/2)<420&&Math.abs(s.y-(sy+ty)/2)<520,kind+' stays near the fight '+s.k);
    checked++;
   }
   const l=light(out);peak=Math.max(peak,l);if(l>.8)over+=1/60;
  }
  bright=Math.max(bright,over);
 }
 report[kind]=[+peak.toFixed(2),+bright.toFixed(2),maxCount];
 assert.ok(maxCount<=72,kind+' sprite budget '+maxCount);
 // No light pollution: the additive light never exceeds ~1.6 cards and stays above 0.8 card for at most 0.3 s.
 assert.ok(peak<=1.6,kind+' peak light '+peak);
 assert.ok(bright<=.3,kind+' bright for '+bright+' s');
}
%(extra)s
const none=[];sprites('other',0,0,0,0,0,1,none);assert.equal(none.length,0);
assert.equal(life('other'),0);
console.log('group '+L+' sprites checked',checked,JSON.stringify(report));
'''


def run_timelines(test, fx_path, letter, kinds, solid, coverage, extra=''):
    script = SCRIPT % dict(code=translate(fx_path, letter), letter=letter, kinds=json.dumps(kinds),
                           solid=json.dumps(solid), coverage=json.dumps(coverage), extra=extra)
    result = subprocess.run(['node'], input=script, text=True, encoding='utf-8', capture_output=True, cwd=ROOT)
    test.assertEqual(result.returncode, 0, result.stdout + '\n' + result.stderr)
    print(result.stdout.strip())


def assert_synced(test, fx_path, begin):
    avatar = AVATAR.read_text('utf-8')
    fx = fx_path.read_text('utf-8')
    test.assertIn(fx[fx.index(begin):], avatar)
    core = CORE.read_text('utf-8')
    test.assertIn(core, avatar)
    # W, then M, F and T claim before the older groups (whose fallbacks would take their hits).
    test.assertIn('if(heroFxClaimW106(event,kind,target,extra)) return true;\n'
                  '         if(heroFxClaimM106(event,kind,target,extra)) return true;\n'
                  '         if(heroFxClaimF106(event,kind,target,extra)) return true;\n'
                  '         if(heroFxClaimT106(event,kind,target,extra)) return true;\n'
                  '         if(heroFxClaimA106(', core)


class ChampionCamilleFxTimelineTests(unittest.TestCase):
    def test_timelines_run_in_node(self):
        run_timelines(self, FX, 'M', KINDS, SOLID, COVERAGE, LANDS)


class ChampionCamilleFxWiringTests(unittest.TestCase):
    def setUp(self):
        self.avatar = AVATAR.read_text('utf-8')
        self.fx = FX.read_text('utf-8')
        start = self.avatar.index('      private function camilleAction(')
        self.kit = self.avatar[start:self.avatar.index('      private static var champKaisaShareDepth106', start)]

    def test_block_synced_into_avatar(self):
        assert_synced(self, FX, '      // BEGIN CHAMPION CAMILLE FX 106')

    def test_every_kit_pulse_and_hit_is_claimed(self):
        pulses = set(re.findall(r'fxPulse104\("(champ_camille_\w+)"', self.kit))
        self.assertEqual(pulses, {'champ_camille_trophy', 'champ_camille_hook', 'champ_camille_wild', 'champ_camille_smite',
                                  'champ_camille_fmvp', 'champ_camille_rain', 'champ_camille_bathe'})
        claim = self.fx[self.fx.index('private function heroFxClaimM106('):self.fx.index('private function hfxMIs106(')]
        for name in pulses:
            self.assertIn(f'case "{name}":', claim)
        hits = set(re.findall(r'"(FX_CHAMP_CAMILLE_\w+)"', self.kit))
        self.assertEqual(hits, {'FX_CHAMP_CAMILLE_ENGAGE', 'FX_CHAMP_CAMILLE_TRUE'})
        for name in hits:
            self.assertIn(f'kind=="{name}"', claim)
        # Every engage hit carries a drawn look; nothing is left on the empty effect name or the borrowed purify.
        self.assertNotIn('kind,"")', self.kit)
        self.assertNotIn('FX_S9150_PURIFY', self.kit)
        self.assertIn('kind=="E_008" && hfxMIs106()', claim)
        self.assertIn('=="A_1805";', self.fx)


if __name__ == '__main__':
    unittest.main()
