"""Exercise Corporate Mundo's actual client AS3 methods in Node."""
import json
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT
from test_summon_panel_103_client import translated


HARNESS = r'''
const assert = require('node:assert/strict');
const {avatar, map} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const int = Math.trunc;
const TIMED_HIT_FX106 = "timed_hit106";
const Tools = {
  toInt: v => int(Number(Number(v).toFixed(5))),
  sortVector: (vec, fn) => typeof fn === 'function' ? vec.slice().sort(fn) : vec.slice(),
};
const GameMapLayer = {isFastest: true, gl: {delayCall: () => {}, addTween: () => {}}};
const GameMapConfig = {LINE_POS: 3000};
const GlobalData = {$mConfig_simple: {skill_effect_radius_scale: 1}};
const activeContexts = [];
const steelSounds = [];
const recordedContextKinds = [];
const attach = (target, methods) => {
  for (const [name, [params, body]] of Object.entries(methods)) {
    target[name] = new Function(...params, `with (this) { ${body} }`);
  }
};
const battle = {
  winnerList: [0, 0],
  roundNum: 0,
  getAliveList(whichTeam) { return whichTeam === 1 ? [mundo] : foes; },
};
attach(battle, map);
const GameMap = {currentMap: battle, currentAvatar: null, actionDelay: 0};

function mkUnit(props) {
  const u = Object.assign({
    hp: 100000, hpMax: 100000, ap: 5000, dePh: 0, deMa: 0, range: 350,
    team: 1, otherTeam: 2, line: 0, pos: 1500, offset: 0,
    avatarData: {id: 'A_1001_5'},
    buffs: {}, skillB: null, abilityState: {}, abilitySerial: 0, abilityIndex: 1,
    isBoss: false, isManualSummonUnit: false, camilleWild: false,
    initializingFightAttributes: false, manualFocusTarget: null,
    fightRes: {scaleX: 1, scaleY: 1},
    resolveAreaImpact106(targets, impact) { targets.forEach(impact, this); },
    heroFx106() {}, queueVitalBar104() {}, removeBuff() {}, queueRangePreview() {},
    heroQueueSound106(key, at) { assert.equal(key, 'u:steel'); steelSounds.push(at); },
    ftcTauntTarget106() { return null; },
    linkHidden107() { return false; },
    passiveEffect106() { return ""; },
    vowControlTarget() { return this; },
    s2AnnieImmune() { return false; },
    getRange() { return this.range; },
    getType() { return 1; },
    getEffectiveActionType() { return 1; },
  }, props);
  u.beginAbilityAttack = (owner, kind) => {
    const ctx = {owner, kind};
    activeContexts.push(ctx);
    recordedContextKinds.push({fn: kind, active: true});
    return ctx;
  };
  u.endAbilityAttack = (ctx) => {
    const idx = activeContexts.indexOf(ctx);
    if (idx >= 0) activeContexts.splice(idx, 1);
  };
  u.ftaOpening106 = () => {};
  u.ftbOpening106 = () => {};
  u.rangedOpening106 = () => {};
  u.siegeOpening107 = () => {};
  u.laughingBatmanShield = () => {};
  u.skinReworkOpening = () => {};
  u.voliOpening = () => {};
  attach(u, avatar);
  return u;
}

const passiveAction = ['manual_ability', 'corporate_mundo_passive', 1, '', 1.12, 0.04, 1.55, 0.07, 0.098, 4, 0.112, 0.05, 2, 0.10];
const slamAction = ['manual_ability', 'corporate_mundo_slam', 1, '', 0.08, 0.20, 5, 1.20, 0.168, 0.05, 0.40, 600, 300, 0.75];
const ultAction = ['manual_ability', 'corporate_mundo_ult', 1, '', 0.50, 0.16, 0.10, 3, 0.12, 0.25, 5, 0.10, 350, 0.112, 0.084];

const mundo = mkUnit({
  team: 1, otherTeam: 2, pos: 1500, range: 350,
  avatarData: {id: 'A_1808_6'},
  skillB: {skills: [passiveAction]},
  skill0: {skills: [slamAction]},
  skill1: {skills: [ultAction]},
});
mundo.rangedHeal106 = (target, amount) => {
  target.hp = Math.min(target.hpMax, target.hp + int(amount));
  return 0;
};
mundo.abilityDash = (target) => {
  mundo.pos = target.pos + 125;
  return true;
};
mundo.ftHit106 = (target, ratio, kind, effect, bonus, rawOverride) => {
  const top = activeContexts[activeContexts.length - 1];
  if (top && top.kind === 'passive') recordedContextKinds.push({passiveHit: target.abilityIndex});
  const dmg = rawOverride >= 0 ? int(rawOverride) : int(mundo.getDamage() * ratio);
  target.hp = Math.max(0, target.hp - dmg);
  return true;
};
mundo.getDamage = () => mundo.ap;

const front = mkUnit({team: 2, otherTeam: 1, pos: 1400, hp: 300000, hpMax: 300000, abilityIndex: 2});
const mid = mkUnit({team: 2, otherTeam: 1, pos: 1000, hp: 300000, hpMax: 300000, abilityIndex: 3});
const far = mkUnit({team: 2, otherTeam: 1, pos: 200, hp: 300000, hpMax: 300000, abilityIndex: 4});
front.checkMove = (forward, dist) => {
  front.pos = Math.max(0, front.pos - dist);
  return dist;
};
let foes = [front, mid, far];

// 1. Opening scale & 7% HP->ATK
mundo.mundoStart();
assert.ok(Math.abs(mundo.getScale() - 1.12) < 1e-6);
assert.equal(mundo.mundoAttackBonus(), 7000);
assert.equal(mundo.getDamage(), 12000);

// 2. Control cost pre-4 stacks (including Lulu rangedPolymorph)
assert.equal(mundo.mundoInterceptControl('stun'), true);
assert.equal(mundo.hp, 90000);
assert.equal(mundo.rangedState106(mundo, 'rangedPolymorph', 2, {attack: 0.35}, true), false);
assert.equal(mundo.abilityState.rangedPolymorph, undefined);
assert.equal(mundo.hp, 81000);
mundo.hp = 90000;

// 3. Slam pre-4 stacks: heals, single target only, triggers Heartsteel (+5000 hpMax -> 105000)
assert.equal(mundo.mundoCast('corporate_mundo_slam', mundo.skill0), true);
assert.equal(mundo.abilityState.mundoStacks, 1);
assert.equal(mundo.hpMax, 105000);
assert.deepEqual(steelSounds, [GameMap.actionDelay]);
mundo.mundoAfterBasic(front, true);
mundo.mundoAfterBasic(mid, false);
assert.equal(steelSounds.length, 1);
assert.equal(front.pos, 1400);
assert.equal(mid.hp, 300000);
assert.ok(Math.abs(mundo.getScale() - 1.16) < 1e-6);

// 4. Stack 3 is still not Listed; 4 stacks -> Listed: 9.8% HP->ATK, zero CC cost, slam knocks back & splashes mid + procs Heartsteel on mid!
mundo.abilityState.mundoStacks = 3;
assert.equal(mundo.mundoListed(), false);
assert.equal(mundo.mundoAttackBonus(), int(105000 * 0.07));
mundo.abilityState.mundoStacks = 4;
assert.equal(mundo.mundoListed(), true);
battle.roundNum = 3;
assert.equal(mundo.mundoAttackBonus(), int(105000 * 0.098));
const preHp = mundo.hp;
assert.equal(mundo.mundoInterceptControl('root'), true);
assert.equal(mundo.rangedState106(mundo, 'rangedPolymorph', 2, {attack: 0.35}, true), false);
assert.equal(mundo.abilityState.rangedPolymorph, undefined);
assert.equal(mundo.hp, preHp);
assert.equal(mundo.mundoCast('corporate_mundo_slam', mundo.skill0), true);
assert.equal(front.pos, 800);
assert.ok(mid.hp < 300000);
assert.equal(far.hp, 300000);
// Front + mid both proc Heartsteel (+2 stacks: 4 -> 6, +10000 hpMax -> 115000)
assert.equal(mundo.abilityState.mundoStacks, 6);
assert.equal(steelSounds.length, 3);
assert.equal(mundo.hpMax, 115000);

// 5. Ult temp missing HP, basic hit bonus (inside passive ctx), & burn (inside passive ctx) + expiry
mundo.hp = 55000;
mundo.hpMax = 115000;
assert.equal(mundo.mundoCast('corporate_mundo_ult', mundo.skill1), true);
assert.equal(mundo.hpMax, 145000);
assert.equal(mundo.ap, 5000+int(145000*.098));
assert.ok(Math.abs(mundo.getScale() - (1.12 + 0.04 * 6 + 0.10)) < 1e-6);
const nearBefore = front.hp;
battle.roundNum = 5;
recordedContextKinds.length = 0;
mundo.mundoAfterBasic(front, true);
assert.ok(front.hp < nearBefore);
assert.equal(mundo.abilityState.mundoStacks, 7);
assert.equal(activeContexts.length, 0);
assert.ok(recordedContextKinds.some(e => e.passiveHit === front.abilityIndex));

recordedContextKinds.length = 0;
front.pos = 1400;
for (let i = 0; i < 4; i++) {
  mundo.abilitySerial++;
  mundo.mundoTurn();
}
assert.ok(recordedContextKinds.some(e => e.passiveHit === front.abilityIndex));
assert.equal(activeContexts.length, 0);
assert.equal(mundo.abilityState.mundoUlt, undefined);
assert.equal(mundo.hpMax, 120000);
assert.equal(mundo.hp, 120000);

// 6. Heartsteel target prioritization in checkAllAttack & mundoPickSlamTarget
const cdNear = mkUnit({team: 2, otherTeam: 1, pos: 1400, hp: 300000, hpMax: 300000, abilityIndex: 10});
const readyMid = mkUnit({team: 2, otherTeam: 1, pos: 1200, hp: 300000, hpMax: 300000, abilityIndex: 11});
const outRangeReady = mkUnit({team: 2, otherTeam: 1, pos: 900, hp: 300000, hpMax: 300000, abilityIndex: 12});
foes = [cdNear, readyMid, outRangeReady];
battle.roundNum = 10;
mundo.abilityState.mundoSteelCd = {'10': 12};
let attackedOrder = null;
mundo.attackAimList = (aims) => { attackedOrder = aims.slice(); };
mundo.pos = 1500;
const pickedBasic = mundo.checkAllAttack([cdNear, readyMid, outRangeReady], (a, b) => Math.abs(mundo.pos - a.pos) - Math.abs(mundo.pos - b.pos), -1);
assert.strictEqual(pickedBasic, readyMid);
assert.strictEqual(attackedOrder[0], readyMid);
assert.strictEqual(mundo.mundoPickSlamTarget(foes), readyMid);

// Taunt overrides Heartsteel prioritization
cdNear.buffs.taunt = true;
const pickedTaunt = mundo.checkAllAttack([cdNear, readyMid, outRangeReady], (a, b) => Math.abs(mundo.pos - a.pos) - Math.abs(mundo.pos - b.pos), -1);
assert.strictEqual(pickedTaunt, cdNear);
assert.strictEqual(mundo.mundoPickSlamTarget(foes), cdNear);
delete cdNear.buffs.taunt;

// All in-range foes on CD -> falls back to front-most
mundo.abilityState.mundoSteelCd = {'10': 12, '11': 12};
assert.strictEqual(mundo.mundoPickSlamTarget(foes), cdNear);

// 7. Reflect-kill inside Heartsteel must not resurrect Mundo or grant a stack
const beforeLethal = steelSounds.length;
battle.roundNum = 14;
mundo.mundoAfterBasic({...readyMid, hp:0}, true);
assert.equal(steelSounds.length, beforeLethal+1);
mundo.abilityState.mundoStacks = 7;
mundo.hpMax = 120000;
mundo.hp = 120000;
battle.roundNum = 15;
mundo.ftHit106 = () => { mundo.hp = 0; return true; };
assert.equal(mundo.mundoTryHeartsteel(front), true);
assert.equal(mundo.hp, 0);
assert.equal(mundo.abilityState.mundoStacks, 7);
assert.equal(mundo.hpMax, 120000);

// Sharing starts locally. The fourth hit is already a team-wide gain.
const localHolder=mkUnit({line:mundo.line,hp:4000,hpMax:5000});
const remoteHolder=mkUnit({line:1,hp:4000,hpMax:5000});
mundo.abilityState.mundoStacks=2;
mundo.hp=100000;
mundo.ftHit106=()=>true;
passiveAction.push(.2);
battle.getAliveList=()=>[mundo,localHolder,remoteHolder];
battle.roundNum=20;
mundo.mundoTryHeartsteel(front);
assert.deepEqual([localHolder.hp,localHolder.hpMax,remoteHolder.hp],[5000,6000,4000]);
battle.roundNum=22;
mundo.mundoTryHeartsteel(front);
assert.deepEqual([localHolder.hp,localHolder.hpMax,remoteHolder.hp],[6000,7000,5000]);

// 8. ftOpening106 initializes Senna's opening bond before any unit moves or dies
const lucian = mkUnit({team: 1, otherTeam: 2, line: 0, pos: 1400, avatarData: {id: 'A_1136_5'}, abilityIndex: 20});
const closerTank = mkUnit({team: 1, otherTeam: 2, line: 0, pos: 1480, avatarData: {id: 'A_1001_5'}, abilityIndex: 21});
const senna = mkUnit({
  team: 1, otherTeam: 2, line: 0, pos: 1500, avatarData: {id: 'A_1144_6'}, abilityIndex: 22,
  skillB: {skills: [['manual_ability', 'senna_soul', 1, '']]},
});
senna.skinBondNumber104 = (k) => k === 'senna_opening_bond' ? 1 : 0;
battle.getAliveList = (whichTeam) => whichTeam === 1 ? [senna, closerTank, lucian] : [];
senna.ftOpening106();
assert.strictEqual(senna.abilityState.sennaPartner, lucian);
'''


@unittest.skipUnless(NODE, 'Node is required for the actual ActionScript methods')
class CorporateMundoClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        avatar = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        game_map = (ROOT / 'client/src/stages/175_GameMap.as').read_text(encoding='utf-8')
        avatar = (avatar.replace('candidate:Avatar', 'candidate')
                .replace('stockAlly:Avatar', 'stockAlly')
                .replace('steelCandidate:Avatar', 'steelCandidate')
                .replace('readyCandidate:Avatar', 'readyCandidate'))
        avatar_methods = {
            'mundoSkill': ['skill', 'kind'],
            'mundoPassive': [],
            'mundoStacks': [],
            'mundoListed': [],
            'mundoScaleFactor': [],
            'mundoSyncScale': [],
            'mundoStart': [],
            'mundoAttackBonus': [],
            'mundoPanel107': [],
            'mundoInterceptControl': ['kind'],
            'rangedState106': ['target', 'key', 'rounds', 'data', 'debuff = false'],
            'mundoHeartsteelReady': ['target'],
            'mundoPickSlamTarget': ['laneFoes'],
            'mundoTryHeartsteel': ['target'],
            'mundoAfterBasic': ['target', 'hit'],
            'mundoCanCast': ['kind'],
            'mundoCast': ['kind', 'skill'],
            'mundoTurn': [],
            'checkAllAttack': ['param1', 'param2 = null', 'param3 = -1', 'param4 = false', 'param5 = -1',
                               'param6 = 1', 'param7 = 0', 'param8 = null', 'param9 = null', 'param10 = 1'],
            'findAimList': ['param1', 'param2 = null', 'param3 = -1', 'param4 = false'],
            'ftOpening106': [],
            'sennaOpening': [],
            'sennaSkill': ['skill', 'kind'],
            'getScale': [],
            's2Lane': ['friendly = false', 'order = "front"'],
            'abilityCandidates': ['whichTeam', 'lane', 'position', 'distance', 'maximum', 'heroOnly = false',
                                  'order = "nearest"', 'excluded = null', 'forward = false'],
            'abilityAllEnemies': [],
            'skillAreaRadius': ['value'],
        }
        map_methods = {'isEnd': ['param1 = -1']}
        cls.methods = dict(
            avatar={
                name: (params, translated(avatar, name)
                       .replace('(view:DisplayObject, nextScale:Number)', '(view, nextScale)')
                       .replace('function(a:Avatar,b:Avatar)', 'function(a,b)'))
                for name, params in avatar_methods.items()
            },
            map={name: (params, translated(game_map, name)) for name, params in map_methods.items()},
        )

    def test_client_mundo_methods_in_node(self):
        avatar_src = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        self.assertEqual(avatar_src.count('mundoAfterBasic('), 2)  # Definition + attackAimList normal basic path.
        self.assertIn('for each(var mundoVictim:Avatar in basicContext.hits)\n                      mundoAfterBasic(mundoVictim,true);', avatar_src)
        result = subprocess.run(
            [NODE, '-e', HARNESS],
            input=json.dumps(self.methods),
            capture_output=True, text=True, encoding='utf-8', timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_corporate_mundo_ranked_popups(self):
        from battle_engine import _native_skill_snapshot
        from corporate_mundo import AID, CAPTAIN, NORMAL, PASSIVE
        from gateway import load_game_config
        from test_skill_rank_growth_104 import translated as translate_skill
        from test_skill_tips_native import FIXTURE, translate

        cfg = load_game_config(ROOT / 'config/reconstruction/full-config.json')['cfg']
        hero = cfg['avatar'][AID]
        rows = {sid: cfg['skill'][sid] for sid in (NORMAL, CAPTAIN, PASSIVE)}
        cases = [(sid, lv, _native_skill_snapshot(cfg, sid, lv)['skills']) for sid in rows for lv in (1, 10)]
        data = json.dumps([AID, hero['tipTerms105'], rows, cases, NORMAL, CAPTAIN, PASSIVE])
        native = (ROOT / 'client/src/stages/139_SkillSet.as').read_text('utf-8')
        script = FIXTURE.replace('/*METHODS*/', translate()) + '''
const [aid,terms,rows,casesToCheck,q,r,p]=DATA;
const pl=[]; pl[10]=q; pl[11]=r; pl[13]=p;
GlobalData.$mConfig_avatar[aid]={tipTerms105:terms,pl};
Object.assign(GlobalData.$mConfig_skill,rows);
for(const [sid,lv,skills] of casesToCheck){
 const row=rows[sid], panel=skill(sid,row.info,row.pl[0],row.pl[1],lv===1?null:aid);
 Object.assign(panel,{lv,skills,isSuper:false});
 panel.getInfo=function(){with(this){RANK_BODY}};
 const text=panel.getInfoDetails(), html=methods.formatTip105(text);
 assert.ok(text.startsWith('{准备:'+row.pl[0]+'  冷却:'+row.pl[1]+'}\\n'));
 assert.ok(!text.includes('{rank:') && !row.info.includes('{rank:'));
 assert.ok(!text.includes('AOE') && !text.includes('《') && !text.includes('》'));
 assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105, text);
 if(sid===q){
  const [heal,atk,hp]=lv===1?['8%','120%','16.8%']:['16%','240%','33.6%'];
  assert.ok(text.includes('回复自身'+heal+'最大生命'));
  assert.ok(text.includes(atk+'攻击力＋'+hp+'自身最大生命'));
  assert.ok(html.includes('<font color="#ff7a59">心之钢</font>'));
  assert.ok(html.includes('<font color="#ffd86b">彻底上市</font>'));
 }
 if(sid===p){
  assert.ok(text.includes('\\n\\n[心之钢：') && text.includes('[彻底上市：'));
  assert.ok(html.includes('<font color="#ff7a59">心之钢</font>'));
  assert.ok(html.includes('<font color="#ffd86b">彻底上市</font>'));
 }
}
'''.replace('DATA', data).replace('RANK_BODY', translate_skill(native, 'getLevelInfo'))
        result = subprocess.run([NODE], input=script, text=True, encoding='utf-8', capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
