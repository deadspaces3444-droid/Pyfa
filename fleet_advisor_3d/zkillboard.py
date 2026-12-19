"""Battle report loading and normalization. Killmail fits are never read from pyfa's saved fits."""
import json
import re
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class BattleReportError(ValueError):
    pass


def _safe_https(url):
    p = urlparse(url)
    host = (p.hostname or "").lower()
    if p.scheme != "https" or not (host == "zkillboard.com" or host == "br.evetools.org"):
        raise BattleReportError("Разрешены только HTTPS-ссылки zKillboard и EVE Tools")
    return p


def _fetch(url):
    req = Request(url, headers={"User-Agent": "pyfa battle report viewer", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, ValueError) as exc:
        raise BattleReportError("Не удалось загрузить JSON отчёта: %s" % exc)


def _kills(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("kills", "killmails", "data", "result"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                nested = _kills(value)
                if nested:
                    return nested
        if "killmail_id" in payload or "killID" in payload:
            return [payload]
    raise BattleReportError("В ответе не найдены killmails")


def _name(obj, keys, fallback="Unknown"):
    for key in keys:
        v = obj.get(key) if isinstance(obj, dict) else None
        if v:
            return str(v)
    return fallback


def _item_rows(items, state):
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        out.append({"name": _name(item, ("typeName", "type_name", "name"), "Type %s" % item.get("item_type_id", item.get("typeID", "?"))),
                    "qty": item.get("quantity", item.get("qty", 1)), "state": state})
    return out


def normalize_report(payload, source="unknown", url=""):
    """Normalize all kills into report-wide participant roster and per-kill item details."""
    kills = _kills(payload)
    normalized, participants = [], {}
    for index, raw in enumerate(kills):
        if not isinstance(raw, dict):
            continue
        kill_id = raw.get("killmail_id", raw.get("killID", raw.get("id", index + 1)))
        victim_raw = raw.get("victim") or {}
        victim = {"name": _name(victim_raw, ("character_name", "characterName", "name"), "Unknown victim"),
                  "ship": _name(victim_raw, ("ship_type_name", "shipTypeName", "shipName", "ship_type_id"), "Unknown ship"),
                  "alliance": _name(victim_raw, ("alliance_name", "allianceName"), "No alliance"),
                  "corp": _name(victim_raw, ("corporation_name", "corporationName"), "No corporation"),
                  "damage": victim_raw.get("damage_taken", victim_raw.get("damageTaken", 0))}
        dmg = raw.get("zkb", {}).get(" damageTaken") if isinstance(raw.get("zkb"), dict) else None
        if dmg is not None and not victim["damage"]:
            victim["damage"] = dmg
        def add(p, side, damage=0, final=False, ship_fallback="Unknown ship"):
            if not isinstance(p, dict):
                return
            char_id = p.get("character_id", p.get("characterID"))
            name = _name(p, ("character_name", "characterName", "name"), "Unknown pilot" if char_id is None else "Pilot %s" % char_id)
            key = str(char_id or name)
            entry = participants.setdefault(key, {"id": key, "name": name, "ship": _name(p, ("ship_type_name", "shipTypeName", "shipName", "ship_type_id"), ship_fallback),
                "alliance": _name(p, ("alliance_name", "allianceName"), "No alliance"), "corp": _name(p, ("corporation_name", "corporationName"), "No corporation"), "fit_source": "killmail", "damage": 0, "kills": 0, "losses": 0, "final_blows": 0, "assists": 0, "victim_damage_taken": 0, "sides": set()})
            entry["sides"].add(side)
            entry["damage"] += int(damage or 0)
            if final: entry["final_blows"] += 1
        attackers = raw.get("attackers") or raw.get("attackerList") or []
        for a in attackers:
            add(a, "attacker", a.get("damage_done", a.get("damageDone", 0)), bool(a.get("final_blow", a.get("finalBlow", False))))
        # A victim is a report participant and their damage_taken means incoming damage, not outgoing damage.
        victim_id = victim_raw.get("character_id", victim_raw.get("characterID"))
        if victim_id is not None or victim["name"] != "Unknown victim":
            add(victim_raw, "victim", 0, False, victim["ship"])
            pk = str(victim_id or victim["name"])
            participants[pk]["losses"] += 1
            participants[pk]["victim_damage_taken"] += int(victim["damage"] or 0)
        final = next((a for a in attackers if a.get("final_blow", a.get("finalBlow", False))), None)
        if final:
            fk = str(final.get("character_id", final.get("characterID")) or _name(final, ("character_name", "characterName", "name")))
            if fk in participants: participants[fk]["kills"] += 1
        # participation is counted once per kill, whether final blow or assist
        attacker_keys = {str(a.get("character_id", a.get("characterID")) or _name(a, ("character_name", "characterName", "name"))) for a in attackers}
        for key in attacker_keys:
            if key in participants:
                participants[key]["kills"] += 0 if key == (str(final.get("character_id", final.get("characterID")) or _name(final, ("character_name", "characterName", "name"))) if final else "") else 1
                if not final or key != str(final.get("character_id", final.get("characterID")) or _name(final, ("character_name", "characterName", "name"))): participants[key]["assists"] += 1
        items = raw.get("items") or raw.get("droppedItems") or []
        destroyed, dropped = [], []
        for item in items:
            if not isinstance(item, dict): continue
            flag = item.get("flag", item.get("flagID"))
            qty_dropped = int(item.get("quantity_dropped", item.get("qtyDropped", 0)) or 0)
            qty_destroyed = int(item.get("quantity_destroyed", item.get("qtyDestroyed", 0)) or 0)
            if qty_dropped: dropped += _item_rows([dict(item, quantity=qty_dropped)], "Dropped")
            if qty_destroyed: destroyed += _item_rows([dict(item, quantity=qty_destroyed)], "Destroyed")
            if not qty_dropped and not qty_destroyed:
                (dropped if flag == 0 else destroyed).extend(_item_rows([item], "Dropped" if flag == 0 else "Destroyed"))
        normalized.append({"id": str(kill_id), "victim": victim, "attackers": len(attackers), "items": {"destroyed": destroyed, "dropped": dropped}, "url": "https://zkillboard.com/kill/%s/" % kill_id})
    roster = list(participants.values())
    for p in roster:
        p["sides"] = sorted(p["sides"])
        # Transparent heuristic only: ship class/group and killmail contribution, not actual fit/skills.
        p["effectiveness"] = round((p["kills"] * 2 + p["assists"] + p["final_blows"] * 2 + min(p["damage"] / 1000000, 10)) / max(p["losses"], 1), 1)
    return {"source": source, "url": url, "view_format": "pyfa", "participant_scope": "battle", "kills": normalized, "participants": roster,
            "summary": {"kill_count": len(normalized), "participant_count": len(roster), "total_damage": sum(p["damage"] for p in roster), "loss_count": sum(p["losses"] for p in roster)}}


def load_report(url):
    p = _safe_https(url)
    if p.hostname == "br.evetools.org":
        match = re.search(r"/br/([a-f0-9]+)", p.path, re.I)
        if not match: raise BattleReportError("Некорректная ссылка на EVE Tools report")
        report_id = match.group(1)
        payload = _fetch("https://br.evetools.org/api/battlereport/" + report_id)
        source = "evetools"
    else:
        match = re.search(r"/related/(\d+)/(\d+)", p.path)
        if match:
            payload = _fetch("https://zkillboard.com/api/related/%s/%s/" % match.groups())
        else:
            match = re.search(r"/kill/(\d+)", p.path)
            if not match: raise BattleReportError("Ожидается ссылка /related/ или /kill/ zKillboard")
            payload = [_fetch("https://zkillboard.com/api/killID/%s/" % match.group(1))]
        source = "zkillboard"
    return normalize_report(payload, source, url)


def report_to_text(report):
    s = report["summary"]
    return "%s\nУбийств: %s · Участников: %s" % (report.get("url", "Battle report"), s["kill_count"], s["participant_count"])
