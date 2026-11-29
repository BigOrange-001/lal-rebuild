"""Balance adjustments for Erlang Shen Xin Zhao (A_1226_5 / A_1226_6)."""

MARKER = 'erlang_xinzhao_balance_106'


def apply_erlang_xinzhao_balance(document):
    cfg = document.get('cfg', document)
    if cfg.get(MARKER):
        return document
    skills = cfg.get('skill', {})

    normal = skills.get('S_201226_6')
    if normal:
        actions = normal.get('skill', [])
        if len(actions) >= 1 and actions[0][0] == 'push_aoe':
            actions[0][2] = 275
        if len(actions) >= 2 and actions[1][0] == 'damage':
            actions[1][1] = round(actions[1][1] * 2, 10)
        if len(actions) >= 3 and actions[2][0] == 'weak':
            actions[2][1] = round(actions[2][1] * 2, 10)
            actions[2][3] = round(actions[2][3] * 1.5, 10)

    passive = skills.get('S_401226_6')
    if passive:
        actions = passive.get('skill', [])
        if actions and actions[0][0] == 'locked_sequence':
            count = int(actions[0][1])
            for index in range(2, 2 + count):
                actions[0][index] = round(actions[0][index] * 2, 10)

    cfg[MARKER] = True
    return document
