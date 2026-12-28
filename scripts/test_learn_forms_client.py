"""Exercise native AS slot swapping, selection and echo timing in a tiny live roster."""
import subprocess
import unittest
from pathlib import Path
from xml.etree import ElementTree

from test_nightbringer_yasuo_effects import method

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'client/src/learn_forms_107.aspart').read_text(encoding='utf8')


def client_methods():
    methods = {
        'learnLive107': '', 'learnSlot107': 'slot,captain=false,copied=null',
        'rangedRepeat106': '', 'learnTake107': 'victim', 'learnCast107': 'entry',
        'learnDraw107': 'action,effect', 'learnBadges107': 'list',
        'learnRecord107': 'action', 'learnStart107': '', 'learnEndRound107': '',
        'learnClock107': 'captain,action,effect',
    }
    for key, args in methods.items():
        body = method(SOURCE, key).replace('function(a:Avatar,b:Avatar):Number', 'function(a,b)')
        body = body.replace('new Vector.<Avatar>()', '[]')
        yield f'unit.{key}=function({args}){{with(this){{{body}}}}};'


class LearnFormsClient(unittest.TestCase):
    def test_native_slots_and_replay(self):
        result = subprocess.run(['node'], capture_output=True, encoding='utf8', input=r"""
const assert = require('node:assert/strict'), int=Math.trunc;
let extraCastDepth107=0, extraNormalDepth107=0;
let party=[], opponents=[], casts=[], hits=[], round=2;
const GameMap={currentMap:{isEnd:line=>line===3,getAliveList:(team,enemy=false)=>{
  if(team===2) assert(enemy);
  return (team===1 ? party : opponents).filter(u=>u.hp>0 && (!enemy || !u.hidden));
}}};
const Random={getRandom:n=>0};
function SkillSet(id,who,lv,captain,form) {
  return {skillSetData:{id},skills:[[1,id]],lv,form,m_cooldownNum:6,abilityCooldownOverride:4,
          abilityHasCast:false,useSkill(){
     casts.push([id,who.abilityIndex]);
     this.m_cooldownNum=0;this.abilityCooldownOverride=1;this.abilityHasCast=true;
     who.learnRecord107('skill');
     return true;
  }};
}
function make(i,kind='generic',line=0) {
  const unit={kind,line,team:1,otherTeam:2,hp:75,hpMax:100,camilleWild:false,abilityIndex:i,
    abilityState:{},battleForm:{id:'spec2'},avatarData:{skill0:'spell'+i,skill1:'ult'+i,res:'A_1096_6'},
    skinReworkHero:u=>!!u,heroFx106(){},rangedHealthDisplay106(){},rangedRound106:()=>round,
    rangedFoes106:()=>opponents,rangedHit106:(foe,ratio)=>hits.push([foe.abilityIndex,ratio]),
    rangedKind106:()=>kind,hasSpecialization:i=>i===2,
    rangedPick106:us=>us.slice().sort((a,b)=>b.abilityIndex-a.abilityIndex)[0],
    rangedFriends106:()=>party.filter(u=>u!==unit && u.hp>0 && u.line===unit.line),
    sixStarLane105:()=>opponents,getRange:()=>600,attackAimList:()=>casts.push(['basic',i])};
  unit.skill0=new SkillSet(unit.avatarData.skill0,unit,10,false);
  unit.skill1=null;
  METHODS
  return unit;
}
const fate=make(0),clock=make(1,'zilean'),kha=make(2),remote=make(3,'generic',1),foe=make(4),hidden=make(5);
hidden.hidden=true;
party=[fate,kha,clock,remote];opponents=[foe,hidden];
for(const u of party) u.learnStart107();
const normal=kha.skill0,form=kha.battleForm;
foe.battleForm={id:'spec1'};
const stolen=kha.learnTake107(foe);
assert.equal(stolen,kha.learnTake107(foe));
assert.equal(stolen.slot.form.id,'spec1');
const badges=[];
kha.learnBadges107(badges);
assert.deepEqual(badges,['skill:A_1096_6_icon']);
stolen.slot.useSkill=()=>{
  assert.equal(kha.skill0,stolen.slot);
  assert.equal(kha.battleForm.id,'spec1');
  assert.equal(kha.rangedRepeat106(),false);
  kha.learnCast107(stolen);
  throw new Error("interrupted");
};
assert.throws(()=>kha.learnCast107(stolen),/interrupted/);
assert.equal(kha.skill0,normal);assert.equal(kha.battleForm,form);
assert.equal(extraCastDepth107,0);assert.equal(extraNormalDepth107,0);
for(let i=0;i<4;i++) fate.learnDraw107([0,0,0,0,1.4,.85],'card');
assert.deepEqual(casts,[['ult1',1],['ult2',2],['ult3',3],['ult1',1]]);
assert.equal(kha.skill1,null);
assert.equal(hits.length,12);
assert(hits.every(x=>x[0]===4));
casts=[];
kha.learnRecord107('skill');kha.learnRecord107('skill');
const pending=[];kha.learnBadges107(pending);assert(pending.includes('time_echo'));
clock.learnEndRound107();clock.learnEndRound107();
assert.deepEqual(casts,[['spell2',2]]);
assert.equal(kha.skill0.m_cooldownNum,6);
assert.equal(kha.skill0.abilityCooldownOverride,4);
assert.equal(kha.skill0.abilityHasCast,false);
kha.learnRecord107('skill');kha.line=1;clock.learnEndRound107();
assert.equal(casts.length,1);
kha.line=0;
fate.learnRecord107('basic');
clock.hp=11;remote.hp=0;kha.hp=90;
clock.learnClock107(true,[0,0,0,0,1],'clock');
assert.deepEqual([clock.hp,remote.hp,kha.hp],[75,0,90]);
assert.deepEqual(casts.slice(-2),[['basic',0],['spell2',2]]);
assert.equal(clock.abilityState.clockRepeat,undefined);
""".replace("METHODS", '\n'.join(client_methods())))
        self.assertEqual(result.returncode, 0, result.stderr[:2000])

    def test_devoured_portrait_is_an_actual_native_texture(self):
        atlas = ROOT / 'client/resources/app/assets/textures/1x/icon/hero_B.xml'
        names = {entry.get('name') for entry in ElementTree.parse(atlas).getroot()}
        self.assertIn('A_1096_6_icon0000', names)


if __name__ == '__main__':
    unittest.main()
