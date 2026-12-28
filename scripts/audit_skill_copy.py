"""Inspect the final built-in skill catalog with the client's actual text methods.

Run with server and scripts on PYTHONPATH. No game, save or account required.
"""
import json
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
from prepared_config import read_prepared, SOURCE
from test_skill_rank_growth_104 import translated
from test_skill_tips_native import FIXTURE, translate


def catalog(cfg):
    keys = ('name', 'pl', 'info', 'skill', 'skillUp', 'skillUpPaths', 'rankGrowth104',
            'rankInfoTemplate', 'rankDisplayFactors104', 'rankManualDisplay104',
            'tipNotes105', 'formInfo', 'modScaleActionIndex', 'bookRule', 'calibration_104',
            'modEffectSequence', 'steelWavePierce107', 'equipment_parts_104')
    owners = {}
    for hero in cfg['avatar'].values():
        for slot in (10, 11, 13):
            if len(hero.get('pl') or ()) > slot:
                owners[hero['pl'][slot]] = hero
    for sid, row in cfg['skill'].items():
        owner = owners.get(row.get('equipment_source_skill_104', sid), {})
        yield sid, {key: row[key] for key in keys if key in row}, owner.get('tipTerms105'), None
    for aid, hero in cfg['avatar'].items():
        for form in hero.get('battleForms', ()):
            for sid, row in form.get('skillOverrides', {}).items():
                yield aid+'/'+form['id']+'/'+sid, {key: row[key] for key in keys if key in row}, hero.get('tipTerms105'), form.get('termNotes')


RUN = r'''
Tools.clone = structuredClone;
const input = JSON.parse(require('fs').readFileSync(0,'utf8'));
const problems = {}, examples = {}, long = new Set();
let checked = 0, rendered = 0;
const cache = new Map();
for(const [id,row,terms,termNotes] of input) {
  const slot = row.rankGrowth104?.slot;
  const panel = skill(id,row.info,row.pl?.[0] || 0,row.pl?.[1] || 0,"current");
  GlobalData.$mConfig_avatar.current = {tipTerms105:terms};
  panel.formDefinition=()=>row;
  panel.avatar.battleForm = {termNotes};
  Object.assign(panel.skillSetData,{pl:row.pl,info:row.info,skills:row.skill,
                skillUp:row.skillUp,skillUpPaths:row.skillUpPaths});
  Object.assign(panel,{skills:null,m_cooldownNum:0,isSuper:slot===11,getInfo:methods.getInfo});
  const levels = slot === 10 || (!slot && (row.skillUp?.length || row.skillUpPaths?.length)) ? 10 : 1;
  // Relics often share byte-for-byte identical display inputs. Only the
  // fallback is unused on a ranked row, so key on the resolved template.
  const key=JSON.stringify([{...row,info:row.formInfo||row.rankInfoTemplate||row.info},terms,termNotes]);
  if(id.startsWith('S_ABYSS') && cache.has(key)){
    checked+=levels;
    if(long.has(cache.get(key)))long.add(id);
    continue;
  }
  cache.set(key,id);
  for(let lv=1;lv<=levels;++lv){
    panel.lv=lv;
    panel.init();
    const text=panel.getInfoDetails(), wrapped=methods.tipWrap105(text);
    const percent=x=>Number((Math.round(x*10000)/100).toFixed(1))+'%';
    const a=panel.skills;
    const [top, notes, extra] = text.split('\n\n');
    const issue=(kind)=>{(problems[kind]??=[]).push([id,lv,text.slice(0,160)])};
    // Verify distinct values, including an upgraded first hit, the kill
    // bonus on a bounce, and the normal skill's separate healing action.
    const expected = {
      'S_621131_5':()=>[a[0][1],a[1][1],a[2][1]],
      'S_621101_5':()=>[a[1][1],a[2][1],a[3][1],a[4][1]],
      'S_621030_6':()=>[a[0][2][0],a[0][2][1],a[0][2][1]+a[0][7]],
      'S_621023_6':()=>[a[0][4],a[0][5],a[0][4]/2],
      'S_981076_6':()=>[a[0][4],a[0][5],a[0][6]],
      'S_104109810_6':()=>[a[0][4]],
      'S_96105855108410471_6':()=>[a[0][1],a[1][1]],
      'S_96156181969125240_6':()=>[a[0][4],a[0][5],a[1][1]]
    }[id];
    if(expected) {
       const values=expected().map(percent);
       const shown=(top.match(/\d+(?:\.\d+)?%/g)||[]).slice(0,values.length);
       if(shown.join()!==values.join()) issue('coefficients');
    }
    if(!top.split('\n')[1] || top.split('\n').length!==2 || extra!==undefined ||
       (notes && notes.split('\n').some(s=>!/^\[[^\n]+：.+\]$/.test(s)))) issue("paragraphs");
    if(/NaN|undefined|Infinity|[｛{](?:rank|scale|linear|flat|half|part|wave|passive)|\d%[至～~—-]\d|[0-9]至\d+点暴击/.test(text)) issue("value");
    if(/横扫|顺劈|砍去|投掷标枪|发射电能|投掷石块|释放狂风剑气|斩击段|重砸|专克|适合|原版|未实现|暂未|开发者|本作|[，；。]{2}|造成造成|伤害伤害|对对/.test(text)) issue("copy");
    if(wrapped.replaceAll('\n','')!==text.replaceAll('\n','') ||
       /\d\n[.%\d]|\.\n\d|\n[，。；、：？！）]/.test(wrapped)) issue("wrap");
    if(wrapped.split('\n').length>18)long.add(id);
    if(['S_981076_6','S_621119_6','S_621030_6','S_621023_6','S_985122810_6','S_9863500_6'].includes(id) && [1,5,10].includes(lv))
       examples[id+'-'+lv]=wrapped;
    ++checked; ++rendered;
  }
}
console.log(JSON.stringify({rows:input.length,checked,rendered,examples,overBudget:[...long],problems}));
'''


def audit(cfg):
    source = (ROOT / 'client/src/stages/139_SkillSet.as').read_text('utf-8')
    script = FIXTURE.split('let cases=0;')[0].replace('/*METHODS*/', translate())
    for method, arg in (('init', ''), ('getLevelInfo', ''), ('getInfo', ''), ('getRawInfo104', ''),
                        ('polishInfo104', 'value'), ('conciseInfo104', 'value'), ('polishHeal104', '...parts')):
        script += f'methods.{method}=function({arg}){{with(methods)with(this){{' + translated(source, method) + '}};\n'
    # Avoid Node's dynamic 'with' lookup on every character of the wrap loop.
    script = re.sub(r'(methods\.tipWrap105=function\(text\)\{)with\(methods\)with\(this\)',
                    r'\1const {TIP_LINE_UNITS105}=methods;', script)
    work = ROOT / 'build'
    work.mkdir(exist_ok=True)
    runner = work / 'inspect-skill-copy.cjs'
    runner.write_text(script + RUN, encoding='utf-8')
    result = subprocess.run(['node', str(runner)], input=json.dumps(list(catalog(cfg)), ensure_ascii=False),
                            encoding='utf-8', capture_output=True, timeout=420)
    if result.returncode:
        raise RuntimeError(result.stderr)
    report = json.loads(result.stdout)
    (work / 'skill-copy.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report['rows'], 'skills and overrides,', report['checked'], 'ranked previews,',
          len(report['overBudget']), 'above 18 lines')
    for key, errors in report['problems'].items():
        print(key, len(errors), errors[:2])
    return report


if __name__ == '__main__':
    prepared = read_prepared(SOURCE)
    if not prepared:
        sys.exit('Refresh prepared-config.bin before auditing.')
    report = audit(prepared['document']['cfg'])
    sys.exit(bool(report['problems'] or report['overBudget']))
