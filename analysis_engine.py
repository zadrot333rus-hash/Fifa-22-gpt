# -*- coding: utf-8 -*-
"""Decision support for FIFA 22 Manager Career. Read-only; no process/memory writes."""
from __future__ import annotations
from typing import Dict, List, Tuple


def num(row: dict, key: str, default: float = 0.0) -> float:
    try:
        value = row.get(key, default)
        if value in (None, ""):
            return float(default)
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def positions(row: dict) -> List[str]:
    vals = [row.get("position", "")]
    for key in ("preferred_position_2", "preferred_position_3", "preferred_position_4"):
        vals.append(row.get(key, ""))
    return list(dict.fromkeys(str(v).upper() for v in vals if v and str(v).strip()))


def position_group(pos: str) -> str:
    p = (pos or "").upper()
    if p == "GK": return "GK"
    if p in {"CB", "LCB", "RCB", "SW"}: return "CB"
    if p in {"LB", "LWB", "RB", "RWB"}: return "FB"
    if p in {"CDM", "LDM", "RDM", "CM", "LCM", "RCM"}: return "MID"
    if p in {"LM", "LW", "RM", "RW"}: return "WIDE"
    if p in {"CAM", "LAM", "RAM", "CF", "LF", "RF"}: return "ATT"
    if p in {"ST", "LS", "RS"}: return "ST"
    return "OTHER"


def role_match(row: dict, role: str) -> Tuple[bool, float, str]:
    ps = positions(row)
    role_positions = {
        "ВРТ": {"GK"},
        "ЛЗ": {"LB", "LWB"},
        "ЦЗ": {"CB", "LCB", "RCB", "SW"},
        "ПЗ": {"RB", "RWB"},
        "ОП": {"CDM", "LDM", "RDM", "CM", "LCM", "RCM"},
        "ЛМ": {"LM", "LW", "LAM"},
        "ЦАП": {"CAM", "LAM", "RAM", "CF", "LF", "RF"},
        "ПМ": {"RM", "RW", "RAM"},
        "ЦФ": {"ST", "LS", "RS", "CF"},
    }
    allowed = role_positions[role]
    if any(p in allowed for p in ps):
        primary = ps[0] if ps else ""
        exact = primary in allowed
        return True, (0.0 if exact else -1.5), "основная позиция" if exact else "альтернативная позиция"
    # Controlled emergency fallback to prevent empty slots, with a larger penalty.
    fallback = {
        "ЦЗ": {"CDM", "LDM", "RDM"},
        "ЛЗ": {"LB", "LWB", "CB"}, "ПЗ": {"RB", "RWB", "CB"},
        "ОП": {"CAM", "CF"}, "ЛМ": {"LM", "LW", "RM", "RW"},
        "ЦАП": {"LM", "LW", "RM", "RW", "CM", "CF"},
        "ПМ": {"RM", "RW", "LM", "LW"}, "ЦФ": {"CF", "CAM", "LW", "RW"},
    }
    if role != "ВРТ" and any(p in fallback.get(role, set()) for p in ps):
        return True, -10.0, "аварийная позиционная замена"
    return False, -100.0, "неподходящая позиция"


def player_score(row: dict, role: str) -> Tuple[float, str]:
    fit, penalty, reason = role_match(row, role)
    if not fit:
        return -1000.0, reason
    ovr = num(row, "database_overall")
    stamina_attr = num(row, "stamina", 70)  # base attribute, NOT current match fitness
    potential = num(row, "potential", ovr)
    attack_wr = str(row.get("attack_workrate", "")).upper()
    defense_wr = str(row.get("defense_workrate", "")).upper()
    score = ovr + penalty + (stamina_attr - 70) * 0.025 + min(max(potential - ovr, 0), 15) * 0.025
    # Work-rate codes vary by DB build; do not score them until the enum is verified.
    return score, reason


FORMATION_4231 = [
    ("ВРТ", "Вратарь"), ("ЛЗ", "Левый защитник"), ("ЦЗ", "Левый центральный защитник"),
    ("ЦЗ", "Правый центральный защитник"), ("ПЗ", "Правый защитник"),
    ("ОП", "Левый опорный/центральный полузащитник"), ("ОП", "Правый опорный/центральный полузащитник"),
    ("ЛМ", "Левый полузащитник"), ("ЦАП", "Центральный атакующий полузащитник"),
    ("ПМ", "Правый полузащитник"), ("ЦФ", "Нападающий")
]


def recommend_lineup(roster: List[dict]) -> List[dict]:
    remaining = list(roster)
    selected = []
    for role, label in FORMATION_4231:
        ranked = []
        for p in remaining:
            score, why = player_score(p, role)
            if score > -500:
                ranked.append((score, p, why))
        if not ranked:
            # Use highest remaining player only when no role-fit option exists.
            if remaining:
                ranked = [(num(p, "database_overall") - 12, p, "аварийная замена: подходящей позиции нет") for p in remaining]
        if ranked:
            ranked.sort(key=lambda x: (x[0], num(x[1], "database_overall")), reverse=True)
            score, player, why = ranked[0]
            item = dict(player)
            item["assigned_role"] = role
            item["role_label"] = label
            item["selection_note"] = why
            item["selection_score"] = round(score, 2)
            selected.append(item)
            remaining = [p for p in remaining if p is not player]
    return selected


def recommend_bench(roster: List[dict], xi: List[dict], count: int = 7) -> List[dict]:
    used = {p.get("player_id") or p.get("name") for p in xi}
    remaining = [p for p in roster if (p.get("player_id") or p.get("name")) not in used]
    # Bench role coverage, then highest player score for that role.
    bench_roles = ["ВРТ", "ЦЗ", "ЛЗ", "ОП", "ЛМ", "ЦАП", "ЦФ"]
    out = []
    for role in bench_roles:
        ranked = []
        for p in remaining:
            score, why = player_score(p, role)
            if score > -500:
                ranked.append((score, p, why))
        if ranked and len(out) < count:
            ranked.sort(key=lambda x: x[0], reverse=True)
            score, p, why = ranked[0]
            q = dict(p); q["bench_role"] = role; q["selection_note"] = why
            out.append(q)
            remaining.remove(p)
    for p in sorted(remaining, key=lambda x: num(x, "database_overall"), reverse=True):
        if len(out) >= count: break
        q = dict(p); q["bench_role"] = "Универсальная замена"; q["selection_note"] = "лучший оставшийся по ОВР БД"
        out.append(q)
    return out


def recommend_training(roster: List[dict]) -> List[dict]:
    result = []
    for p in roster:
        pos = (p.get("position") or "").upper()
        ovr, pot = num(p, "database_overall"), num(p, "potential")
        stamina = num(p, "stamina")
        pace = (num(p, "acceleration") + num(p, "sprint_speed")) / 2
        tackle = (num(p, "standing_tackle") + num(p, "sliding_tackle") + num(p, "interceptions")) / 3
        finishing = num(p, "finishing")
        passing = (num(p, "short_passing") + num(p, "vision")) / 2
        if pos == "GK": focus, reason = "Вратарский профиль", "Позиция вратаря; игровой план выбрать по слабым GK-атрибутам"
        elif pos in {"CB", "LCB", "RCB", "SW"}: focus, reason = ("Физическая подготовка" if pace < 70 or stamina < 72 else "Защитник"), f"ЦЗ: скорость {pace:.0f}, выносливость-атрибут {stamina:.0f}, отбор {tackle:.0f}"
        elif pos in {"LB", "LWB", "RB", "RWB"}: focus, reason = ("Защитник" if tackle < 78 else "Физическая подготовка"), f"Крайний защитник: отбор {tackle:.0f}, скорость {pace:.0f}, выносливость-атрибут {stamina:.0f}"
        elif pos in {"CDM", "LDM", "RDM"}: focus, reason = ("Опорный полузащитник" if tackle < 82 else "Центральный полузащитник"), f"ОП: отбор {tackle:.0f}, пас {passing:.0f}, выносливость-атрибут {stamina:.0f}"
        elif pos in {"CM", "LCM", "RCM"}: focus, reason = ("Центральный полузащитник" if passing < 80 else "Физическая подготовка"), f"ЦП: пас {passing:.0f}, отбор {tackle:.0f}, выносливость-атрибут {stamina:.0f}"
        elif pos in {"CAM", "LAM", "RAM"}: focus, reason = ("Атакующий полузащитник" if passing < 84 else "Подвижный плеймейкер"), f"ЦАП: пас/видение {passing:.0f}, скорость {pace:.0f}"
        elif pos in {"LM", "LW", "RM", "RW"}: focus, reason = ("Вингер" if pace >= 80 else "Физическая подготовка"), f"Фланг: скорость {pace:.0f}, пас {passing:.0f}, выносливость-атрибут {stamina:.0f}"
        elif pos in {"ST", "CF", "LS", "RS", "LF", "RF"}: focus, reason = ("Завершение атак" if finishing < 82 else "Подвижный нападающий"), f"Атака: завершение {finishing:.0f}, скорость {pace:.0f}"
        else: focus, reason = "Индивидуальный план", "Проверь позицию и слабые атрибуты в игре"
        plan_exists = str(p.get("has_development_plan", "")).lower() in {"true", "1", "yes"}
        result.append({"name": p.get("name", ""), "position": pos, "ovr": int(ovr), "potential": int(pot),
                       "gap": int(pot - ovr), "focus": focus, "reason": reason,
                       "plan_exists": plan_exists, "player_id": p.get("player_id", "")})
    return sorted(result, key=lambda x: (x["gap"], x["potential"]), reverse=True)


def scout_depth(roster: List[dict]) -> List[dict]:
    buckets = {"GK":0,"CB":0,"FB":0,"MID":0,"WIDE":0,"ATT":0,"ST":0}
    names = {"GK":"Вратари", "CB":"Центральные защитники", "FB":"Крайние защитники", "MID":"Центральные полузащитники", "WIDE":"Фланговые игроки", "ATT":"Атакующие полузащитники/вторые нападающие", "ST":"Нападающие"}
    for p in roster:
        group = position_group((p.get("position") or "").upper())
        if group in buckets: buckets[group] += 1
    result=[]
    for k,v in buckets.items():
        need = "Критическая глубина" if v <= 2 else "Нужен резерв" if v == 3 else "Достаточно"
        result.append({"unit":names[k],"count":v,"need":need})
    return sorted(result,key=lambda x:(x["count"],x["unit"]))


def rank_youth(prospects: List[dict]) -> List[dict]:
    ranked=[]
    for p in prospects:
        low=num(p,"potential_min",num(p,"potential",0)); high=num(p,"potential_max",num(p,"potential",low))
        avg=(low+high)/2; ovr=num(p,"overall",0)
        # Age is often absent in the Live Editor youth table export. Do not invent it.
        age_raw=p.get("age")
        try:
            age=float(age_raw) if age_raw not in (None, "") else None
        except (TypeError, ValueError):
            age=None
        age_bonus=max(0,18-age)*0.20 if age is not None else 0.0
        # The DB potential is an estimate, not a guarantee. Lower bound receives stronger weight.
        score=low*0.65+avg*0.35+age_bonus+ovr*0.05
        if low >= 85: verdict="Приоритет подписания — проверить место в академии"
        elif high >= 85 and low >= 78: verdict="Высокий интерес — дождаться/сверить полный отчёт"
        elif avg >= 78: verdict="Наблюдать"
        else: verdict="Низкий приоритет"
        ranked.append({**p,"potential_mid":round(avg,1),"score":round(score,2),"verdict":verdict})
    return sorted(ranked,key=lambda x:x["score"],reverse=True)
