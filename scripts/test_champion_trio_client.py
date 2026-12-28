"""Run the three champions' own AS timelines and lane selection code without a game session."""
import json
import subprocess
import unittest
from pathlib import Path
from champion_trio_sound import CUES
from test_champion_kaisa_fx_106 import functions
from test_dragonmancer_kaisa_native import strip_as_comments
from test_nightbringer_yasuo_effects import method

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'client/src'
CORE = (SRC / 'hero_fx_core_106.aspart').read_text('utf8')
FX = (SRC / 'champion_trio_fx_107.aspart').read_text('utf8')
KIT = (SRC / 'champion_trio_107.aspart').read_text('utf8')


def timeline(paint=False):
    start = CORE.index('public static function hfxRand106')
    return '\n'.join(['const int=n=>n|0;', *functions(CORE[start:]),
                      *functions(FX, skip=() if paint else ('summitPaint',))])


def run_node(script):
    proc = subprocess.run(['node'], input=script, capture_output=True, encoding='utf8')
    if proc.returncode:
        raise AssertionError(proc.stderr[:1800])


class ChampionClient(unittest.TestCase):
    def test_bank_and_runtime(self):
        bank = (ROOT / 'client/resources/app/assets/audio/hero_fx106.bank').read_bytes()
        size = int.from_bytes(bank[:4], 'big')
        index = json.loads(bank[4:4 + size])
        self.assertEqual({k for k in index if k.startswith('z:')}, {'z:' + k for k in CUES})
        clips = set()
        for k in CUES:
            offset, length = index['z:' + k]
            start = 4 + size + offset
            clip = bank[start:start + length]
            self.assertGreater(len(clip), 1000)
            self.assertEqual(len(clip), length)
            self.assertTrue(clip.startswith(b'ID3') or clip[:1] == b'\xff')
            clips.add(clip)
        self.assertEqual(len(clips), len(CUES))
        avatar = (SRC / 'stages/137_Avatar.as').read_text('utf8')
        for fragment in (FX, KIT):
            self.assertIn(fragment.strip(), avatar)
        for name in ('summitLife', 'summitSprites', 'summitPaint'):
            self.assertIn(name+'(local', CORE)
        self.assertIn('unit.summitRoundStart()', (SRC / 'stages/175_GameMap.as').read_text('utf8'))

    def test_native_hit_does_not_play_a_second_effect(self):
        run_node(r'''
const assert = require("node:assert/strict"), calls = [];
for (const id of "WMFTABCED")
    globalThis["heroFxClaim" + id + "106"] = () => {calls.push(id); return false};
function heroFxFallbackB106() {calls.push("fallback"); return false}
function claim(event,kind,target,extra) {BODY}
assert.equal(claim("native", "FX_SUMMIT"), true);
assert.equal(calls.includes("fallback"), false);
assert.equal(claim("native", "unclaimed"), false);
assert.equal(calls.at(-1), "fallback");
'''.replace('BODY', method(CORE, 'heroFxClaim106')))

    def test_round_start_kill_settles_before_turn_or_timeout(self):
        source = strip_as_comments((SRC / 'stages/175_GameMap.as').read_text('utf8'))
        actions = {'nextAction': '', 'checkLineLose': 'param1,param2', 'signLineWin': 'param1,param2',
                   'checkWin': '', 'retireClosedLineSummons': ''}
        native = '\n'.join(f'map.{name}=function({args}){{with(this){{{method(source, name)}}}}};'
                           for name, args in actions.items())
        run_node(r'''
const assert=require("node:assert/strict"), int=Math.trunc, trace=()=>{}, ROUND_MAX=3;
const GlobalData={$isPVE:false,$userData:{},$mConfig_simple:{battle:[0,0,0,0,0,20]}};
const GameMapLayer={gl:{uiLayer:{refreashRound(){}},delayCall(fn){fn()}}};
for (const [win,pve] of [[1,false],[2,false],[1,true],[0,false]]) {
  GlobalData.$isPVE=pve;
  const ended=[], acted=[];
  function fighter(team) {
    return {line:0,hp:1,learnStart107(){},learnEndRound107(){},linkEndRound107(){},refreshFormBadges107(){},getEffectiveActionType:()=>1,sixBatchKayleRoundStart105(){},
      summitRoundStart() {
        if (win!==team) return;
        map.getLineAliveList(3-team)[0].hp=0;
        map.checkLineLose(3-team,0);
      },
      checkAction(){if(map.winner)return false;acted.push(team);return true}};
  }
  const map={winner:0,winnerList:[0],relineList:[0],gameMapData:{line:1,win:[pve?-1:-3]},
    team1List:[fighter(1)],team2List:[fighter(2)],team1Num:1,team2Num:1,
    settledFormRound107:-1,roundNum:win?2:0,firstTeam:1,roundTeam:2,actionDelay:0,
    getLineAliveList(team){return (team===1?this.team1List:this.team2List).filter(u=>u.hp>0)},
    endFight(){ended.push(this.winner)}};
''' + native + r'''
  map.nextAction();
  if (win) map.nextAction();
  assert.deepEqual(ended,win?[win]:[]);
  assert.deepEqual(acted,win?[]:[1]);
}
''')

    def test_paint_timeline_budget(self):
        run_node(timeline() + '\nconst cues=' + json.dumps(CUES) + r''';
const assert=require("node:assert/strict");
const loop=["orbit","shackle","shade0","shade1","shade2"];
const paints=new Set(["glow","blade","stroke","link","echo","crest","ring","star"]);
const used=new Set();
for(const kind of [...cues,...loop]){
  let end=summitLife(kind);
  assert.equal(end<0,loop.includes(kind));
  if(end<0)end=1.8;
  for(const [sx,sy,tx,ty] of [[80,180,80,180],[410,620,60,125],[70,185,270,660],[210,350,245,351]]){
    for(let step=0;step<(kind=="crown"?4:1);step++){
      for(let frame=0;frame<end*60;frame++){
        let result=[];
        summitSprites(kind,frame/60,sx,sy,tx,ty,result,{step});
        if(frame==5)assert(result.length,kind);
        assert(result.length<=48,kind);
        for(const row of result){
          for(const key of ["x","y","r","a","sx","sy","fy","c"])assert(Number.isFinite(row[key]),kind+" "+key);
          assert(row.a>0&&row.a<=1&&row.sx>0&&row.sy>0);
          assert(paints.has(row.k));
          used.add(row.k);
        }
      }
    }
  }
}
assert.deepEqual(used,paints);
''')

    def test_toughness_only_during_combat(self):
        avatar = (SRC / 'stages/137_Avatar.as').read_text('utf8')
        body = method(avatar.replace(':*', ''), 'getTough')
        run_node('''
const assert=require("node:assert/strict"),int=n=>n|0;
const unit={hpMax:1,tough:300,buffs:{},initializingFightAttributes:false,
  skillB:{skills:[["manual_ability","summit_relief",1,"",.4,8000]]},camilleWild:false,
  passiveEffect106:()=>"summit_relief",teamTalentFlat:()=>0,djAura106:()=>0,laughingBatmanSecondary:x=>x};
unit.getTough=function(includeCombat=true){with(this){''' + body + '''}};
assert.equal(unit.getTough(false),300);
assert.equal(unit.getTough(),8300);
unit.camilleWild=true;assert.equal(unit.getTough(),300);
unit.camilleWild=false;unit.buffs.toughup={value:200};
assert.equal(unit.getTough(),8500);assert.equal(unit.getTough(false),500);
''')

    def test_fmvp_calls_only_one_injured_trophy_with_the_bond(self):
        source = (SRC / 'stages/137_Avatar.as').read_text('utf8')
        self.assertNotIn('camilleExecute', method(source, 'camilleTrophy'))
        hit = method(source, 'injured')
        self.assertLess(hit.index('triggeredFmvp=camilleFmvp('), hit.index('summitAfter('))
        self.assertLess(hit.index('rakanAid('), hit.index('if(triggeredFmvp) camilleSummitRain()'))
        run_node(r'''
const assert=require('node:assert/strict'), int=Math.trunc, Tools={toInt:int};
const skill=kind=>({skills:[["manual_ability","champion_camille_"+kind,1,"",.5,.5,2,1]]});
const skillB={...skill("fmvp"),skillSetData:{cooldown:1}}, abilityState={};
const camilleWild=false, hp=500, hpMax=1000, team=1, calls=[];
const addBuff=()=>{}, addPurifyCharges=()=>{}, fxPulse104=()=>{}, abilityFeedback=()=>{};
const equipBondNumber104=(key,value)=>value;
let active=0;
const skinBondNumber104=k=>k==="summit_fmvp_rain"?active:0;
const cup=(hp,hpMax)=>({hp,hpMax,skill0:skill("rain"),camilleExecute(kind,cast){
  assert.equal(kind,"rain");assert.equal(cast,this.skill0);calls.push(this);
}});
const low=cup(60,200), high=cup(40,50);
const allies=[{hp:1,hpMax,skill0:skill("engage")},cup(0,100),high,low];
const GameMap={currentMap:{getAliveList:()=>allies}};
function camilleAction(skill,ability){ACTION}
function camilleFmvp(before){BODY}
function camilleSummitRain(){RAIN}
function fmvp(before){if (camilleFmvp(before)) camilleSummitRain()}
fmvp(600);assert.equal(calls.length,0);
active=1;skillB.m_cooldownNum=-1;
fmvp(500);assert.equal(calls.length,0);
fmvp(600);assert.deepEqual(calls,[low]);
fmvp(600);assert.equal(calls.length,1);
allies.length=2;skillB.m_cooldownNum=-1;
fmvp(600);assert.equal(calls.length,1);
'''.replace('ACTION', method(source, 'camilleAction')).replace('BODY', method(source, 'camilleFmvp'))
   .replace('RAIN', method(source, 'camilleSummitRain')))

    def test_lane_and_chain_ownership(self):
        methods = {
            'summitAction': 'skill,name', 'summitSolo': '', 'summitPreAction': '',
            'summitImmune': 'kind', 'summitCan': 'kind', 'summitWeak': 'lane,remote=false',
            'summitChainTarget': 'origin,used', 'summitChains': 'a', 'summitRoundStart': '',
            'summitOrigins': '', 'summitMagic': 'target,ratio,copy,fx,audible=true', 'summitFinale': 'copy',
            'summitWave': 'targets,ratio,fx,wave=null', 'summitGuard': 'rounds',
            'summitBlades': 'a', 'summitRelief': '', 'summitCast': 'kind,skill',
            'summitAfter': 'source,before,taken,counter',
            'summitImage': 'lane,place,extra=0',
        }
        native = '\n'.join(f'unit.{k}=function({args}){{with(this){{{method(KIT.replace(':*', ''), k)}}}}};'
                           for k,args in methods.items())
        run_node(r'''
const assert=require("node:assert/strict");
const int=n=>n|0,GameMap={currentMap:{getFinalPos:(team,lane,pos)=>pos}},Tools={toInt:int};
const GameMapConfig={lineOffset:500};
const GlobalData={$mConfig_skill:{"S_98618142_6":{skill:[[0,0,0,0,1.8]]}}};
const skill=(k,...v)=>({skills:[["manual_ability","summit_"+k,1,"",...v]]});
let turn=1,fx=[],hits=[],stuns=[],batch=0;
const foe=(line,pos,hp,index)=>({line,pos,hp,abilityIndex:index,hpMax:1000,
  summitHero:()=>true,heroFx106(){},heroFxStop106(){}});
let enemies=[foe(0,300,800,0),foe(1,640,700,1),foe(2,315,600,2)];
const unit={line:0,team:1,pos:480,hp:900,hpMax:1000,camilleWild:false,buffs:{},
  abilityState:{},abilityCandidates:()=>[],abilityAllEnemies:()=>enemies,
  rangedRound106:()=>turn,heroFx106(k,t,opt={}){if(!opt.soundHandled)fx.push(k)},
  heroFxStop106(){},beginAbilityAttack:()=>({}),endAbilityAttack(){},currentAbilityAttack:()=>null,
  beginParallelVisualBatch(){return ++batch},setParallelVisualWave(){},endParallelVisualBatch(){--batch},
  summitLine:n=>enemies.filter(e=>e.line==0).slice(0,n),
  heroSkillOutputRate104:()=>1,abilityHit(t,n,kind){hits.push([t.line,n,kind]);return true},
  ftHit106(t,n,kind,_,b,raw){assert.equal(raw,n*750);return this.abilityHit(t,n,kind)},
  abilityControl(t,k,n){stuns.push([t.line,k,n])},removeBuff(k){delete this.buffs[k]},
  addBuff(k,n,value){this.buffs[k]={n,value}},rangedHeal106(t,n){t.hp+=n},
  skinBondNumber104:()=>0,removeAllDebuff(){this.buffs={}},clearManualSkillDots(){},
  summitDismiss(lane){delete this.abilityState.summitImages[lane]}};
Array.prototype.sortOn=function(name){return this.sort((a,b)=>a[name]-b[name])};
''' + native + r'''
unit.skillB=skill("solo",2,1);
unit.buffs={stun:1,silence:1,weak:1};unit.summitPreAction();
assert.deepEqual(unit.buffs,{weak:1});assert(unit.summitImmune("charm"));assert(!unit.summitImmune("weak"));
assert(unit.summitCast("duel",skill("duel",3,.15,3.6,.06,2)));
assert.deepEqual(hits,[[0,3,1],[0,3.6,3]]);assert.equal(unit.hp,960);
assert.deepEqual(unit.buffs.shield,{n:2,value:150});
enemies.push(foe(0,270,900,3));hits=[];
assert(unit.summitCast("duel",skill("duel",3,.15,6.4,.12,2,1)));
assert.deepEqual(hits,[[0,3,1],[0,6.4,3]]);
enemies.pop();
turn++;assert(!unit.summitImmune("root"));
hits=[];fx=[];unit.skill0=skill("blades",2.8,2);unit.buffs.stun=1;
unit.summitRelief();unit.summitRelief();
assert.deepEqual(unit.buffs,{});assert.equal(hits.length,2);
assert.equal(unit.abilityState.summitGuard,4);assert.deepEqual(fx,["z:relief","z:blades","z:return"]);
unit.abilityState={summitImages:{}};
unit.skillB=skill("mirrors",2,1.8);
for(const line of [2,1])unit.abilityState.summitImages[line]={line,pos:450,expires:turn+2,panel:{ap:750,base:675}};
assert.equal(unit.summitWeak(0,true),enemies[2]);
assert.equal(unit.summitChainTarget(unit,enemies),enemies[0]);
hits=[];fx=[];
assert(unit.summitCast("chains",skill("chains",2,3,1)));
assert.deepEqual(hits,[[0,2,2],[1,2,2],[2,2,2]]);assert.deepEqual(fx,["z:chain"]);
assert.equal(stuns.length,0);turn++;unit.summitRoundStart();
assert.deepEqual(hits.slice(3,6),[[0,3,2],[1,3,2],[2,3,2]]);
assert.deepEqual(hits.slice(6),[[1,1.8*(2-.7),2],[2,1.8*(2-.6),2]]);
assert.deepEqual(stuns,[[0,"stun",1],[1,"stun",1],[2,"stun",1]]);
assert.deepEqual(fx,["z:chain","z:snap","z:finale","z:finale"]);turn++;unit.summitRoundStart();
assert.equal(hits.length,8);assert.equal(unit.summitOrigins().length,0);assert.equal(batch,0);
for(const rate of [3.2,1.8]){
  hits=[];unit.skillB=skill("mirrors",3,rate);
  const mirror={line:1,pos:450,expires:turn+2,panel:{ap:750,base:675}};
  unit.summitFinale(mirror);unit.summitFinale(mirror);
  assert.deepEqual(hits,[[1,rate*(2-.7),2]]);
}
const bonuses={summit_execute:.15,summit_chase:1.8,summit_echo:.3};
unit.skinBondNumber104=k=>bonuses[k]||0;
const execute=[];
enemies[0].injured=(n,_,opt,kind)=>execute.push([n,kind]);
unit.summitCast("duel",skill("duel",3,.15,3.6,.06,2));
unit.abilityCandidates=()=>[{}];
unit.summitCast("duel",skill("duel",3,.15,3.6,.06,2));
assert.deepEqual(execute,[[30,3]]);
unit.abilityCandidates=()=>[];
const other=foe(0,500,150,3);
enemies.push(other);
hits=[];fx=[];
for(const source of [enemies[0],other]){
  unit.summitAfter(source,unit.hp,25,[0,0,0,0,0,0,0,3.6]);
}
assert.deepEqual(hits.map(h=>h[1]),[3.6,1.8,3.6]);
assert.deepEqual(fx,["z:counter","z:return","z:counter"]);
enemies.pop();
hits=[];fx=[];turn++;
for(const line of [1,2])unit.abilityState.summitImages[line]={line,pos:450,expires:turn+2,panel:{ap:750,base:675}};
assert(unit.summitCast("tour",skill("tour",3)));
assert.deepEqual(hits.slice(0,3),[[2,3,2],[1,3*.3,2],[2,3*.3,2]]);
assert.equal(hits.length,5);assert.equal(batch,0);
assert.deepEqual(fx,["z:tour","z:finale","z:finale"]);
enemies=enemies.slice(0,1);
Object.assign(unit,{offset:0,ap:675,getDamage:()=>750,getSummonPanelSnapshot:()=>({})});
for(const [duration,rate,tour] of [[1,1.8,7.2],[2,1.8,4.4],[3,3.2,3]]){
  unit.abilityState={};unit.skillB=skill("mirrors",duration,rate);
  hits=[];fx=[];turn++;
  const visuals=[];
  unit.heroFx106=(kind,t,opt)=>visuals.push([kind,opt]);
  assert(unit.summitCast("tour",skill("tour",tour)));
  const [copy]=unit.summitOrigins();
  assert.equal(copy.line,0);assert.equal(copy.expires,turn+duration);
  assert.notEqual(copy.offset,0);
  assert.equal(visuals.find(([k])=>k==="z:shade0")[1].groundOffset,copy.offset);
  assert.equal(visuals.find(([k])=>k==="z:finale")[1].launchOffset,copy.offset);
  assert.deepEqual(hits,[[0,tour,2],[0,tour*.3,2],[0,rate*(2-.8),2]]);
  for(let n=1;n<=duration;n++){
    turn++;unit.summitRoundStart();
    assert.equal(unit.summitOrigins().length,Number(n<duration));
  }
  assert.equal(hits.length,2+duration);
}
''')


if __name__ == '__main__':
    unittest.main()
