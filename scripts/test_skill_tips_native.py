"""Run the actual skill popup layout methods (skill_tips_105.aspart) under Node with stubs."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'server')]
from test_skin_revision_native_104 import balanced
from test_dragonmancer_kaisa_native import strip_as_comments


def translate():
    source = strip_as_comments((ROOT / 'client/src/skill_tips_105.aspart').read_text('utf-8'))
    out = []
    for match in re.finditer(r'(?:private|public) static (?:const|var) (\w+):\w+ = (.*?);\n', source, re.S):
        out.append(f'methods.{match[1]}={match[2]};')
    for match in re.finditer(r'(?:private|public)(?: static)? function (\w+)\((.*?)\)\s*:\s*[\w.<>*]+\s*\{', source, re.S):
        start = match.end() - 1
        body = source[start + 1:balanced(source, start)]
        args = re.sub(r':(?:[\w.<>]+|\*)', '', match[2])
        body = re.sub(r'\bvar (\w+)\s*:(?:[\w.<>]+|\*)', r'var \1', body)
        body = re.sub(r'function\(\.\.\. (\w+)\):\w+', r'function(...\1)', body)
        body = re.sub(r'function\((\w+):\w+, (\w+):\w+\):\w+', r'function(\1, \2)', body)
        body = body.replace(' is Array', ' instanceof Array')
        # Static state lives on the shared object, as in ActionScript.
        body = re.sub(r'\btipTerms105 = ', 'methods.tipTerms105 = ', body)
        while 'for each(' in body:
            a = body.index('for each(')
            b = balanced(body, a + 8)
            left, right = body[a + 9:b].split(' in ', 1)
            body = body[:a] + 'for (' + left + ' of Object.values(' + right + '))' + body[b + 1:]
        out.append(f'methods.{match[1]}=function({args}){{with(methods)with(this){{{body}}}}};')
    return '\n'.join(out)


FIXTURE = r'''
const assert=require('assert');
const uint=x=>Number(x)>>>0,int=x=>Math.trunc(Number(x)||0);
const methods={};
let wrapAt=0;
const Tools={formatLineX:(text,colors)=>{assert.equal(colors,'W_W_Y_G');const wrapped=wrapAt&&text.length>wrapAt?text.slice(0,wrapAt)+'\n'+text.slice(wrapAt):text;return wrapped.replaceAll('[','<FONT COLOR="#ffff00"><b>').replaceAll(']','</b></FONT>')}};
const GlobalTextStyle={COLOR_W_W_Y_G:'W_W_Y_G'};
const GameMapTools={toPercentage:v=>Math.round(v*100)+'%'};
const Avatar={damageAttack104:()=>{const a=[];a[20]=.5;return a}};
const GlobalLanguageStr={getLanguageStr:(id,v)=>'HP'+id+':'+v};
const GlobalData={$mConfig_skill:{},$mConfig_avatar:{}};
/*METHODS*/
function skill(id,info,warmup,cooldown,aid){
 const s=Object.create(methods);
 s.skillSetData={id,warmup,cooldown,hpType:0};
 s.avatar=aid?{avatarData:{id:aid}}:null;
 s.formDefinition=()=>GlobalData.$mConfig_skill[id];
 s.getInfo=()=>info;
 return s;
}
let cases=0;
{ // Timing, inline range and a glossary note in the native markup.
 const text=skill('S1','对目标造成150%攻击力物理伤害并施加破甲2回合。本分路内不受施法距离限制。',1,3).getInfoDetails();
 assert.equal(text,'{准备:1  冷却:3}\n对目标造成150%攻击力物理伤害并施加破甲2回合。本分路内不受施法距离限制。\n\n[破甲：物防和法防降低]');
 cases++;
}
{ // An effect clause that also mentions reach stays in the main text.
 const text=skill('S2','发射电能攻击一名敌人，造成物理伤害，对其后方所有敌人造成同等伤害并眩晕1回合，可跨路攻击。',0,2).getInfoDetails();
 assert.ok(text.includes('可跨路攻击。'));assert.ok(!text.includes('(可跨路'));
 assert.ok(text.includes('[眩晕：无法行动]'));
 cases++;
}
{ // Authored ASCII brackets cannot turn into color markers.
 const text=skill('S3','造成(测试)[伤害]{x}',0,0).getInfoDetails();
 assert.ok(text.includes('造成（测试）【伤害】｛x｝'));
 cases++;
}
{ // Hero notes come first; mechanic names are not explained by the glossary.
 GlobalData.$mConfig_avatar.A_T={tipTerms105:{'怒气':0xFF8A1E,'无尽怒火':0xFF3D6E}};
 GlobalData.$mConfig_skill.S4={tipNotes105:[['怒气','上限100。'],['无尽怒火','免疫诅咒，期间生命不低于1。']]};
 const s=skill('S4','受到致死伤害时进入无尽怒火，获得神佑。',0,0,'A_T');
 const text=s.getInfoDetails();
 assert.equal(text.split('\n\n')[1],'[怒气：上限100。]\n[无尽怒火：免疫诅咒，期间生命不低于1。]\n[诅咒：与净化按层1比1抵消；每层可移除或阻止共2个通用增益，最多叠加3层；护盾和英雄专属效果不受影响]\n[神佑：阵亡时立即复活并恢复50%生命]');
 // Colors apply after formatting, longest name first, across a forced wrap.
 wrapAt=text.indexOf('尽怒');
 const html=methods.formatTip105(text);
 assert.ok(html.includes('<font color="#ff3d6e">无\n尽怒火</font>'));
 assert.ok(html.includes('<font color="#ff8a1e">怒气</font>'));
 assert.ok(html.includes('<b><font color="#d9ad65">神佑</font>：'));
 assert.ok(html.includes('<b><font color="#d9ad65">诅咒</font>：与净化'));
 assert.ok(html.includes('获得神佑。') && html.includes('免疫诅咒，期间'));
 assert.equal(methods.tipTerms105.length,0);
 wrapAt=0;
 cases++;
}
{ // Generic notes stop at the line budget; hero notes always stay.
 const long='眩晕沉默嘲讽虚弱破甲诅咒中毒灼烧流血神佑净化真实伤害附加伤害'+'。'.repeat(0)+'甲'.repeat(21*10);
 const text=skill('S5',long,0,0).getInfoDetails();
 let used=0;for(const line of text.split('\n'))used+=Math.max(1,Math.ceil(line.replace(/[()\[\]{}]/g,'').length/21));
 assert.ok(used<=methods.TIP_LINE_BUDGET105,used);
 assert.ok(text.includes('[眩晕：无法行动]'));assert.ok(!text.includes('附加伤害：'));
 cases++;
}
{ // Multiple DOT aliases and purify share one rule, even on the same page.
 for (const body of ['获得1层净化。','附加烧伤。','附加流血。','净化、中毒和灼烧。']) {
  const text=skill('S_DOT',body,0,1).getInfoDetails();
  assert.equal(text.split('[持续伤害：').length,2,text);
  assert.ok(text.includes('若有净化则消耗1层，本回合所有持续伤害减半'),text);
  assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105,text);
 }
}
{ // Embedded line breaks, blank lines and multi-line authored definitions.
 GlobalData.$mConfig_skill.S7={tipNotes105:[['魂契','友军普攻后追击。\n双方回血。'],['赦魂','每层攻击力提高5%。']]};
 const text=skill('S7','对目标造成100%物理伤害。\n\n每回合限1次。',0,1).getInfoDetails();
 assert.equal(text,'{准备:0  冷却:1}\n对目标造成100%物理伤害。每回合限1次。\n\n[魂契：友军普攻后追击。双方回血。]\n[赦魂：每层攻击力提高5%。]');
 const roar=skill('S8','每受到3次攻击触发凯旋怒吼：为友军回复生命。',0,2).getInfoDetails();
 assert.ok(roar.includes('凯旋怒吼：为友军回复生命。'));
 const melody=skill('S9','依次触发已激活的旋律。命中旋律：回复90%攻击力的生命。暴击旋律：下次普攻必定暴击。',1,1).getInfoDetails();
 assert.equal(melody.split('\n\n')[1],'[命中旋律：回复90%攻击力的生命。]\n[暴击旋律：下次普攻必定暴击。]');
 for(let i=0;i<22;i++) {
   const line='甲'.repeat(i)+'123.4%物理伤害，持续2回合。';
   const wrapped=methods.tipWrap105(line);
   assert.equal(wrapped.replaceAll('\n',''),line);
   assert.ok(wrapped.includes('123.4%') && wrapped.includes('2回合。'),wrapped);
   assert.ok(!/\n[，。]/.test(wrapped),wrapped);
 }
 cases++;
}
{ // Skills without a hero leave no stale colors behind.
 methods.formatTip105(skill('S6','造成伤害。',0,0).getInfoDetails());
 assert.equal(methods.tipTerms105.length,0);
 cases++;
}
console.log(`Skill popup layout cases passed: ${cases}`);
'''


class NativeSkillTipTests(unittest.TestCase):
    def test_baobao_popups(self):
        from baobao import HERO, SKILLS
        from gateway import load_game_config
        from prepared_config import SOURCE
        cfg = load_game_config(SOURCE)['cfg']
        data = [HERO, cfg['avatar'][HERO], {sid: cfg['skill'][sid] for sid in SKILLS}]
        script = FIXTURE.replace('/*METHODS*/', translate()) + '''
const [aid, hero, rows] = DATA;
GlobalData.$mConfig_avatar[aid] = hero;
Object.assign(GlobalData.$mConfig_skill, rows);
const texts = Object.entries(rows).map(([sid,row]) => {
 const text=skill(sid,row.info,row.pl[0],row.pl[1],aid).getInfoDetails();
 const html=methods.formatTip105(text);
 assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105, text);
 for(const [term,note] of row.tipNotes105 || []) {
  assert.ok(text.includes('['+term+'：'+note+']'),text);
  assert.ok(html.includes('<font color="#'+hero.tipTerms105[term].toString(16)+'">'+term+'</font>'),html);
 }
 return text;
});
assert.ok(texts[0].includes('当前生命值80%') && texts[0].includes('150%最大生命'), texts[0]);
assert.ok(texts[1].includes('不可驱散或净化'), texts[1]);
assert.ok(texts[2].includes('[净化：'), texts[2]);
assert.ok(texts[3].includes('当前生命值80%'), texts[3]);
'''.replace('DATA', json.dumps(data))
        run = subprocess.run(['node'], input=script, text=True, encoding='utf-8', capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_champion_rakan_ranked_popups(self):
        from battle_engine import _native_skill_snapshot
        from champion_rakan import AID, NORMAL, CAPTAIN, SKILLS
        from gateway import load_game_config
        from test_skill_rank_growth_104 import translated

        cfg = load_game_config(ROOT / 'config/reconstruction/full-config.json')['cfg']
        hero = cfg['avatar'][AID]
        rows = {sid: cfg['skill'][sid] for sid in SKILLS}
        cases = [(sid, lv, _native_skill_snapshot(cfg, sid, lv)['skills'])
                 for sid in SKILLS for lv in (1, 10)]
        data = json.dumps([AID, hero['tipTerms105'], rows, cases, NORMAL, CAPTAIN])
        native = (ROOT / 'client/src/stages/139_SkillSet.as').read_text('utf-8')
        script = FIXTURE.replace('/*METHODS*/', translate()) + '''
const [aid, terms, rows, casesToCheck, normal, captain] = DATA;
GlobalData.$mConfig_avatar[aid] = {tipTerms105: terms};
Object.assign(GlobalData.$mConfig_skill, rows);
for (const [sid, lv, skills] of casesToCheck) {
 const row = rows[sid], panel = skill(sid, row.info, row.pl[0], row.pl[1], aid);
 Object.assign(panel, {lv, skills, isSuper: sid === captain});
 panel.getInfo = function() { with(this) { RANK_BODY } };
 const text = panel.getInfoDetails(), html = methods.formatTip105(text);
 assert.ok(methods.tipLineCount105(text) <= methods.TIP_LINE_BUDGET105, text);
 assert.ok(!text.includes('{rank:') && !row.info.includes('{rank:'));
 assert.ok(!/[【】]/.test(text), text);
 if (sid === captain) {
  assert.ok(text.includes('[魅惑：1回合无法行动，受到的伤害提高25%、双防降低25%，持续2回合。可被净化抵消。]'), text);
  assert.ok(!text.includes('通用特殊效果'), text);
 }
 if (sid === normal) {
  const expected = lv === 1 ? ['140%', '10%', '85%', '12%', '60%'] : ['280%', '20%', '170%', '24%', '120%'];
  for (const value of expected) assert.ok(text.includes(value), text);
 }
 for (const [term] of row.tipNotes105 || [])
  assert.ok(html.includes('<font color="#' + terms[term].toString(16) + '">' + term + '</font>'), text);
}
'''.replace('DATA', data).replace('RANK_BODY', translated(native, 'getLevelInfo'))
        run = subprocess.run(['node'], input=script, text=True, encoding='utf-8', capture_output=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_empyrean_varus_ranked_popups(self):
        from battle_engine import _native_skill_snapshot
        from empyrean_varus import AID
        from gateway import load_game_config
        from test_skill_rank_growth_104 import translated

        cfg = load_game_config(ROOT / 'config/reconstruction/full-config.json')['cfg']
        hero = cfg['avatar'][AID]
        normal, captain, passive = (hero['pl'][index] for index in (10, 11, 13))
        rows = {sid: cfg['skill'][sid] for sid in (normal, captain, passive)}
        cases = [(sid, lv, _native_skill_snapshot(cfg, sid, lv)['skills'])
                 for sid in rows for lv in (1, 10)]
        data = json.dumps([AID, hero['tipTerms105'], rows, cases, normal, captain, passive, hero['battleForms']])
        native = (ROOT / 'client/src/stages/139_SkillSet.as').read_text('utf-8')
        script = FIXTURE.replace('/*METHODS*/', translate()) + '''
const [aid,terms,rows,casesToCheck,q,r,p,forms]=DATA;
GlobalData.$mConfig_avatar[aid]={tipTerms105:terms};
Object.assign(GlobalData.$mConfig_skill,rows);
for(const [sid,lv,skills] of casesToCheck){
 const row=rows[sid], panel=skill(sid,row.info,row.pl[0],row.pl[1],aid);
 Object.assign(panel,{lv,skills,isSuper:false});
 panel.getInfo=function(){with(this){RANK_BODY}};
 const text=panel.getInfoDetails(), html=methods.formatTip105(text);
 assert.ok(text.startsWith('{准备:'+row.pl[0]+'  冷却:'+row.pl[1]+'}\\n'));
 assert.ok(panel.getInfo().split('\\n').length>=2);
 assert.ok(!text.includes('{rank:') && !row.info.includes('{rank:'));
 assert.ok(html.replaceAll('\\n','').includes('<font color="#d17aff">至高裁决印记</font>'));
 assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105, text);
 if(sid===q) assert.ok(text.includes((lv===1?'900%':'1800%')+'物理伤害'));
 if(sid===r) assert.ok(text.split('\\n')[1].includes('可跨路'));
 if(sid===p) assert.ok(text.includes('\\n\\n[至高裁决印记：') && html.includes('<font color="#67f8ff">虹烬觉醒</font>'));
}
const conciseInfo104 = s=>s;
for(const form of forms) for(const [sid,lv,skills] of casesToCheck){
 const row=rows[sid], panel=skill(sid,row.info,row.pl[0],row.pl[1],aid);
 Object.assign(panel,{lv,skills,isSuper:false});
 panel.avatar.battleForm=form;
 panel.avatar.battleFormEffect=k=>form.effects?.[k];
 panel.getRawInfo104=function(){with(this){RANK_BODY}};
 panel.getInfo=function(){with(this){FORM_BODY}};
 const text=panel.getInfoDetails();
 assert.ok(!text.includes('{first}') && !text.includes('{following}'),text);
 assert.ok(methods.tipLineCount105(text)<=methods.TIP_LINE_BUDGET105,text);
 if(sid===q && form.id==='instant') {
    assert.ok(text.includes('200%') && text.includes('150%') && !text.includes('引导1回合'),text);
    assert.ok(text.includes('12%') && text.includes('15%'),text);
 }
 if(sid===q && form.id==='hunt') assert.ok(text.includes(lv===1?'450%':'900%'),text);
 if(sid===p && form.id==='hunt') assert.ok(text.includes('8%') && text.includes('集火'),text);
}
'''.replace('DATA', data).replace('RANK_BODY', translated(native, 'getLevelInfo')).replace('FORM_BODY', translated(native, 'getInfo'))
        run = subprocess.run(['node'], input=script, text=True, encoding='utf-8', capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_native_layout(self):
        source = FIXTURE.replace('/*METHODS*/', translate())
        run = subprocess.run(['node'], input=source, text=True, encoding='utf-8', capture_output=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stdout + '\n' + run.stderr)
        print(run.stdout.strip())

    def test_skill_set_and_every_popup_use_the_layout(self):
        skill = (ROOT / 'client/src/stages/139_SkillSet.as').read_text('utf-8')
        code = (ROOT / 'client/src/skill_tips_105.aspart').read_text('utf-8').replace('\r\n', '\n')
        self.assertIn('      // BEGIN SKILL TIPS 105\n' + code + '      // END SKILL TIPS 105\n', skill)
        self.assertEqual(skill.count('public function getInfoDetails()'), 1)
        self.assertIn('import com.meng52.game.global.GlobalTextStyle;', skill)
        for path, count in (('035_PanelBetterStart', 1), ('141_PanelDetailAll', 2), ('143_LOL_DetailAvatar', 2)):
            text = (ROOT / f'client/src/stages/{path}.as').read_text('utf-8')
            self.assertEqual(text.count('_loc2_ = SkillSet.formatTip105(_loc2_);'), count, path)
            self.assertNotIn('Tools.formatLineX(_loc2_,GlobalTextStyle.COLOR_W_W_Y_G)', text)
            self.assertEqual(len(re.findall(r'SkillSet\.formatTip105\(_loc2_\);\s*GlobalFunction\.popAlert\([^\n]+,false\);', text)), count)

    def test_config_enables_popup_art_and_carries_tryndamere_notes(self):
        from gateway import load_game_config
        from demonblade_tryndamere_105 import AID, NORMAL, CAPTAIN, PASSIVE
        cfg = load_game_config(ROOT / 'config/reconstruction/full-config.json')['cfg']
        self.assertEqual(cfg['client_config']['pop_res'], 1)
        terms = cfg['avatar'][AID]['tipTerms105']
        self.assertEqual(set(terms), {'怒气', '无尽怒火'})
        # Mechanic colors stay clear of white, gray, yellow and green markup colors.
        for color in terms.values():
            self.assertNotIn(color, (0xFFFFFF, 0xA0A0A0, 0xFFFF00, 0x62CD62))
        notes = cfg['skill'][PASSIVE]['tipNotes105']
        self.assertEqual([n[0] for n in notes], ['怒气', '无尽怒火'])
        self.assertIn('无尽怒火', cfg['skill'][PASSIVE]['info'])
        for sid in (NORMAL, CAPTAIN):
            self.assertIn('怒气', cfg['skill'][sid]['info'])
        json.dumps(cfg['skill'][PASSIVE], ensure_ascii=False)


if __name__ == '__main__':
    unittest.main()
