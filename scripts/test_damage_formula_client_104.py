"""Actual AS formula/control bodies compared with the shared Python model."""
from pathlib import Path
import json
import subprocess
import unittest

from test_vital_bar_104 import method
from combat_math import damage_before_final, opposed_crit_chance, precision_recovery, miss_chance, opposed_power
from combat_rules import attack_parameters, candidate_config, legacy_config
from test_combat_redesign import config

ROOT = Path(__file__).resolve().parents[1]
PART = 'client/src/combat_rules_104.aspart'


def runtime():
    data = json.loads((ROOT/'config/reconstruction/combat-rules-1.0.4.json').read_text('utf8'))
    script = '''const assert=require('assert'),int=Math.trunc;const trace=()=>{};
const stored=new Map(),LocalStore={getItemObj:k=>stored.get(k),setItemObj:(k,v)=>stored.set(k,v)};
let roll=99,attackContext=null;const currentAbilityAttack=()=>attackContext;
const Random={getRandom:()=>roll},Tools={toInt:x=>Math.trunc(+Number(x).toFixed(5))};
const GameMapTools={gameTrace(){}},GameMap={actionDelay:0,currentAvatar:{id:1,team:1}};
const GameMapLayer={gl:{infoLayer:{popTextForAvatar(){}},delayCall(){}}};
const SoundManager={getOnlyExample:()=>({playSound(){}})},GlobalLanguageStr={getLanguageStr(){return ''}},missTween=()=>{};
const AvatarData={damageRate:(a,b)=>a%3===b-1?1.5:1};
const methods={damageChoiceLoaded104:false,legacyDamageChoice104:false,damageBattleStarted104:false,legacyBattleDamage104:false,
configuredTrueDamageRate104:NaN,
DAMAGE_CHOICE_KEY104:'damage-pref',MIN_DAMAGE_RATE:.1,SIGN_DAMAGE_RATE:1.5};
'''
    script += 'const GlobalData={$mConfig_simple:{attack:'+json.dumps(config()['system_simple']['attack'])+'},$mConfig:{combat_rules:'+json.dumps(data)+'}};'
    script += 'methods.DEFAULT_DAMAGE_RULES104='+json.dumps(data)+';'
    names = ['useLegacyDamage104','setLegacyDamage104','beginDamageRules104','ratioDamage104',
             'statGrowth105','opposedPower105','opposedCritChance105','opposedMissChance105','rollPercent105','precisionRecovery105',
             'damageRuleNumber104','damageAttack104','defenseDamage104','trueSkillCoefficient104']
    for name in names:
        script += 'methods.'+name+'=('+method(PART,name)+').bind(methods);'
    avatar = (ROOT/'client/src/stages/137_Avatar.as').read_text('utf8')
    setter = avatar.split('public static function set REAL_DAMAGE_RATE(value:Number) : void {',1)[1].split('}',1)[0]
    script += "Object.defineProperty(methods,'REAL_DAMAGE_RATE',{get:()=>methods.damageAttack104()[1],set:function(value){with(methods){"+setter+"}}});"
    for name in ('countDamage','checkCrit','checkMiss'):
        script += 'methods.'+name+'=('+method('client/src/stages/137_Avatar.as',name)+').bind(methods);'
    script += 'const Avatar={useLegacyDamage104:methods.useLegacyDamage104,setLegacyDamage104:methods.setLegacyDamage104};'
    return script


class ClientFormulaTests(unittest.TestCase):
    def run_js(self, script):
        r = subprocess.run(['node'],input=script,text=True,capture_output=True,encoding='utf8')
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        print(r.stdout.strip())

    def test_default_persistence_next_battle_switch_and_no_array_mutation(self):
        script = runtime()
        script += 'const toggle='+method('client/src/stages/151_PanelHelpSetting.as','toggleDamageFormula104')+';'
        self.run_js(script+'''
const original=GlobalData.$mConfig_simple.attack.slice();
assert(methods.ratioDamage104(),'no saved choice defaults to new');
assert.equal(methods.damageAttack104()[21],.528);assert.equal(methods.REAL_DAMAGE_RATE,1);
methods.beginDamageRules104();let panel={mDisposed:false,mLegacyDamageCheckmark104:{visible:false}};
toggle.call(panel);assert(panel.mLegacyDamageCheckmark104.visible);assert(methods.ratioDamage104(),'current battle retains its model');
methods.damageChoiceLoaded104=false;methods.legacyDamageChoice104=false;assert(methods.useLegacyDamage104(),'legacy survives preference reload');
methods.beginDamageRules104();assert(!methods.ratioDamage104());assert.deepEqual(methods.damageAttack104(),original);assert.equal(methods.REAL_DAMAGE_RATE,.3);
toggle.call(panel);assert(!panel.mLegacyDamageCheckmark104.visible);assert(!methods.ratioDamage104());methods.beginDamageRules104();assert(methods.ratioDamage104());
assert.deepEqual(GlobalData.$mConfig_simple.attack,original,'both toggles leave base attack values intact');
panel.mDisposed=true;toggle.call(panel);assert(!methods.useLegacyDamage104());
console.log('New default, saved legacy switch, next-battle activation and exact base-array restoration passed');
''')

    def test_native_config_initialization_can_assign_true_damage_rate(self):
        self.run_js(runtime()+'''
const original=GlobalData.$mConfig_simple.attack.slice();
methods.REAL_DAMAGE_RATE=.3;assert.equal(methods.REAL_DAMAGE_RATE,1);
methods.setLegacyDamage104(true);methods.beginDamageRules104();assert.equal(methods.REAL_DAMAGE_RATE,.3);
methods.REAL_DAMAGE_RATE=.4;assert.equal(methods.REAL_DAMAGE_RATE,.4);
assert.equal(methods.trueSkillCoefficient104(),2.5);
methods.setLegacyDamage104(false);methods.beginDamageRules104();assert.equal(methods.REAL_DAMAGE_RATE,1);
assert.deepEqual(GlobalData.$mConfig_simple.attack,original);
console.log('Native config writes remain supported without changing the selected formula');
''')

    def test_native_damage_matches_both_server_models(self):
        rows = []
        cases = [(0,0,0),(1,0,0),(9,1000,100),(1000,1000,0),(1000,1000,350),
                 (1000,1000,700),(1001,1000,700),(1000,0,700),(1000,1000,10**9)]
        for legacy in (False,True):
            cfg = legacy_config(config()) if legacy else candidate_config(config())
            attack = attack_parameters(cfg)
            for raw,ap,defense in cases:
                for kind in (0,1,2,3,4,5):
                    for sign_b,share in ((1,1),(2,.9)):
                        expected = damage_before_final(raw,1,sign_b,kind,defense,defense,attack,share,
                                                       base_attack=ap,rules=cfg['combat_rules'])
                        rows.append([legacy,raw,ap,defense,kind,sign_b,share,expected])
        self.run_js(runtime()+'const rows='+json.dumps(rows)+';'+'''
for(const [legacy,raw,ap,defense,kind,sign,share,expected] of rows){
 methods.setLegacyDamage104(legacy);methods.beginDamageRules104();
 let a={ftcAttack106:x=>x,voliAttackBonus:()=>0,abyssConversion104:()=>0,ap,id:1,avatarData:{signType:1}},b={id:2,avatarData:{signType:sign},checkTalent:()=>0,getDePh:()=>defense,getDeMa:()=>defense,getDefenseAgainst:()=>defense};
 assert.equal(methods.countDamage(a,b,raw,kind,share)[0],expected,JSON.stringify({legacy,raw,ap,defense,kind,sign,share}));
}
methods.setLegacyDamage104(false);methods.beginDamageRules104();assert.equal(methods.trueSkillCoefficient104(),1);
methods.setLegacyDamage104(true);methods.beginDamageRules104();assert.equal(methods.trueSkillCoefficient104(),1/.3);
console.log(rows.length+' native damage cases match the Python ratio/legacy models');
''')

    def test_diana_native_lunar_damage_ignores_derived_hits_and_uses_local_defense_base(self):
        damage = runtime() + '''
const source={ftcAttack106:x=>x,voliAttackBonus:()=>0,ap:5000,avatarData:{signType:1},abyssConversion104:()=>0};
const target={avatarData:{signType:1},checkTalent:()=>0,getDePh:()=>0,getDeMa:()=>30000,getDefenseAgainst:()=>30000};
methods.beginDamageRules104();
const standard=methods.countDamage(source,target,100000,2)[0];
assert(methods.countDamage(source,target,100000,2,1,80000)[0]>standard*2);
assert.equal(methods.countDamage(source,target,100000,2)[0],standard);
source.voliAttackBonus=()=>2500;
source.ftcAttack106=x=>x+1500;
assert.equal(methods.countDamage(source,target,100000,2)[0],methods.countDamage(source,target,100000,2,1,9000)[0]);
assert.equal(methods.countDamage(source,target,100000,2,1,5000)[0],standard);
'''
        reaction = method('client/src/stages/137_Avatar.as', 'sixNextAfterDamage105').replace(
            'for each(var dragon in GameMap.currentMap.getAliveList(otherTeam))',
            'for (const dragon of GameMap.currentMap.getAliveList(otherTeam))',
        )
        script = damage + 'const reaction=' + reaction + ';'
        self.run_js(script + '''
GameMap.currentMap={};
const attacker={team:1,sixNextRage105(){},sixNextPassive105:key=>key==='diana'?[0,0,0,'lunar',1.75]:null,
 getDePh:()=>40000,getDeMa:()=>40000};
const victim={camilleWild:false,team:2,hp:200000,sixNextRage105(){},demonHurtTaken105(){},sixNextPassive105(){return null}};
const lunar=[];
attacker.sixNextRaw105=(...args)=>{lunar.push(args);reaction.call(victim,attacker,2,500,0,'')};
attackContext={owner:attacker,kind:'basic',sixDerived105:true};
reaction.call(victim,attacker,3,500,0,'');
assert.equal(lunar.length,0);
delete attackContext.sixDerived105;
reaction.call(victim,attacker,2,500,0,'');
assert.deepEqual(lunar,[[victim,140000,2,'lunar',80000]]);
''')

    def test_native_probabilities_and_legacy_fallback(self):
        self.run_js(runtime()+'''
let a={id:1,abilityState:{},rangedKind106:()=>"",checkTalent:()=>0,getCrit:()=>6000,getHit:()=>3000,rangedGrowth106:()=>0,skinReworkCritDamage:()=>1,demonCritBonus105:()=>0,demonCritDamageRate105:()=>1,emitModEvent(){}},b={id:2,buffs:{},abilityState:{},rakanDodgePoints:()=>0,skinReworkDodge:()=>0,skinReworkWanted:()=>false,checkTalent:()=>0,getTough:()=>3000,getFlee:()=>6000,getEffectiveActionType:()=>1,emitModEvent(){}};
b.abyssOnDodge104=()=>{};
methods.beginDamageRules104();
roll=0;assert(Math.abs(methods.checkCrit(a,b)-2*methods.opposedPower105(3000))<1e-10);
roll=99;assert.equal(methods.checkCrit(a,b),1);
roll=24;assert(methods.checkMiss(a,b));roll=1624;assert(!methods.checkMiss(a,b));
a.skillB={};a.passiveEffect106=()=>'';a.sixFollowupPassive105=()=>[null,null,null,null,1.5];
const activeCutoff=Math.round(methods.opposedCritChance105(3000)*150);
const nativeDraw=bucket=>bucket%100*100+Math.floor(bucket/100);
attackContext={owner:a,kind:'active'};
roll=nativeDraw(activeCutoff-1);assert.equal(methods.checkCrit(a,b),2*methods.opposedPower105(3000));
roll=nativeDraw(activeCutoff);assert.equal(methods.checkCrit(a,b),1);
attackContext.kind='basic';roll=nativeDraw(activeCutoff-1);assert.equal(methods.checkCrit(a,b),1);
attackContext.sixForceCrit105=true;roll=99;assert.equal(methods.checkCrit(a,b),2*methods.opposedPower105(6000));
attackContext=null;
methods.setLegacyDamage104(true);methods.beginDamageRules104();roll=30;assert(Math.abs(methods.checkCrit(a,b)-(2+6000*.5/9000))<1e-8);
roll=44;assert(methods.checkMiss(a,b));roll=45;assert(!methods.checkMiss(a,b));
console.log('Actual client crit/miss boundaries and legacy critical multiplier passed');
''')


    def test_campaign_accuracy_on_native_miss_boundaries(self):
        rules = candidate_config(config())['combat_rules']
        rows = [[bp, flee, round(100 * miss_chance(0, flee, None, rules, campaign_hit_bp=bp))]
                for bp in (0, 300, 1200) for flee in (2500, 100000, 530497, 594174)]
        self.run_js(runtime() + 'const rows=' + json.dumps(rows) + ';' + '''
methods.beginDamageRules104();
const a={team:2,abilityState:{},rangedKind106:()=>"",getHit:()=>0,checkTalent:()=>0,emitModEvent(){}};
const b={team:1,abilityState:{},buffs:{},getEffectiveActionType:()=>1,checkTalent:()=>0,
         rakanDodgePoints:()=>0,skinReworkDodge:()=>0,emitModEvent(){},abyssOnDodge104(){}};
function boundary(cutoff) {
    for (const bucket of [cutoff-1,cutoff]) {
        roll=bucket%100*100+Math.floor(bucket/100);
        assert.equal(methods.checkMiss(a,b),bucket<cutoff);
    }
}
for (const [bp,flee,cutoff] of rows) {
    a.campaignHitBP=bp;
    b.getFlee=()=>flee;
    boundary(cutoff);
}
b.getFlee=()=>100000;
b.rakanDodgePoints=()=>10;
boundary(8040);
b.rakanDodgePoints=()=>0;
a.team=1;boundary(8000);
a.team=2;
methods.setLegacyDamage104(true);methods.beginDamageRules104();
roll=58;assert(methods.checkMiss(a,b));
''')

    def test_curves_match_server_on_both_sides_of_each_join(self):
        rules = candidate_config(config())['combat_rules']
        rows = [[d,opposed_crit_chance(d),miss_chance(0,max(0,d),[],rules),
                 opposed_power(d),precision_recovery(d)] for d in
                (-200000,-100000,-1,0,1,4000,10000,19999,20000,20001,100000,200000)]
        self.run_js(runtime()+'const rows='+json.dumps(rows)+';'+'''
for(const [delta,crit,miss,power,recovery] of rows){
 const caster={getHit:()=>Math.max(0,delta),checkTalent:()=>0};
 for(const [actual,expected] of [[methods.opposedCritChance105(delta),crit],
    [methods.opposedMissChance105(delta),miss],[methods.opposedPower105(delta),power],
    [methods.precisionRecovery105(caster),recovery]]) assert(Math.abs(actual-expected)<1e-9);
}
''')

if __name__=='__main__':
    unittest.main()
