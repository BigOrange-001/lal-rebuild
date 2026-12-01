"""Export a self-contained six-star skill catalogue and portable review form."""
import argparse
import copy
from datetime import datetime,timezone,timedelta
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'server'),str(ROOT/'scripts')]
from gateway import load_game_config
from native_skill_snapshot import _native_skill_snapshot,rank_native_setting
from mod_native import argument_label,OP_LABELS,ability_contract
from test_skill_rank_growth_104 import translated

SKIN_LABELS={
 'hit':'主段伤害倍率','third':'第三段伤害倍率','entry':'入场伤害倍率','exit':'结束伤害倍率',
 'first':'首段伤害倍率','second':'追击伤害倍率','wind':'旋风伤害倍率','phase':'相位伤害倍率',
 'collision':'碰撞伤害倍率','shot':'追加射门倍率','cold':'寒冷目标伤害倍率','bonus':'追加真伤倍率',
 'splash':'溅射伤害倍率','snake':'覆水伤害倍率','command':'指令伤害倍率','poison':'中毒伤害倍率',
 'shield':'护盾倍率','hpShield':'最大生命护盾比例','heal':'治疗倍率','leech':'吸血比例',
 'rewind':'记录失血恢复比例','rewindCap':'回溯生命上限比例','overflow':'溢出治疗转盾比例',
 'bondShield':'羁绊护盾倍率','bondHeal':'羁绊治疗倍率','stealCap':'转移护盾上限倍率',
 'attackBuff':'攻击增益比例','dodgeBuff':'闪避固定值','penetration':'物理穿透比例',
 'executeBonus':'残血追加比例','transfer':'转移伤害比例','transferReduction':'转移减伤比例',
 'soloReduction':'单人减伤比例','attackGrowth':'每层攻击成长比例','hpGrowth':'每层生命成长比例',
 'exposedAmp':'暴露增伤比例','slow':'位移减少比例','frostReduction':'领域减伤比例',
 'eggHp':'冰核生命比例','rebornHp':'重生生命比例','petPanel':'召唤物面板继承比例',
 'petHeal':'召唤物最大生命治疗比例','petGrowth':'召唤物每层成长比例',
 'healAmp':'治疗增幅比例','damageReduction':'伤害降低比例',
}
CONDITION_LABELS={'kind':'触发方式','event':'触发事件','maxPerRound':'每回合触发上限',
 'allowChain':'允许连锁','hpBelow':'自身生命比例上限','otherHpBelow':'目标生命比例上限',
 'nearbySummons':'所需附近召唤物数','nearbyAllies':'所需其他友军数','nearbyEnemies':'所需附近敌人数',
 'nearbyRadius':'附近判断距离','everyEvents':'累计事件次数','minAmount':'最低有效量',
 'relation':'事件对象关系','unitType':'对象类型','requiredBuff':'自身所需状态',
 'absentBuff':'自身禁止状态','otherRequiredBuff':'对象所需状态','reviewDashResponse104':'位移反击窗口'}
HINTS={
 'A_1014_6':'自身最多保留一座炮台，但被动要求附近有两个友方召唤物；需要队友召唤物补足条件。',
 'A_1212_6':'粽子的治疗事件归粽子自身，不会直接触发主人的“治疗后发盾”被动。',
 'A_1221_6':'提伯斯只由大招召出；不放大招时，小技能指令及熊成长、护盾机制不能自行开启。',
 'A_1218_6':'潜伏入场增伤、击杀护盾和虹吸减冷却均依赖大招鸦群状态。',
 'A_1002_6':'被动需要命中已眩晕目标，小技能不带眩晕；非队长时需要队友控制。',
 'A_1086_6':'小技能施加的月光仅由大招读取和消耗，普通技能、普攻没有额外兑现。',
 'A_1105_6':'狩猎标记仅供大招豹形追击使用，后续标枪和普攻不会兑现标记。',
 'A_1114_6':'电荷最多三层，仅由大招消耗；无大招时满层后不再获得额外收益。',
}

def leaves(value,path=()):
    if isinstance(value,dict):
        for k,v in value.items():yield from leaves(v,path+(k,))
    elif isinstance(value,list):
        for k,v in enumerate(value):yield from leaves(v,path+(k,))
    elif type(value) in (int,float):yield path,value

def pick(value,path):
    for k in path:value=value[k]
    return value

def parameters(row,one,top):
    out=[]
    def add(key,label,value,first=None,group='执行参数',note=''):
        out.append(dict(key=key,label=label,value=value,first=value if first is None else first,group=group,note=note))
    for i,label in ((0,'准备回合'),(1,'冷却回合'),(2,'技能表范围')):
        add('pl/'+str(i),label,(top.get('pl') or [0]*3)[i],group='施放设置',note='具体选敌与范围覆盖以技能说明为准。' if i==2 else '')
    skin_keys=row.get('skin_v2_keys', [])
    for ai,action in enumerate(top['skills']):
        kind=action[0];op=OP_LABELS.get(kind,kind)
        for path,value in leaves(action):
            if path[0]==0:continue
            index=path[0]
            if kind=='manual_ability' and 4<=index<4+len(skin_keys):
                key=skin_keys[index-4]
                label=SKIN_LABELS.get(key,key)
            elif kind=='mod_step':
                typ=action[1]
                label={3:'目标数量设置',4:'影响距离',5:'攻击倍率',6:'生命倍率',7:'固定数值',9:'持续回合',
                       10:'位移距离',12:'召唤面板比例',13:'召唤持续行动数',14:'召唤数量上限',
                       16:'伤害类型',18:'额外攻击倍率',19:'额外生命倍率'}.get(index,'参数 '+str(index))
                op={'damage':'伤害','heal':'治疗','buff':'状态','summon':'召唤','move':'位移'}.get(typ,typ)
            else:label=argument_label(kind,index,list(action[1:]))
            label='动作'+str(ai+1)+' · '+op+' · '+label
            if len(path)>1:label+=' ['+'.'.join(map(str,path[1:]))+']'
            add('skills/'+str(ai)+'/'+('/'.join(map(str,path))),label,value,pick(one['skills'][ai],path),
                note='复合技能的基础参数；最终输出同时受该技能执行倍率影响。' if kind=='manual_ability' and not row.get('skin_v2_keys') else '')
    for key in ('manualDamageMultiplier','manualEffectMultiplier','manualDefenseBuffMultiplier','manualFixedScale104',
                'hero_output_rate_104','manualSummonPolicy','manualClonePolicy','summonCombatPolicy','chainDot','captainSummonMultiplier'):
        if key not in row:continue
        value=rank_native_setting(row,key,10 if row.get('rankGrowth104',{}).get('slot')==10 else 1)
        first=rank_native_setting(row,key,1)
        for path,v in leaves(value):
            suffix='/'.join(map(str,path));name={'manualDamageMultiplier':'复合技能伤害倍率','manualEffectMultiplier':'复合技能效果倍率',
                 'manualDefenseBuffMultiplier':'防御增益倍率','manualFixedScale104':'复合技能等级缩放',
                 'hero_output_rate_104':'公共输出比例','captainSummonMultiplier':'队长召唤倍率'}.get(key,key)
            add('row/'+key+('/'+suffix if suffix else ''),name+(' · '+suffix if suffix else ''),v,pick(first,path),group='执行倍率与召唤设置',note='这是执行参数，不是伤害结算后的最终百分比。')
    for key,v in (row.get('modCondition') or {}).items():
        if type(v) in (int,float):add('condition/'+key,CONDITION_LABELS.get(key,key),v,group='被动触发条件')
    for action in top['skills']:
        if action[0]!='manual_ability':continue
        kind=action[1]
        for key,spec in ability_contract()['mechanisms'].get(kind,{}).items():
            value=(row.get('nativeAbilityParameters') or {}).get(kind,{}).get(key,spec['default'])
            # Contract values are the native literal inputs, before compound multipliers.
            add('native/'+kind+'/'+key,re.sub(r' · \d+$','',spec['label'])+' · '+key,value,group='复合技能基础参数',note=spec['context'])
    return out

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT.parent/'release/六星英雄技能与标定_20261111.html')
    args=parser.parse_args();cfg=load_game_config(ROOT/'config/reconstruction/full-config.json')['cfg']
    source=(ROOT/'client/src/stages/139_SkillSet.as').read_text('utf8')
    rows={};cases=[];heroes=[];skins=set(cfg['system_simple'].get('skin_hero_ids',[]))
    for aid,h in sorted(cfg['avatar'].items()):
        if not re.fullmatch(r'A_1\d{3}_6',aid):continue
        hero=dict(id=aid,name=h['name'],category='皮肤' if aid in skins or h.get('hero_category_104')=='skin' else '普通',
                  hint=HINTS.get(aid,''),skills=[],bonds=[],equipment=cfg['system_simple'].get('equipment_bonds_104',{}).get(aid,[]))
        family=aid.rsplit('_',1)[0]
        hero['bonds']=[dict(name=b['name'],families=b['families'],effects=b.get('effects',{}).get(family),mechanism=b.get('mechanism')) for b in cfg['system_simple'].get('bonds_104',[]) if family in b['families']]
        for slot,index,label in (('normal',10,'小技能'),('captain',11,'队长技'),('passive',13,'被动')):
            if len(h['pl'])<=index or not h['pl'][index]:continue
            sid=h['pl'][index];row=cfg['skill'][sid];rows[sid]=row
            lv=10 if slot=='normal' else 1;one=_native_skill_snapshot(cfg,sid,1);top=_native_skill_snapshot(cfg,sid,lv)
            text_indices=[]
            for rank in (1,lv):
                snap=_native_skill_snapshot(cfg,sid,rank)
                text_indices.append(len(cases));cases.append(dict(lv=rank,isSuper=slot=='captain',skillSetData=dict(id=sid,info=row.get('info','')),skills=snap['skills']))
            skill=dict(slot=slot,label=label,id=sid,name=row['name'],level=lv,textIndices=text_indices,
                       parameters=parameters(row,one,top),snapshot=top,sourceRow=copy.deepcopy(row))
            hero['skills'].append(skill)
        heroes.append(hero)
    script='''const d=JSON.parse(require('fs').readFileSync(0,'utf8')),int=Math.trunc;
const GlobalData={$mConfig_skill:d.rows};
const render=function(){with(this){__LEVEL__}};
const polishHeal104=function(...parts){__HEAL__};
const polishInfo104=function(value){__POLISH__};
const SkillSet={polishInfo104};
const clean=function(value){__CLEAN__};
console.log(JSON.stringify(d.cases.map(x=>({full:render.call(x),display:clean(render.call(x))}))));
'''.replace('__LEVEL__',translated(source,'getLevelInfo')).replace('__HEAL__',translated(source,'polishHeal104')).replace('__POLISH__',translated(source,'polishInfo104')).replace('__CLEAN__',translated(source,'conciseInfo104'))
    result=subprocess.run(['node','-e',script],input=json.dumps(dict(rows=rows,cases=cases),ensure_ascii=False),capture_output=True,text=True,encoding='utf8')
    if result.returncode:raise RuntimeError(result.stderr)
    rendered=json.loads(result.stdout)
    for h in heroes:
        for s in h['skills']:
            first,last=s.pop('textIndices');s.update(firstText=rendered[first]['display'],text=rendered[last]['display'],fullText=rendered[last]['full'])
            assert not re.search(r'\{(?:rank|scale|flat|linear):|\bNaN\b|\bundefined\b',s['fullText']),(h['id'],s['id'])
    generated=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    data=dict(schema='lal-six-star-catalogue-v1',version=(ROOT/'VERSION').read_text('utf8').strip(),generatedAt=generated,heroes=heroes,
              counts=dict(heroes=len(heroes),skills=sum(len(h['skills']) for h in heroes),skins=sum(h['category']=='皮肤' for h in heroes)),
              formula=cfg.get('combat_rules',{}).get('model','legacy'),
              scope='当前全部六星英雄；小技能10级，队长技和被动固定1级。小技能附1级对照。基准未激活英雄羁绊、装备羁绊和技能书；相关强化在附录列出。倍率是配置执行参数，实际扣血还受面板、防御、命中暴击及全局结算影响。')
    data['snapshotId']=hashlib.sha256(json.dumps(heroes,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()
    template=(ROOT/'scripts/six_star_review.html').read_text('utf8')
    assert '__CATALOGUE__' in template
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'),default=str).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
    html=template.replace('__CATALOGUE__',payload)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(html,encoding='utf8')
    meta=dict(**data['counts'],snapshotId=data['snapshotId'],generatedAt=generated,file=str(args.output),bytes=args.output.stat().st_size)
    (args.output.with_suffix('.metadata.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(meta,ensure_ascii=False))

if __name__=='__main__':main()
