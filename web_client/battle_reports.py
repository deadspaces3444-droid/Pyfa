"""MIT-licensed copy of Pyfa's zKillboard/EVE Tools report loader for the standalone web app.
Keep this in sync with fleet_advisor_3d/zkillboard.py when evolving shared normalization.
"""
import json
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlunparse
from urllib.request import Request, urlopen

ESI = "https://esi.evetech.net/latest"
USER_AGENT = "pyfa-battle-report/2.72 (https://github.com/deadspaces3444-droid/Pyfa)"


class BattleReportError(ValueError):
    pass


def _safe_https(url):
    p = urlparse(url.strip())
    host = (p.hostname or "").lower()
    if p.scheme != "https" or host not in ("zkillboard.com", "www.zkillboard.com", "br.evetools.org"):
        raise BattleReportError("Разрешены HTTPS-ссылки с zKillboard или EVE Tools")
    return p


def _fetch_curl(url, body=None, timeout=25):
    """Retry through libcurl (often negotiates differently from urllib/OpenSSL)."""
    executable = shutil.which("curl")
    if not executable:
        raise RuntimeError("curl не установлен")
    command = [executable, "--silent", "--show-error", "--fail", "--location",
               "--max-time", str(max(1, int(timeout))), "--max-filesize", str(10 * 1024 * 1024),
               "--http2", "--header", "User-Agent: " + USER_AGENT,
               "--header", "Accept: application/json"]
    if body is not None:
        command.extend(["--header", "Content-Type: application/json", "--data-binary", json.dumps(body)])
    command.append(url)
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout + 2)
    if len(result.stdout) > 10 * 1024 * 1024:
        raise ValueError("Ответ превышает лимит 10 MB")
    return json.loads(result.stdout.decode("utf-8"))


def _fetch(url, body=None, timeout=25):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Connection": "close"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    parsed = urlparse(url)
    candidates = [url]
    if (parsed.hostname or "").lower() == "zkillboard.com":
        candidates.append(urlunparse(parsed._replace(netloc="www.zkillboard.com")))
    errors = []
    for candidate in candidates:
        request = Request(candidate, data=data, headers=headers)
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            errors.append("HTTP %s (%s)" % (exc.code, urlparse(candidate).hostname))
        except (OSError, URLError, ValueError) as exc:
            errors.append("%s: %s" % (urlparse(candidate).hostname, exc))
    if (parsed.hostname or "").lower() in ("zkillboard.com", "www.zkillboard.com"):
        try:
            return _fetch_curl(url, body=body, timeout=timeout)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            errors.append("curl fallback: %s" % exc)
    raise BattleReportError("Не удалось получить данные: %s" % "; ".join(errors))


def _kills(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("kills", "killmails", "kms", "data", "result"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                try:
                    return _kills(value)
                except BattleReportError:
                    pass
        if "killmail_id" in payload or "killID" in payload or "id" in payload and "victim" in payload:
            return [payload]
    raise BattleReportError("В ответе сервиса не найден список киллмейлов")


def _evetools_kills(composition):
    """EVE Tools new API returns a composition; actual killmails live in relateds[].kms."""
    if not isinstance(composition, dict):
        return _kills(composition)
    if isinstance(composition.get("kills"), list):
        # Separate synthetic/offline fixtures and older compatible report payloads.
        return composition["kills"]
    relateds = composition.get("relateds")
    if not isinstance(relateds, list):
        raise BattleReportError("EVE Tools вернул некорректный состав отчёта")
    result, seen = [], set()
    for related in relateds:
        for kill in related.get("kms", []) if isinstance(related, dict) else []:
            if not isinstance(kill, dict):
                continue
            kill_id = kill.get("id", kill.get("killmail_id"))
            if kill_id is None or kill_id in seen:
                continue
            seen.add(kill_id)
            result.append(kill)
    if not result:
        raise BattleReportError("В отчёте EVE Tools пока нет киллмейлов")
    return result


def _identifier(kill):
    return kill.get("killmail_id", kill.get("killID", kill.get("id")))


def _hash(kill):
    zkb = kill.get("zkb") if isinstance(kill.get("zkb"), dict) else {}
    value = kill.get("hash", kill.get("killmail_hash", zkb.get("hash", "")))
    return str(value)


def _fetch_esi_killmail(kill):
    kill_id, mail_hash = _identifier(kill), _hash(kill)
    if not kill_id or not re.fullmatch(r"[a-fA-F0-9]{20,64}", mail_hash):
        # A full ESI/zkillboard record may already be supplied by the source.
        if isinstance(kill.get("victim"), dict) and (kill.get("attackers") or kill.get("attackerList")):
            return kill
        raise BattleReportError("В отчёте нет хеша, необходимого для загрузки киллмейла %s" % (kill_id or "?"))
    url = "%s/killmails/%s/%s/?datasource=tranquility" % (ESI, kill_id, mail_hash)
    mail = _fetch(url)
    if not isinstance(mail, dict) or not isinstance(mail.get("victim"), dict):
        raise BattleReportError("ESI вернул неполный киллмейл %s" % kill_id)
    return mail


def _fetch_full_killmails(kills):
    # ESI is public but rate limited; a small worker pool keeps report loads responsive.
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(_fetch_esi_killmail, kills))


def _entity_ids(kills):
    ids = set()
    fields = ("character_id", "corporation_id", "alliance_id", "ship_type_id", "weapon_type_id", "item_type_id")
    for kill in kills:
        objects = [kill.get("victim", {})]
        objects.extend(kill.get("attackers", []) or [])
        for obj in objects:
            if isinstance(obj, dict):
                ids.update(int(obj[key]) for key in fields if obj.get(key))
        victim = kill.get("victim", {})
        for item in victim.get("items", []) if isinstance(victim, dict) else []:
            if isinstance(item, dict) and item.get("item_type_id"):
                ids.add(int(item["item_type_id"]))
    return sorted(ids)


def _names_for(ids):
    names = {}
    for offset in range(0, len(ids), 900):
        chunk = ids[offset:offset + 900]
        if not chunk:
            continue
        response = _fetch("%s/universe/names/?datasource=tranquility" % ESI, chunk)
        if not isinstance(response, list):
            raise BattleReportError("ESI вернул некорректный ответ для имён пилотов и кораблей")
        names.update({int(item["id"]): item["name"] for item in response if item.get("id") and item.get("name")})
    return names


def _enrich(kills, names):
    """Add names and top-level item lists without inventing fitted loadouts."""
    result = []
    entity_fields = (
        ("character_id", "character_name"),
        ("corporation_id", "corporation_name"),
        ("alliance_id", "alliance_name"),
        ("ship_type_id", "ship_type_name"),
        ("weapon_type_id", "weapon_type_name"),
    )
    for original in kills:
        kill = dict(original)
        victim = dict(kill.get("victim") or {})
        attackers = [dict(a) for a in (kill.get("attackers") or kill.get("attackerList") or []) if isinstance(a, dict)]
        for person in [victim, *attackers]:
            for id_field, name_field in entity_fields:
                entity_id = person.get(id_field)
                if entity_id and names.get(int(entity_id)):
                    person[name_field] = names[int(entity_id)]
        victim_items = []
        for raw_item in victim.get("items", []) or []:
            if not isinstance(raw_item, dict):
                continue
            item = dict(raw_item)
            type_id = item.get("item_type_id", item.get("typeID"))
            if type_id and names.get(int(type_id)):
                item["typeName"] = names[int(type_id)]
            victim_items.append(item)
        kill["victim"] = victim
        kill["attackers"] = attackers
        if victim_items:
            kill["items"] = victim_items
        result.append(kill)
    return result


def _load_evetools(report_id):
    endpoint = "https://br.evetools.org/newapi/br/composition/" + report_id
    deadline = time.monotonic() + 30
    while True:
        payload = _fetch(endpoint)
        if isinstance(payload, dict) and (payload.get("status") == "processing" or payload.get("result") == "processing"):
            if time.monotonic() >= deadline:
                raise BattleReportError("EVE Tools ещё обрабатывает этот отчёт; попробуйте снова через минуту")
            time.sleep(2)
            continue
        if not isinstance(payload, dict) or str(payload.get("id", "")).lower() != report_id.lower():
            raise BattleReportError("EVE Tools не нашёл отчёт с таким идентификатором")
        compact = _evetools_kills(payload)
        full = _fetch_full_killmails(compact)
        names = _names_for(_entity_ids(full))
        return _enrich(full, names)


def _load_zkillboard(path):
    related = re.search(r"/related/(\d+)/(\d{12})", path)
    if related:
        endpoint = "https://zkillboard.com/api/related/%s/%s/" % related.groups()
        payload = _fetch(endpoint)
        raw_kills = _kills(payload)
    else:
        single = re.search(r"/kill/(\d+)", path)
        if not single:
            raise BattleReportError("Для zKillboard используйте ссылку /related/… или /kill/…")
        payload = _fetch("https://zkillboard.com/api/killID/%s/" % single.group(1))
        raw_kills = _kills(payload)
    full = _fetch_full_killmails(raw_kills)
    names = _names_for(_entity_ids(full))
    return _enrich(full, names)


def _name(obj, keys, fallback="Неизвестно"):
    for key in keys:
        value = obj.get(key) if isinstance(obj, dict) else None
        if value:
            return str(value)
    return fallback


def _item_rows(items, state):
    result = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        result.append({
            "name": _name(item, ("typeName", "type_name", "name"), "Тип %s" % item.get("item_type_id", item.get("typeID", "?"))),
            "type_id": item.get("item_type_id", item.get("typeID")),
            "qty": item.get("quantity", item.get("quantity_destroyed", item.get("quantity_dropped", item.get("qty", 1)))),
            "state": state,
        })
    return result


def normalize_report(payload, source="unknown", url=""):
    """Create a complete report-wide roster from killmail participants only."""
    kills = _kills(payload)
    normalized, participants = [], {}
    for index, raw in enumerate(kills):
        if not isinstance(raw, dict):
            continue
        kill_id = _identifier(raw) or index + 1
        victim_raw = raw.get("victim") or {}
        victim = {
            "name": _name(victim_raw, ("character_name", "characterName", "name"), "Неизвестный пилот"),
            "ship": _name(victim_raw, ("ship_type_name", "shipTypeName", "shipName", "ship_type_id"), "Неизвестный корабль"),
            "ship_id": victim_raw.get("ship_type_id", victim_raw.get("shipTypeID")),
            "alliance": _name(victim_raw, ("alliance_name", "allianceName"), "Без альянса"),
            "corp": _name(victim_raw, ("corporation_name", "corporationName"), "Без корпорации"),
            "damage": victim_raw.get("damage_taken", victim_raw.get("damageTaken", 0)),
        }

        def add(person, side, damage=0, final=False, ship_fallback="Неизвестный корабль"):
            if not isinstance(person, dict):
                return
            char_id = person.get("character_id", person.get("characterID", person.get("char")))
            name = _name(person, ("character_name", "characterName", "name"), "Пилот %s" % char_id if char_id else "Неизвестный пилот")
            key = str(char_id or name)
            entry = participants.setdefault(key, {
                "id": key, "name": name,
                "ship": _name(person, ("ship_type_name", "shipTypeName", "shipName", "ship_type_id", "ship"), ship_fallback),
                "alliance": _name(person, ("alliance_name", "allianceName"), "Без альянса"),
                "corp": _name(person, ("corporation_name", "corporationName"), "Без корпорации"),
                "fit_source": "killmail", "damage": 0, "kills": 0, "losses": 0,
                "final_blows": 0, "assists": 0, "victim_damage_taken": 0, "sides": set(),
            })
            entry["sides"].add(side)
            entry["damage"] += int(damage or 0)
            if final:
                entry["final_blows"] += 1

        attackers = raw.get("attackers") or raw.get("attackerList") or []
        for attacker in attackers:
            damage = attacker.get("damage_done", attacker.get("damageDone", attacker.get("dmg", 0)))
            add(attacker, "attacker", damage, bool(attacker.get("final_blow", attacker.get("finalBlow", False))))

        victim_id = victim_raw.get("character_id", victim_raw.get("characterID", victim_raw.get("char")))
        if victim_id is not None or victim["name"] != "Неизвестный пилот":
            add(victim_raw, "victim", 0, False, victim["ship"])
            participant_key = str(victim_id or victim["name"])
            participants[participant_key]["losses"] += 1
            participants[participant_key]["victim_damage_taken"] += int(victim["damage"] or 0)

        final = next((a for a in attackers if a.get("final_blow", a.get("finalBlow", False))), None)
        final_key = None
        if final:
            final_key = str(final.get("character_id", final.get("characterID", final.get("char"))) or _name(final, ("character_name", "characterName", "name")))
        for attacker in attackers:
            attacker_key = str(attacker.get("character_id", attacker.get("characterID", attacker.get("char"))) or _name(attacker, ("character_name", "characterName", "name")))
            if attacker_key in participants:
                if attacker_key == final_key:
                    participants[attacker_key]["kills"] += 1
                else:
                    participants[attacker_key]["kills"] += 1
                    participants[attacker_key]["assists"] += 1

        items = raw.get("items") or victim_raw.get("items") or raw.get("droppedItems") or []
        destroyed, dropped = [], []
        for item in items:
            if not isinstance(item, dict):
                continue
            qty_dropped = int(item.get("quantity_dropped", item.get("qtyDropped", 0)) or 0)
            qty_destroyed = int(item.get("quantity_destroyed", item.get("qtyDestroyed", 0)) or 0)
            if qty_dropped:
                dropped.extend(_item_rows([dict(item, quantity=qty_dropped)], "Выпало"))
            if qty_destroyed:
                destroyed.extend(_item_rows([dict(item, quantity=qty_destroyed)], "Уничтожено"))
            if not qty_dropped and not qty_destroyed:
                (dropped if item.get("flag", item.get("flagID")) == 0 else destroyed).extend(
                    _item_rows([item], "Выпало" if item.get("flag", item.get("flagID")) == 0 else "Уничтожено"))
        normalized.append({
            "id": str(kill_id), "victim": victim, "victim_ship_id": victim["ship_id"], "attackers": len(attackers),
            "items": {"destroyed": destroyed, "dropped": dropped},
            "url": "https://zkillboard.com/kill/%s/" % kill_id,
        })
    if not normalized:
        raise BattleReportError("В отчёте не найдено корректных киллмейлов")
    roster = list(participants.values())
    for pilot in roster:
        pilot["sides"] = sorted(pilot["sides"])
        pilot["effectiveness"] = round((pilot["kills"] * 2 + pilot["assists"] + pilot["final_blows"] * 2 + min(pilot["damage"] / 1_000_000, 10)) / max(pilot["losses"], 1), 1)
    return {
        "source": source, "url": url, "fit_source": "killmail",
        "view_format": "pyfa", "participant_scope": "battle", "kills": normalized,
        "participants": roster,
        "summary": {
            "kill_count": len(normalized), "participant_count": len(roster),
            "total_damage": sum(pilot["damage"] for pilot in roster),
            "loss_count": sum(pilot["losses"] for pilot in roster),
        },
    }


def load_report(url):
    parsed = _safe_https(url)
    if parsed.hostname == "br.evetools.org":
        match = re.search(r"/br/([a-f0-9]{24})/?", parsed.path, re.I)
        if not match:
            raise BattleReportError("Ссылка должна иметь вид br.evetools.org/br/<id>")
        source = "evetools"
        payload = _load_evetools(match.group(1))
    else:
        source = "zkillboard"
        payload = _load_zkillboard(parsed.path)
    return normalize_report(payload, source, url.strip())


def report_to_text(report):
    summary = report["summary"]
    return "%s\nУничтожений: %s · Участников: %s" % (
        report.get("url", "Отчёт о бое"), summary["kill_count"], summary["participant_count"])
