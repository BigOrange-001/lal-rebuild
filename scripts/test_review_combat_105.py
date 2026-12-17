"""Exercise reviewed shield dispels and infection spread using real AS bodies."""
import re
import subprocess
import unittest
from pathlib import Path

from test_avatar_passive import method_body
from test_skin_revision_native_104 import balanced

ROOT = Path(__file__).resolve().parents[1]


def methods():
    source = (ROOT/'client/src/stages/137_Avatar.as').read_text('utf8')
    names = ('isCommonPositive106', 'stripEarliestGood106', 'dispelGoodBuffsForSkill', 's2Dispel', 'shieldValue104', 'removeIndependentShields104',
             'removeBuff', 'abilityDeath', 's2AnnieCore', 's2AnnieImmune',
             's2AnnieStatus', 'skinReworkKind', 's2Family', 'removeAllDebuff', 'clearManualSkillDots',
             'addManualSkillDot')
    result = []
    for name in names:
        match = re.search(r'function '+name+r'\((.*?)\)\s*:\s*\w+\s*\{', source, re.S)
        args = re.sub(r':(?:\w+|\*)', '', match[1])
        body = method_body(source, name)
        for kind, js in (('Number', 'number'), ('Boolean', 'boolean'), ('String', 'string')):
            body = re.sub(r'([\w.]+) is '+kind, lambda m: '(typeof '+m[1]+' === "'+js+'")', body)
        body = re.sub(r'([\w.]+) is Array', r'Array.isArray(\1)', body)
        body = re.sub(r'([\w.]+) is Avatar', r'(\1 && \1.__avatar)', body)
        while 'for each(' in body:
            a = body.index('for each('); b = balanced(body, a+8)
            left, right = body[a+9:b].split(' in ', 1)
            body = body[:a]+'for ('+left+' of Object.values('+right+'))'+body[b+1:]
        result.append('methods.'+name+'=function('+args+'){with(this){'+body+'}};')
    return '\n'.join(result)


HARNESS = r'''
const assert=require('node:assert/strict');
const int=x=>Math.trunc(Number(x)||0),Tools={toInt:int};
function Buff(type,round,value){Object.assign(this,{type,round,value})}
Buff.LIST_BUFF=['shield','strong','armor','purify'];Buff.LIST_DEBUFF=['poison','stun','silence','sunder','weak'];
const GlobalData={$mConfig_avatar:{annie:{skin_revision_v2_104:1221},thief:{skin_revision_v2_104:1214}},
 $mConfig_skill:{passive:{annie_core_105:{cooldown:1,purify_rounds:1,debuff_rounds:2,sunder:.33,weak:.33,poison_ap:.5,control_rounds:1,stun_enabled:true}}}};
let roster=[],skin2AnnieChainDepth=0,skin2AnnieChain=[];
const GameMapLayer={gl:null},GameMap={currentMap:{getAliveList:team=>roster.filter(u=>u.hp>0&&u.team===team)}};
const methods={};
/*METHODS*/
function actor(id,team=1){
 const u=Object.assign({__avatar:true,avatarData:{id},team,otherTeam:3-team,line:0,pos:100,
 hp:10000,camilleWild:false,abyssDots104:null,skin2:{},buffs:{},abilityState:{},abilityIndex:roster.length+1,abilitySerial:4,manualOwnerActionSerial:2,
 skillB:{skillSetData:{id:'passive'}},manualSkillDots:{},manualDotSerial:0,ap:1000},methods);
 u.ftDeath106=u.sixBatchDeath105=u.abyssRemoveDots104=u.queueVitalBar104=u.abilityFeedback=u.fxPulse104=()=>{};
 u.sixBatchKayleImmune105=u.yasuoImmune104=()=>false;u.showBuff=()=>{};
 u.beginAbilityAttack=()=>({});u.endAbilityAttack=()=>{};u.getDamage=()=>u.ap;
 u.addBuff=(key,round,value=0)=>{u.buffs[key]={round,value,type:key}};
 u.s2Pick=()=>roster.find(v=>v.team===u.team&&v!==u&&v.hp>0);
 u.s2Value=(skill,key)=>{assert.equal(key,'shield');return .25};
 roster.push(u);return u;
}
function fresh(){roster=[];skin2AnnieChainDepth=0;skin2AnnieChain=[]}
'''


class ReviewCombatTests(unittest.TestCase):
    def run_case(self, body):
        result = subprocess.run(['node'], input=HARNESS.replace('/*METHODS*/', methods())+body,
                                capture_output=True, text=True, encoding='utf8')
        self.assertEqual(result.returncode, 0, result.stdout+'\n'+result.stderr)

    def test_dispel_by_age_without_spending_shields_or_purify(self):
        self.run_case(r'''
for(const all of [false,true])for(const ordinary of [0,100]){
 fresh();const thief=actor('thief'),ally=actor('ally'),target=actor('yasuo',2);
 target.buffs.yasuoShield104_1={type:'shield',value:200,seq:1};
 target.buffs.purify={type:'purify',value:3,seq:2};
 target.buffs.rakanDodge={type:'rakanDodge',seq:3};
 target.buffs.poison={type:'poison',seq:4};
 if(ordinary)target.buffs.shield={type:'shield',value:ordinary,seq:5};
 assert.equal(thief.s2Dispel(target,all),0);
 assert.equal(ally.buffs.shield,undefined);
 target.buffs.strong={type:'strong',seq:9};
 target.buffs.steel={type:'steel',seq:6};
 target.buffs.armor={type:'armor',seq:8};
 target.buffs.bless={type:'bless',seq:7};
 assert.equal(thief.s2Dispel(target,all),all?4:1);
 assert.equal(target.buffs.steel,undefined);
 assert.equal(ally.buffs.shield.value,250);
 if(!all){
  assert.equal(target.dispelGoodBuffsForSkill(2),2);
  assert.ok(target.buffs.strong);
  assert.equal(target.dispelGoodBuffsForSkill(),1);
 }
 assert.equal(target.shieldValue104(),200+ordinary);
 assert.equal(target.buffs.purify.value,3);
 assert.ok(target.buffs.rakanDodge && target.buffs.poison);
 assert.equal(target.dispelGoodBuffsForSkill(),0);
}
''')

    def test_death_spread_respects_immunity_purify_and_annie_reaction(self):
        self.run_case(r'''
function spread(id,mode){
 fresh();const target=actor(id),ally=actor('ally'),caster=actor('malzahar',2),dead=actor('dead');
 dead.hp=0;caster.abilityCandidates=()=>[target];
 const state={owner:caster,hops:0,ticks:2,until:1,tickDamage:100,debuff:true};
 dead.abilityState.malz_7=state;
 if(mode==='immune')target.skin2.anniePurifyUntil=target.manualOwnerActionSerial+1;
 if(mode==='purify')target.buffs.purify={type:'purify',value:2};
 if(mode==='cooldown')target.skin2.annieCoreNext=target.manualOwnerActionSerial+1;
 dead.abilityDeath();assert(!dead.abilityState.malz_7);
 return {target,ally,caster,state,dead};
}
for(const id of ['ally','annie']){
 const mode='immune';
 const {target,caster,state}=spread(id,mode);
 assert(!target.abilityState.malz_7,'blocked infection never enters status state');
 assert.equal(Object.keys(caster.manualSkillDots).length,0,'blocked infection does not retaliate');
 assert.equal(state.hops,0);
}
{
 const {target,state}=spread('ally','purify');
 assert.equal(target.abilityState.malz_7,state);
 assert.equal(target.buffs.purify.value,2,'a private infection does not consume generic purify');
}
{
 const {target,ally,caster,dead}=spread('annie','ready');
 assert(target.abilityState.malz_7,'Annie keeps the hero-specific infection');
 assert(target.s2AnnieImmune()&&ally.s2AnnieImmune());
 assert(Object.keys(caster.manualSkillDots).length&&caster.buffs.stun&&caster.buffs.silence);
 assert(!caster.buffs.poison);assert.equal(Object.values(caster.manualSkillDots)[0].hpMaxFraction,0);
 const next=target.skin2.annieCoreNext;dead.abilityDeath();
 assert.equal(target.skin2.annieCoreNext,next,'death is handled exactly once');
}
for(const [id,mode] of [['ally','normal'],['annie','cooldown']]){
 const {target,caster,state}=spread(id,mode);
 assert.equal(target.abilityState.malz_7,state);assert.equal(state.hops,1);
 assert.equal(state.until,target.abilitySerial+1);assert.equal(Object.keys(caster.manualSkillDots).length,0);
}
''')


if __name__ == '__main__':
    unittest.main()
