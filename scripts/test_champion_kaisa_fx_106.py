"""Champion Kai'Sa's code-painted effects (group W): run the AS timelines (types stripped)
in Node, keep a light budget so nothing floods the screen, and check the client wiring."""
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts')]
from test_skin_revision_native_104 import balanced  # noqa: E402
from test_dragonmancer_kaisa_native import strip_as_comments  # noqa: E402

FX = ROOT / 'client/src/champion_kaisa_fx_106.aspart'
CORE = ROOT / 'client/src/hero_fx_core_106.aspart'
AVATAR = ROOT / 'client/src/stages/137_Avatar.as'
FUNCTION = re.compile(r'(?:private|public) static function (\w+)\((.*?)\)\s*:\s*[\w.]+\s*\{', re.S)
KINDS = ['bolt', 'lance', 'slash', 'wrap', 'ward', 'wardb', 'aegis', 'edge', 'wings', 'wingsb', 'apex', 'impale',
         'burst', 'burstb', 'mend', 'escort', 'share']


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


def translate():
    fx = strip_as_comments(FX.read_text('utf-8'))
    core = strip_as_comments(CORE.read_text('utf-8'))
    pure = fx[fx.index('private static const HFX_W_HIT106'):fx.index('private static const HFX_W_FAST106')]
    out = ['const int=v=>v|0;', 'const uint=v=>v>>>0;']
    out += [f'const {name}={value};' for name, value in
            re.findall(r'private static const (HFX_W_\w+106):(?:Number|uint|int) = ([^;]+);', pure)]
    out += functions(core[core.index('public static function hfxRand106'):])
    out += functions(pure, skip=('heroFxPaintW106',))
    return '\n'.join(out)


SCRIPT = '''
const assert=require('assert');
%s
const kinds=%s;
const solid=new Set(['lance','dart','feather','wing']);
// Additive light in "card areas" (a 90x90 unit card): sum of alpha x painted area x coverage.
// Coverage is how much of each texture's box is actually lit (glow and rings are mostly empty).
const coverage={glow:.2,dot:.3,spark:.25,streak:.55,plume:.45,panel:.08,hex:.22,shard:.45,crescent:.3,ring:.1,swirl:.12};
const CARD=90*90;
function light(out){let sum=0;for(const s of out){if(!s.add)continue;const [w,h]=hfxWSize106(s.k);
 sum+=s.a*Math.abs(s.sx*w)*Math.abs(s.sy*h*s.fy)*coverage[s.k]/CARD;}return sum;}
const scenes=[[240,600,240,300],[100,600,380,200],[240,300,240,600],[300,520,120,360],[240,400,240,400]];
const report={};let checked=0;
for(const kind of kinds){
 const life=heroFxLifeW106(kind);assert.ok(life>0&&life<=1.5,kind+' life '+life);
 let peak=0,bright=0,maxCount=0;
 for(const [sx,sy,tx,ty] of scenes)for(let seed=1;seed<=4;seed++){
  let over=0;
  for(let t=0;t<=life+1e-9;t+=1/60){
   const out=[];heroFxSpritesW106(kind,t,sx,sy,tx,ty,seed,out);
   maxCount=Math.max(maxCount,out.length);
   for(const s of out){
    assert.ok(hfxWSize106(s.k),kind+' texture '+s.k);
    assert.equal(s.add,!solid.has(s.k),kind+' '+s.k+' blend');
    for(const key of ['x','y','sx','sy','r','a','fy'])assert.ok(Number.isFinite(s[key]),kind+' '+key+' '+t);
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
// Projectiles reach their target exactly when the claimed hit lands.
for(const [sx,sy,tx,ty] of scenes){
 if(Math.hypot(tx-sx,ty-sy)<50)continue;
 const end=[];heroFxSpritesW106('bolt',HFX_W_HIT106-1e-6,sx,sy,tx,ty,3,end);
 const dart=end.find(s=>s.k==='dart');assert.ok(dart&&Math.hypot(dart.x-tx,dart.y-(ty-8))<2,'dart lands');
 const lend=[];heroFxSpritesW106('lance',HFX_W_HIT106-1e-6,sx,sy,tx,ty,3,lend);
 const lance=lend.find(s=>s.k==='lance');assert.ok(lance&&Math.hypot(lance.x-tx,lance.y-(ty-8))<3,'lance lands');
 const fall=[];heroFxSpritesW106('impale',HFX_W_HIT106-1e-6,sx,sy,tx,ty,3,fall);
 const shard=fall.find(s=>s.k==='shard');assert.ok(Math.abs(shard.y-(ty-6))<2,'impale lands');
}
// Persistent states stay quiet: additive parts under .6 alpha, wings mirrored.
for(let t=0;t<6;t+=.05)for(const seed of [1,5,9]){
 for(let i=0;i<2;i++){const p=hfxWPose106('beacon',i,t,seed);assert.ok(p[7]&&p[5]<=.6&&p[5]>0,'beacon '+p);}
 for(let i=0;i<4;i++){const p=hfxWPose106('share',i,t,seed);assert.ok(p[5]<=.6&&p[5]>0,'share '+p);}
 assert.equal(Math.sign(hfxWPose106('share',0,t,seed)[2]),-Math.sign(hfxWPose106('share',1,t,seed)[2]));
}
assert.equal(hfxWPose106('other',0,0,1),null);
const none=[];heroFxSpritesW106('other',0,0,0,0,0,1,none);assert.equal(none.length,0);
assert.equal(heroFxLifeW106('other'),0);
console.log('champion kaisa sprites checked',checked,JSON.stringify(report));
'''


class ChampionKaisaFxTimelineTests(unittest.TestCase):
    def test_timelines_run_in_node(self):
        result = subprocess.run(['node'], input=SCRIPT % (translate(), KINDS), text=True, encoding='utf-8',
                                capture_output=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + '\n' + result.stderr)
        print(result.stdout.strip())


class ChampionKaisaFxWiringTests(unittest.TestCase):
    def setUp(self):
        self.avatar = AVATAR.read_text('utf-8')
        self.fx = FX.read_text('utf-8')

    def test_block_synced_into_avatar(self):
        block = self.fx[self.fx.index('      // BEGIN CHAMPION KAISA FX 106'):]
        self.assertIn(block, self.avatar)
        core = CORE.read_text('utf-8')
        self.assertIn(core, self.avatar)
        # Group W claims and draws state rows first: group A would otherwise take the beacon's "exposed" row.
        self.assertIn('if(!kind) return false;\n         if(heroFxClaimW106(event,kind,target,extra)) return true;', core)
        self.assertIn('var ids:Array=heroFxStateW106(row);\n         if(!ids) ids=heroFxStateA106(row);', core)
        self.assertIn('return heroFxAnimateW106(art,row,index,fxTime104,seed) || heroFxAnimateA106(', core)

    def test_every_kit_pulse_and_hit_is_claimed(self):
        start = self.avatar.index('private function champKaisaAction(')
        kit = self.avatar[start:self.avatar.index('public function abilityCanCast(', start)]
        pulses = set(re.findall(r'fxPulse104\((?:isGuard \? )?"(champ_kaisa_\w+)"(?: : "(champ_kaisa_\w+)")?', kit))
        names = {name for pair in pulses for name in pair if name}
        self.assertEqual(names, {'champ_kaisa_wings', 'champ_kaisa_share', 'champ_kaisa_detonate', 'champ_kaisa_mend',
                                 'champ_kaisa_escort', 'champ_kaisa_seek', 'champ_kaisa_apex', 'champ_kaisa_ward',
                                 'champ_kaisa_aegis', 'champ_kaisa_edge'})
        claim = self.fx[self.fx.index('private function heroFxClaimW106('):self.fx.index('private function hfxWIs106(')]
        for name in names:
            self.assertIn(f'case "{name}":', claim)
        self.assertNotIn('fxPulse104("guard"', kit)
        hits = set(re.findall(r'abilityHit\([^;]*?"(FX_CHAMP_KAISA_\w+)"\)', kit))
        self.assertEqual(hits, {'FX_CHAMP_KAISA_SEEK', 'FX_CHAMP_KAISA_LANCE', 'FX_CHAMP_KAISA_APEX'})
        for name in hits:
            self.assertIn(f'kind=="{name}"', claim)
        # Her plain basic attack (E_008, from the panel template) is hers alone.
        self.assertIn('kind=="E_008" && hfxWIs106()', claim)
        # The atlas placeholders are gone; every visual is the drawn one.
        self.assertNotIn('case "champ_kaisa_lance": return [', self.avatar)
        self.assertNotIn('case "champ_kaisa_apex": return [', self.avatar)


if __name__ == '__main__':
    unittest.main()
