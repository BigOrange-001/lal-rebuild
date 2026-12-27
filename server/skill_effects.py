"""Resolve the actual equipped or casting ability, including copied skills."""


def skill_effect(skill):
    actions = skill and skill.get('skills')
    if not actions or not actions[0]:
        return ''
    action = actions[0]
    if action[0] == 'manual_ability':
        return action[1]
    return skill.get('battleEffect106') or action[0]


def passive_effect(unit):
    return skill_effect(unit and unit.get('skillB'))
