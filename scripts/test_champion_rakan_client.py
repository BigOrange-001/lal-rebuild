"""Execute the client's Rakan methods against a minimal native combat fixture."""

import json
import re
import subprocess
import unittest

from test_avatar_passive import NODE, ROOT
from test_summon_panel_103_client import translated


HARNESS = r'''
const assert = require('node:assert/strict');
const {methods, actions, power, debuffs} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const int = Math.trunc, Tools = {toInt: int}, TIMED_HIT_FX106 = 'hit';
int.MAX_VALUE = 2147483647;
const RAKAN_SHIELD = 'rakanShield', RAKAN_SHIELD_PREFIX = RAKAN_SHIELD + '_';
const Buff = {LIST_DEBUFF: debuffs};
let seq = 0;
const layers = u => Object.values(u.buffs).filter(b => b.type === 'shield');
const GlobalData = {$mConfig_simple: {power}}, DisplayTools = {getAttrs() {}};
const beginAbilityAttack = () => ({}), endAbilityAttack = () => {};
const map = {
  roster: [[], [], []], roundNum: 0,
  getAliveList(team) { return this.roster[team]; },
  getFinalPos(team, lane, pos) {
    const foes = this.roster[3 - team].filter(u => u.line === lane && u.hp > 0).map(u => u.pos);
    return team === 1 ? Math.min(3000, Math.max(Math.max(0, ...foes) + 200, pos))
                      : Math.max(0, Math.min(Math.min(3000, ...foes) - 200, pos));
  },
};
const GameMap = {currentMap: map, actionDelay: 0};
const GameMapLayer = {isFastest: false};
const hits = [], heals = [], effects = [];
function checkWave(kind) {
  const impact = effects.find(e => e.kind === kind);
  const bloom = effects.find(e => e.kind === 'p:bloom');
  const audible = effects.filter(e => e.sound).map(e => e.sound);
  assert.deepEqual(audible, ['p:dash', 'p:gather', kind, 'p:return', 'p:bloom']);
  assert.ok(impact.at > effects.find(e => e.kind === 'p:gather').at);
  assert.deepEqual(hits.splice(0), [impact.at, impact.at]);
  assert.ok(bloom.at > impact.at);
  assert.deepEqual(heals.splice(0), [bloom.at, bloom.at]);
  effects.length = 0;
}
const GameMapConfig = {sideOffset: 100};
function unit(team, line, pos, props = {}) {
  const u = Object.assign({
    team, otherTeam: 3 - team, line, pos, hp: 20000, hpMax: 20000, ap: 2000, range: 350,
    offset: 0, abilityIndex: map.roster[team].length, skin2: {}, abilityState: {}, buffs: {}, skillB: null,
    camilleWild: false, isManualSummonUnit: false, abyssDots104: null, battleForm: null,
    getDamage() { return this.ap; }, getDePh() { return 1000; }, getDeMa() { return 1000; },
    getRange() { return this.range; }, getType() { return 1; }, ftCastInterrupted106() { return false; },
    heroSkillOutputRate104() { return 1; }, abilityFeedback() {},
    skinBondNumber104(key) { return key === 'summit_feather' && this.summit ? 1 : 0; },
    parallelVisualBatches: [], currentAbilityAttack() { return null; },
    heroFx106(kind, target, options) {
      effects.push({kind, at: GameMap.actionDelay, sound: !options?.soundHandled && (options?.soundKey || kind)});
    },
    reline(lane, pos, offset, a, b, forced) {
      if (forced && this.unstoppable) return;
      this.line = lane;
      this.pos = map.getFinalPos(this.team, lane, pos);
      this.offset = offset ?? 0;
    },
    checkMove(forward, n) { this.reline(this.line, this.pos + (this.team === 1 ? -n : n)); return .3; },
    addBuff(kind, round, value) {
      const id = ++seq;
      const key = kind === RAKAN_SHIELD ? RAKAN_SHIELD_PREFIX + id : kind;
      this.buffs[key] = {type: kind === RAKAN_SHIELD ? 'shield' : kind, seq: id, round, value};
    },
    removeBuff(kind) { delete this.buffs[kind]; },
    ftHit106(target, ratio, kind, effect, bonus, raw) { hits.push(GameMap.actionDelay); GameMap.actionDelay += .15; target.hp -= raw; },
    abilityControl(target, kind, round, value) { target.addBuff(kind, round, value); },
    injured(heal) { heals.push(GameMap.actionDelay); GameMap.actionDelay += .12; this.hp = Math.min(this.hpMax, this.hp + heal); },
    addPurifyCharges() {
      if (!this.cancelEarliestDebuff106()) this.addBuff('purify', 0, 1);
    },
  }, props);
  for (const [name, [args, body]] of Object.entries(methods))
    u[name] = new Function(args, 'with(this){' + body + '}');
  map.roster[team].push(u);
  return u;
}

const [normal, ultimate, passive] = actions.map(action => ({skills: [action]}));
const owner = unit(1, 0, 2400, {skillB: passive});
const local = unit(1, 0, 2300);
const remote = unit(1, 1, 2600, {hp: 7000});
const front = unit(2, 0, 1200, {ap: 10000});
const ranged = unit(2, 0, 400, {range: 550});
const core = unit(2, 1, 1150, {hp: 200000, hpMax: 200000, unstoppable: true});
const rear = unit(2, 1, 130, {range: 500});
owner.battleForm = {id: 'spec2'};
assert.equal(owner.rakanCastTarget('entrance'), local);
owner.battleForm = {id: 'spec1'};
assert.equal(owner.rakanCastTarget('entrance'), front);
owner.battleForm = null;
owner.rakanGrantFeather();
owner.rakanGrantFeather();
assert.deepEqual(layers(owner).map(s => s.value), [5200, 5200]);
assert.equal(owner.rakanExecute('entrance', normal), true);
checkWave('p:entrance');
assert.notEqual(owner.offset, local.offset);
assert.equal(ranged.pos, 1250);
assert.equal(ranged.buffs.curse.round, 1);
assert.equal(layers(local)[0].value, 3600);
assert.equal(remote.hp, 7000);
assert.equal(owner.rakanCastTarget('quickness'), core);
assert.equal(owner.rakanExecute('quickness', ultimate), true);
checkWave('p:quickness');
assert.equal(owner.line, 1);
assert.equal(core.pos, 1150);
assert.equal(rear.pos, 1200);
assert.equal(rear.buffs.silence.round, 2);
assert.equal(front.buffs.charm, undefined);
assert.ok(core.rakanCharmed());
core.buffs.charm.round = 0;
assert.equal(Boolean(core.rakanCharmed()), false);
assert.equal(core.rakanIncoming(100, 2, ''), 125);
core.addPurifyCharges();
assert.equal(core.buffs.charm, undefined);
assert.equal(core.rakanIncoming(100, 2, ''), 100);
assert.equal(owner.rakanDodgePoints(), 40);
owner.camilleWild = true;
assert.equal(owner.rakanDodgePoints(), 15);
assert.equal(owner.rakanIncoming(100, 2, ''), 100);
owner.camilleWild = false;
assert.equal(owner.rakanIncoming(100, 2, ''), 75);

remote.addBuff('stun', 1, 0);
remote.rakanAid();
assert.deepEqual(effects.map(e => [e.kind, e.sound]), [['p:return', 'p:aid']]);
assert.equal(remote.buffs.stun, undefined);
assert.deepEqual(layers(remote).map(s => s.value), [6600, 4800]);
const [oldShield, newShield] = layers(remote);
newShield.round = 1; // Even the earlier expiration never puts the new shield first.
assert.equal(remote.absorbShieldDamage(7000, 1), 0);
assert.equal(oldShield.value, 0);
assert.equal(newShield.value, 4400);
remote.addBuff('stun', 1, 0);
remote.rakanAid();
assert.ok(remote.buffs.stun);

map.roundNum++;
owner.summit = true;
remote.rakanAid();
assert.deepEqual(layers(remote).slice(-2).map(s => s.value), [4800, 5200]);
assert.equal(remote.buffs.stun, undefined);

// A third enemy needs a longer pull. All three receipts must wait for it.
map.roster = [[], [], []];
const solo = unit(2, 0, 300, {skillB: passive});
unit(1, 0, 1500);
unit(1, 0, 1760);
unit(1, 0, 2600, {range: 600});
effects.length = 0;
assert.ok(solo.rakanExecute('entrance', normal));
const pullAt = effects.find(e => e.kind === 'p:gather').at;
const contactAt = effects.find(e => e.kind === 'p:entrance').at;
assert.ok(Math.abs(contactAt - pullAt - .3) < 1e-8);
assert.deepEqual(hits.splice(0), [contactAt, contactAt, contactAt]);
assert.equal(effects.some(e => e.kind === 'p:return'), false);
assert.equal(heals.length, 1);
assert.equal(solo.parallelVisualBatches.length, 0);
effects.length = 0;
solo.ftCastInterrupted106 = () => true;
assert.ok(solo.rakanExecute('entrance', normal));
assert.equal(hits.length, 0);
assert.equal(effects.length, 0);
'''


@unittest.skipUnless(NODE, 'Node is required for actual ActionScript methods')
class ChampionRakanClientTests(unittest.TestCase):
    def test_native_rakan_methods(self):
        from champion_rakan import SKILLS
        from gateway import load_game_config

        cfg = load_game_config(ROOT / 'config/reconstruction/full-config.json')['cfg']
        source = (ROOT / 'client/src/stages/137_Avatar.as').read_text('utf-8')
        arguments = {
            'specializationIndex': '', 'hasSpecialization': 'index',
            'rakanAction': 'skill,ability', 'rakanCharmed': '', 'rakanFreeToAct': '', 'rakanDodgePoints': '',
            'rakanIncoming': 'amount,kind,dotKind', 'rakanAmount': 'health,attack', 'rakanGrantFeather': 'recipient=null',
            'rakanHero': 'unit', 'rakanAllies': '', 'rakanLowerHp': 'unit,current', 'rakanRetreat': 'ally,soundKey=null',
            'rakanGlide': 'lane,destination,side,kind,duration,soundKey=null',
            'resolveAreaImpact106': 'targets,resolve', 'beginParallelVisualBatch': '',
            'setParallelVisualWave': 'batch,wave,step=.15', 'endParallelVisualBatch': 'batch',
            'rakanAid': 'before=-1', 'rakanCastTarget': 'ability', 'rakanExecute': 'ability,skill',
            'absorbShieldDamage': 'amount,factor', 'cancelEarliestDebuff106': '',
        }
        methods = {name: (args, translated(source, name).replace('function(a:Avatar,b:Avatar)', 'function(a,b)')
                          .replace('function(a:String,b:String)', 'function(a,b)'))
                   for name, args in arguments.items()}
        buff_source = (ROOT / 'client/src/stages/140_Buff.as').read_text('utf-8')
        debuffs = json.loads(re.search(r'LIST_DEBUFF:Array = (\[[^\n]+\]);', buff_source)[1])
        result = subprocess.run(
            [NODE, '-e', HARNESS], input=json.dumps({
                'methods': methods, 'actions': [cfg['skill'][sid]['skill'][0] for sid in SKILLS],
                'power': cfg['system_simple']['power'], 'debuffs': debuffs,
            }), capture_output=True, text=True, encoding='utf-8', timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
