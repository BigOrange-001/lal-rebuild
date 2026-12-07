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
const Tools = {toInt: v => int(Number(Number(v).toFixed(5)))};
const GameMapLayer = {isFastest: true, gl: {delayCall: () => {}, addTween: () => {}}};
const GameMapConfig = {LINE_POS: 3000};
const GlobalData = {$mConfig_simple: {skill_effect_radius_scale: 1}};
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
const GameMap = {currentMap: battle, actionDelay: 0};

function mkUnit(props) {
  const u = Object.assign({
    hp: 100000, hpMax: 100000, ap: 5000, dePh: 0, deMa: 0,
    team: 1, otherTeam: 2, line: 0, pos: 1500, offset: 0,
    buffs: {}, abilityState: {}, abilitySerial: 0, abilityIndex: 1,
    isBoss: false, isManualSummonUnit: false, camilleWild: false,
    initializingFightAttributes: false,
    fightRes: {scaleX: 1, scaleY: 1},
    heroFx106() {}, queueVitalBar104() {}, removeBuff() {},
    getType() { return 1; },
  }, props);
  attach(u, avatar);
  return u;
}

const passiveAction = ['manual_ability', 'corporate_mundo_passive', 1, '', 1.12, 0.04, 1.55, 0.05, 0.07, 5, 0.08, 0.05, 2, 0.10];
const slamAction = ['manual_ability', 'corporate_mundo_slam', 1, '', 0.08, 0.20, 5, 1.20, 0.12, 0.05, 0.40, 600, 300, 0.75];
const ultAction = ['manual_ability', 'corporate_mundo_ult', 1, '', 0.50, 0.16, 0.10, 3, 0.12, 0.25, 5, 0.10, 350, 0.08, 0.06];

const mundo = mkUnit({
  team: 1, otherTeam: 2, pos: 1500,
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
  const dmg = rawOverride >= 0 ? int(rawOverride) : int(mundo.getDamage() * ratio);
  target.hp = Math.max(0, target.hp - dmg);
  return true;
};
mundo.getDamage = () => mundo.ap + mundo.mundoAttackBonus();

const front = mkUnit({team: 2, otherTeam: 1, pos: 1400, hp: 300000, hpMax: 300000, abilityIndex: 2});
const mid = mkUnit({team: 2, otherTeam: 1, pos: 1000, hp: 300000, hpMax: 300000, abilityIndex: 3});
const far = mkUnit({team: 2, otherTeam: 1, pos: 200, hp: 300000, hpMax: 300000, abilityIndex: 4});
front.checkMove = (forward, dist) => {
  front.pos = Math.max(0, front.pos - dist);
  return dist;
};
const foes = [front, mid, far];

// 1. Opening scale & 5% HP->ATK
mundo.mundoStart();
assert.ok(Math.abs(mundo.getScale() - 1.12) < 1e-6);
assert.equal(mundo.mundoAttackBonus(), 5000);
assert.equal(mundo.getDamage(), 10000);

// 2. Control cost pre-5 stacks
assert.equal(mundo.mundoInterceptControl('stun'), true);
assert.equal(mundo.hp, 90000);

// 3. Slam pre-5 stacks: heals, single target only, triggers Heartsteel (+5000 hpMax -> 105000)
assert.equal(mundo.mundoCast('corporate_mundo_slam', mundo.skill0), true);
assert.equal(mundo.abilityState.mundoStacks, 1);
assert.equal(mundo.hpMax, 105000);
assert.equal(front.pos, 1400);
assert.equal(mid.hp, 300000);
assert.ok(Math.abs(mundo.getScale() - 1.16) < 1e-6);

// 4. Reach 5 stacks -> Listed: 7% HP->ATK, zero CC cost, slam knocks back & splashes mid
mundo.abilityState.mundoStacks = 5;
battle.roundNum = 3;
assert.equal(mundo.mundoAttackBonus(), int(105000 * 0.07));
const preHp = mundo.hp;
assert.equal(mundo.mundoInterceptControl('root'), true);
assert.equal(mundo.hp, preHp);
assert.equal(mundo.mundoCast('corporate_mundo_slam', mundo.skill0), true);
assert.equal(front.pos, 800);
assert.ok(mid.hp < 300000);
assert.equal(far.hp, 300000);

// 5. Ult temp missing HP, basic hit bonus, & expiry
mundo.hp = 50000;
mundo.hpMax = 110000;
assert.equal(mundo.mundoCast('corporate_mundo_ult', mundo.skill1), true);
assert.equal(mundo.hpMax, 140000);
assert.ok(Math.abs(mundo.getScale() - (1.12 + 0.04 * 6 + 0.10)) < 1e-6);
const nearBefore = front.hp;
battle.roundNum = 5;
mundo.mundoAfterBasic(front, true);
assert.ok(front.hp < nearBefore);
assert.equal(mundo.abilityState.mundoStacks, 7);
for (let i = 0; i < 4; i++) {
  mundo.abilitySerial++;
  mundo.mundoTurn();
}
assert.equal(mundo.abilityState.mundoUlt, undefined);
assert.equal(mundo.hpMax, 115000);
assert.equal(mundo.hp, 115000);

// 6. Reflect-kill inside Heartsteel must not resurrect Mundo or grant a stack
battle.roundNum = 10;
mundo.ftHit106 = () => { mundo.hp = 0; return true; };
assert.equal(mundo.mundoTryHeartsteel(front), true);
assert.equal(mundo.hp, 0);
assert.equal(mundo.abilityState.mundoStacks, 7);
assert.equal(mundo.hpMax, 115000);
'''


@unittest.skipUnless(NODE, 'Node is required for the actual ActionScript methods')
class CorporateMundoClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        avatar = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        game_map = (ROOT / 'client/src/stages/175_GameMap.as').read_text(encoding='utf-8')
        avatar_methods = {
            'mundoSkill': ['skill', 'kind'],
            'mundoPassive': [],
            'mundoStacks': [],
            'mundoListed': [],
            'mundoScaleFactor': [],
            'mundoSyncScale': [],
            'mundoStart': [],
            'mundoAttackBonus': [],
            'mundoInterceptControl': ['kind'],
            'mundoTryHeartsteel': ['target'],
            'mundoAfterBasic': ['target', 'hit'],
            'mundoCanCast': ['kind'],
            'mundoCast': ['kind', 'skill'],
            'mundoTurn': [],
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
GlobalData.$mConfig_avatar[aid]={tipTerms105:terms};
Object.assign(GlobalData.$mConfig_skill,rows);
for(const [sid,lv,skills] of casesToCheck){
 const row=rows[sid], panel=skill(sid,row.info,row.pl[0],row.pl[1],aid);
 Object.assign(panel,{lv,skills,isSuper:false});
 panel.getInfo=function(){with(this){RANK_BODY}};
 const text=panel.getInfoDetails(), html=methods.formatTip105(text);
 assert.ok(text.startsWith('{准备:'+row.pl[0]+'  冷却:'+row.pl[1]+'}\\n'));
 assert.ok(!text.includes('{rank:') && !row.info.includes('{rank:'));
 assert.ok(!text.includes('AOE') && !text.includes('《') && !text.includes('》'));
 assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105, text);
 if(sid===q){
  const [heal,atk,hp]=lv===1?['8%','120%','12%']:['14%','200%','22%'];
  assert.ok(text.includes('回复自身'+heal+'最大生命'));
  assert.ok(text.includes(atk+'攻击力＋'+hp+'自身最大生命'));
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
