"""Exercise Rune Wars Volibear's actual client AS3 methods in Node."""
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
const HFX_E_HIT106 = .47;
const Tools = {
  toInt: v => int(Number(Number(v).toFixed(5))),
  sortVector: (vec, fn) => typeof fn === 'function' ? vec.slice().sort(fn) : vec.slice(),
};
const GameMapLayer = {isFastest: true, gl: {delayCall: () => {}, addTween: () => {}}};
const GameMapConfig = {LINE_POS: 3000};
const GlobalData = {$mConfig_simple: {skill_effect_radius_scale: 1}};
const activeContexts = [];
const recordedContexts = [];
const attach = (target, methods) => {
  for (const [name, [params, body]] of Object.entries(methods)) {
    target[name] = new Function(...params, `with (this) { ${body} }`);
  }
};
const battle = {
  winnerList: [0, 0],
  roundNum: 0,
  getAliveList(whichTeam) { return whichTeam === 1 ? [voli] : foes; },
};
attach(battle, map);
const GameMap = {currentMap: battle, currentAvatar: null, actionDelay: 0};

function mkUnit(props) {
  const u = Object.assign({
    hp: 92702, hpMax: 92702, ap: 6407, dePh: 6135, deMa: 6135, range: 350,
    team: 1, otherTeam: 2, line: 0, pos: 1800, offset: 0,
    avatarData: {id: 'A_1112_6'},
    skill0: null, skill1: null, skill2: null, skillB: null,
    buffs: {}, abilityState: {}, abilitySerial: 0, abilityIndex: 1,
    isBoss: false, isManualSummonUnit: false, camilleWild: false,
    initializingFightAttributes: false, manualFocusTarget: null,
    fightRes: {scaleX: 1, scaleY: 1},
    resolveAreaImpact106(targets, impact) { targets.forEach(impact, this); },
    heroFx106() {}, heroQueueSound106() {}, queueVitalBar104() {}, queueRangePreview() {},
    rakanAid() {},
    ftcTauntTarget106() { return null; },
    mundoInterceptControl() { return false; },
    s2AnnieImmune() { return false; },
    abyssOrigin104: '',
    getType() { return 1; },
    getEffectiveActionType() { return 1; },
    getScale() { return 1 * (this.voliScaleFactor ? this.voliScaleFactor() : 1); },
    getDePh() { return this.voliDefense ? this.voliDefense(this.dePh) : this.dePh; },
    getDeMa() { return this.voliDefense ? this.voliDefense(this.deMa) : this.deMa; },
    getDamage() { return this.ap + (this.voliAttackBonus ? this.voliAttackBonus() : 0); },
    getRange() {
      if (this.abilityState && this.abilityState.voliInfiniteRange) return GameMapConfig.LINE_POS;
      return this.range;
    },
    shieldValue104() { return this.buffs.shield ? this.buffs.shield.value : 0; },
    addBuff(kind, round, value = 0) {
      if (this.voliInterceptControl && this.voliInterceptControl(kind)) return;
      if (this.abilityState && this.abilityState.voliNoShieldUntil != null &&
          this.abilitySerial <= int(this.abilityState.voliNoShieldUntil) &&
          (kind === 'shield' || kind.indexOf('yasuoShield104_') === 0)) return;
      this.buffs[kind] = {round, value};
    },
    removeBuff(kind) { delete this.buffs[kind]; },
  }, props);
  u.beginAbilityAttack = (owner, kind) => {
    const ctx = {owner, kind};
    activeContexts.push(ctx);
    recordedContexts.push(kind);
    return ctx;
  };
  u.endAbilityAttack = (ctx) => {
    const idx = activeContexts.indexOf(ctx);
    if (idx >= 0) activeContexts.splice(idx, 1);
  };
  u.currentAbilityAttack = () => activeContexts[activeContexts.length - 1] || null;
  attach(u, avatar);
  return u;
}

const passiveAction = ['manual_ability', 'rune_wars_volibear_passive', 1, '', 1.08, 1.60, 2, 0.50, 0.45, 4, 1, 300, 1, 150, 0.40, 0.40, 2.50];
const slamAction = ['manual_ability', 'rune_wars_volibear_slam', 1, '', 2.00, 0.10, 0.60, 200, 450, 3, 2.40, 0.80, 0.24];
const ultAction = ['manual_ability', 'rune_wars_volibear_ult', 1, '', 3, 1.00, 0.25, 1.30, 400, 1.80, 1.40, 500, 2, 2];

const voli = mkUnit({
  team: 1, otherTeam: 2, pos: 1800,
  avatarData: {id: 'A_1809_6'},
  skillB: {skills: [passiveAction]},
  skill0: {skills: [slamAction]},
  skill1: {skills: [ultAction]},
});
const lastShieldMults = [];
const arcs = [];
voli.heroFx106 = (kind, target, extra) => {
  if(kind==='e:achain') arcs.push([extra.from.abilityIndex,target.abilityIndex]);
};
voli.ftHit106 = (target, ratio, kind, effect, bonus, rawOverride) => {
  const ctx = voli.currentAbilityAttack();
  const mult = (ctx && Number(ctx.voliShieldMult) > 1) ? Number(ctx.voliShieldMult) : 1;
  if (mult > 1) lastShieldMults.push({target: target.abilityIndex, mult});
  const raw = rawOverride >= 0 ? int(rawOverride) : int(voli.getDamage() * ratio);
  if (target.buffs.shield && target.buffs.shield.value > 0) {
    const absorb = Math.min(target.buffs.shield.value, int(raw * mult));
    target.buffs.shield.value -= absorb;
    if (target.buffs.shield.value <= 0) delete target.buffs.shield;
    const rem = Math.max(0, raw - Math.ceil(absorb / mult));
    target.hp = Math.max(0, target.hp - rem);
  } else {
    target.hp = Math.max(0, target.hp - raw);
  }
  return true;
};
voli.abilityControl = (target, kind, duration) => {
  if (target.voliInterceptControl && target.voliInterceptControl(kind)) return;
  target.addBuff(kind, duration);
};

const f1 = mkUnit({team: 2, otherTeam: 1, pos: 1200, hp: 100686, hpMax: 100686, dePh: 4800, deMa: 5125, abilityIndex: 2});
const f2 = mkUnit({team: 2, otherTeam: 1, pos: 950, hp: 100686, hpMax: 100686, dePh: 4800, deMa: 5125, abilityIndex: 3});
const f3 = mkUnit({team: 2, otherTeam: 1, pos: 50, hp: 100686, hpMax: 100686, dePh: 4800, deMa: 5125, abilityIndex: 4});
for (const f of [f1, f2, f3]) {
  f.checkMove = (forward, dist) => {
    f.pos = Math.max(0, f.pos - dist);
    return dist;
  };
}
const foes = [f1, f2, f3];

// 1. Opening scale, shield, +50% shielded dual-resist, +45% dual-resist->ATK
voli.voliStart();
voli.voliOpening();
assert.ok(Math.abs(voli.getScale() - 1.08) < 1e-6);
assert.ok(voli.shieldValue104() > 0);
assert.equal(voli.getDePh(), int(6135 * 1.5));
assert.equal(voli.voliAttackBonus(), int((voli.getDePh() + voli.getDeMa()) * 0.45));

// 2. Slam ignores root, pursues 475 -> 2-turn stun, short chain hits f1+f2 (not f3), 250% shield mult
voli.abilityState.root = true;
f2.addBuff('shield', 2, 50000);
lastShieldMults.length = 0;
assert.equal(voli.voliCast('rune_wars_volibear_slam', voli.skill0), true);
assert.equal(voli.pos, 1325);
assert.equal(f1.buffs.stun.round, 2);
assert.ok(lastShieldMults.some(e => e.target === 3 && e.mult === 2.5));
assert.equal(f3.hp, 100686);
assert.equal(voli.abilityState.voliSurge, 1);
assert.deepEqual(arcs, [[voli.abilityIndex,f1.abilityIndex],[f1.abilityIndex,f2.abilityIndex]]);

// 3. 2nd bite on wounded f1 deals high burst (>50% HP); 4 stacks chains across entire lane to f3
f1.hp = f1.hpMax;
voli.pos = 1800;
assert.equal(voli.voliCast('rune_wars_volibear_slam', voli.skill0), true);
assert.ok(f1.hpMax - f1.hp > f1.hpMax * 0.5);
voli.abilityState.voliSurge = 4;
const f3Before = f3.hp;
assert.equal(voli.voliCast('rune_wars_volibear_slam', voli.skill0), true);
assert.ok(f3.hp < f3Before);

// 4. Ult grants +100% dual-resist, 25% DR, 1.30x scale, unstoppable (blocks stun & Lulu rangedPolymorph),
// knocks back ALL hit foes 500, applies 2-turn anti-shield, grants infinite range & basic lightning chain
f1.hp = f1.hpMax;
f2.hp = f2.hpMax;
f1.pos = 1200;
f2.pos = 950;
assert.equal(voli.voliCast('rune_wars_volibear_ult', voli.skill1), true);
assert.ok(Math.abs(voli.getScale() - 1.30) < 1e-6);
assert.equal(voli.getDePh(), int(6135 * 2.5));
assert.equal(voli.voliIncoming(10000, 1, ''), 7500);
assert.equal(voli.getRange(), 3000);
assert.equal(f1.pos, 700);
assert.equal(f2.pos, 450);

// Anti-shield blocks new shield
f1.addBuff('shield', 2, 10000);
assert.equal(f1.buffs.shield, undefined);

for (const kind of ['weak', 'stun', 'silence', 'root', 'push', 'pull']) {
  assert.equal(voli.voliInterceptControl(kind), true);
}
for (const kind of ['sunder', 'camille_wild']) {
  assert.equal(voli.voliInterceptControl(kind), false);
}
assert.equal(voli.rangedState106(voli, 'rangedPolymorph', 2, {attack: 0.35}, true), true);
delete voli.abilityState.rangedPolymorph;

// Camille's transformation suppresses the extra chain without clearing existing surge stacks.
voli.camilleWild = true;
const transformedStacks = voli.voliSurge();
assert.ok(transformedStacks > 0);
const transformedTargetHP = f1.hp;
recordedContexts.length = 0;
voli.voliAfterBasic(f1, true);
assert.equal(f1.hp, transformedTargetHP);
assert.equal(voli.voliSurge(), transformedStacks);
assert.deepEqual(recordedContexts, []);
voli.camilleWild = false;

// A basic hit during the remaining ult resumes the lightning chain.
recordedContexts.length = 0;
const f1PreBasic = f1.hp;
voli.voliAfterBasic(f1, true);
assert.ok(f1.hp < f1PreBasic);
assert.ok(recordedContexts.includes('passive'));
assert.equal(activeContexts.length, 0);

for (let i = 0; i < 2; i++) {
  voli.abilitySerial++;
  voli.voliTurn();
}
assert.equal(voli.voliUnstoppable(), true);
voli.abilitySerial++;
voli.voliTurn();
assert.equal(voli.voliUnstoppable(), false);
assert.equal(voli.voliInterceptControl('root'), false);
assert.equal(voli.voliInterceptControl('pull'), false);
assert.equal(voli.voliIncoming(10000, 1, ''), 7500);
assert.ok(Math.abs(voli.getScale() - 1.30) < 1e-6);
voli.abilitySerial++;
voli.voliTurn();
assert.equal(voli.abilityState.voliUlt, undefined);
assert.equal(voli.abilityState.voliInfiniteRange, undefined);
assert.equal(voli.getRange(), 350);
assert.ok(Math.abs(voli.getScale() - 1.08) < 1e-6);

GameMapLayer.isFastest=false;
GameMap.actionDelay=1;
for(const enemy of foes) enemy.hp=enemy.hpMax;
voli.abilityState.voliSurge=4;
const launches=[],contacts=[],sounds=[];
voli.heroFx106=(kind,target,extra)=>{
  assert.equal(kind,'e:achain');assert.equal(extra.soundHandled,true);
  launches.push(GameMap.actionDelay+extra.delay);
};
voli.heroQueueSound106=(key,at)=>{assert.equal(key,'r:chain');sounds.push(at);};
voli.ftHit106=(target,ratio,kind,fx)=>{assert.equal(fx,TIMED_HIT_FX106);if(ratio)contacts.push(GameMap.actionDelay);return true;};
voli.voliLightningChain(f1);
assert.equal(launches.length,3);
launches.forEach((at,i)=>{
  assert.ok(Math.abs(at-(1+.08*i))<1e-8);
  assert.ok(Math.abs(contacts[i]-at-HFX_E_HIT106)<1e-8);
  assert.equal(sounds[i],contacts[i]);
});
'''


@unittest.skipUnless(NODE, 'Node is required for the actual ActionScript methods')
class RuneWarsVolibearClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        avatar = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        game_map = (ROOT / 'client/src/stages/175_GameMap.as').read_text(encoding='utf-8')
        avatar_methods = {
            'voliSkill': ['skill', 'kind'],
            'voliPassive': [],
            'voliSurge': [],
            'voliUltActive': [],
            'voliScaleFactor': [],
            'voliSyncScale': [],
            'voliStart': [],
            'voliOpening': [],
            'voliGrantShield': [],
            'voliBlocksShield': [],
            'voliDefense': ['value'],
            'voliAttackBonus': [],
            'voliIncoming': ['amount', 'kind', 'dotKind'],
            'voliUnstoppable': [],
            'voliInterceptControl': ['kind'],
            'voliLightningChain': ['primary'],
            'voliAfterBasic': ['target', 'hit'],
            'voliCanCast': ['kind'],
            'voliCast': ['kind', 'skill'],
            'voliTurn': [],
            'rangedState106': ['target', 'key', 'rounds', 'data', 'debuff = false'],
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
                       .replace('function(a:Avatar,b:Avatar)', 'function(a,b)')
                       .replace(':Avatar', ''))
                for name, params in avatar_methods.items()
            },
            map={name: (params, translated(game_map, name)) for name, params in map_methods.items()},
        )

    def test_client_volibear_methods_in_node(self):
        avatar_src = (ROOT / 'client/src/stages/137_Avatar.as').read_text(encoding='utf-8')
        self.assertEqual(avatar_src.count('voliAfterBasic('), 2)
        self.assertIn('for each(var voliVictim:Avatar in basicContext.hits)\n                      voliAfterBasic(voliVictim,true);', avatar_src)
        result = subprocess.run(
            [NODE, '-e', HARNESS],
            input=json.dumps(self.methods),
            capture_output=True, text=True, encoding='utf-8', timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_volibear_ranked_popups(self):
        from battle_engine import _native_skill_snapshot
        from gateway import load_game_config
        from rune_wars_volibear import AID, CAPTAIN, NORMAL, PASSIVE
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
 assert.ok(!text.includes('《') && !text.includes('》'));
 assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105, sid+' lv'+lv+' exceeded budget:\\n'+text);
 if(sid===q){
  const [b1,wAtk,wDef,wHp]=lv===1?['100%','120%','40%','12%']:['200%','240%','80%','24%'];
  assert.ok(text.includes('造成'+b1+'攻击力物理伤害'));
  assert.ok(text.includes(wAtk+'攻击力＋'+wDef+'双抗之和＋'+wHp+'目标最大生命'));
  assert.ok(html.includes('<font color="#ff7a59">创伤</font>'));
  assert.ok(html.includes('<font color="#60d5ff">雷涌</font>'));
 }
 if(sid===r){
  assert.ok(text.startsWith('{准备:1  冷却:4}'));
  assert.ok(text.includes('不可阻挡持续2回合') && text.includes('免疫虚弱、眩晕、沉默、定身、击退、拉拽'));
  assert.ok(html.includes('<font color="#ffd86b">禁盾</font>'));
 }
 if(sid===p){
  assert.ok(html.includes('<font color="#60d5ff">雷涌</font>'));
 }
}
'''.replace('DATA', data).replace('RANK_BODY', translate_skill(native, 'getLevelInfo'))
        result = subprocess.run([NODE], input=script, text=True, encoding='utf-8', capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
