/* Pyfa Web: browser UI with optional Python/SQLite backend; local-only fallback. */
(function () {
  'use strict';
  var KEY = 'pyfa-web-fits-v1';
  var fits = loadFits();
  var selected = null;
  var battleReport = null;
  var typeData = window.PYFA_TYPE_CATALOG && Array.isArray(window.PYFA_TYPE_CATALOG.items) ? window.PYFA_TYPE_CATALOG.items : [];
  var typesByName = Object.create(null);
  typeData.forEach(function (item) { typesByName[String(item[1]).toLowerCase()] = item; });
  var $ = function (id) { return document.getElementById(id); };

  function loadFits() {
    try {
      var parsed = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(parsed) ? parsed.filter(function (x) { return x && x.id && x.raw; }) : [];
    } catch (e) { return []; }
  }
  function persist() {
    var localOk = true; var useServer = location.protocol.indexOf('http') === 0 && window.fetch;
    if (useServer) fits.forEach(function (fit) { fit.updated = new Date().toISOString(); });
    try { localStorage.setItem(KEY, JSON.stringify(fits)); }
    catch (e) { localOk = false; }
    if (useServer) {
      fits.forEach(function (fit) { fetch('/api/fits', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(fit) }).then(function (response) { if (!response.ok) throw new Error('save'); $('storageState').textContent = 'SQLite backend + локальная копия'; }).catch(function () { $('storageState').textContent = 'Backend недоступен · сохранено локально'; }); });
    }
    if (!localOk) toast('Локальное сохранение недоступно; проверьте подключение к backend.');
    return localOk;
  }
  function toast(message) {
    var box = $('toast'); box.textContent = message; box.classList.add('visible');
    window.clearTimeout(toast.timer); toast.timer = window.setTimeout(function () { box.classList.remove('visible'); }, 2600);
  }
  function parseBlocks(text) {
    var lines = text.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').split('\n');
    var blocks = [], current = [];
    lines.forEach(function (line) {
      if (/^\s*\[[^\]\n]+,[^\]\n]+\]\s*$/.test(line) && current.some(function (x) { return x.trim(); })) {
        blocks.push(current.join('\n').trim()); current = [];
      }
      current.push(line);
    });
    if (current.some(function (x) { return x.trim(); })) blocks.push(current.join('\n').trim());
    return blocks.filter(function (raw) { return /^\s*\[[^\]]+,[^\]]+\]/.test(raw); }).map(function (raw) {
      var header = raw.match(/^\s*\[([^,\]]+),\s*([^\]]+)\]/);
      if (!header) return null;
      return { ship: header[1].trim(), name: header[2].trim(), raw: raw };
    }).filter(Boolean);
  }
  function loadServerFits() {
    if (location.protocol.indexOf('http') !== 0 || !window.fetch) return;
    fetch('/api/fits').then(function (response) { if (!response.ok) throw new Error('unavailable'); return response.json(); }).then(function (payload) {
      var merged = Object.create(null); fits.forEach(function (fit) { merged[fit.id] = fit; });
      (payload.fits || []).forEach(function (fit) { var local = merged[fit.id]; if (!local || String(fit.updated || '') >= String(local.updated || '')) merged[fit.id] = fit; });
      fits = Object.keys(merged).map(function (key) { return merged[key]; }); if (!fits.some(function (fit) { return fit.id === selected; })) selected = fits.length ? fits[0].id : null;
      persist(); $('storageState').textContent = 'Сохранено в SQLite · локальная копия синхронизирована'; render();
    }).catch(function () { $('storageState').textContent = 'Локальная библиотека · SQLite backend не подключён'; });
  }
  function id() { return 'fit-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8); }
  function safeText(element, value) { element.textContent = value == null ? '' : String(value); }
  function openImport() { $('eftInput').value = ''; $('importError').textContent = ''; $('pasteDialog').showModal(); $('eftInput').focus(); }
  function render() {
    $('fitCount').textContent = String(fits.length);
    var query = $('search').value.trim().toLowerCase();
    var list = $('fitList'); list.textContent = '';
    var visible = fits.filter(function (fit) { return (fit.ship + ' ' + fit.name).toLowerCase().indexOf(query) !== -1; });
    if (!visible.length) {
      var empty = document.createElement('div'); empty.className = 'list-empty';
      empty.textContent = fits.length ? 'Ничего не найдено.' : 'Пока нет фитов.'; list.appendChild(empty);
    }
    visible.forEach(function (fit) {
      var button = document.createElement('button'); button.className = 'fit-entry' + (fit.id === selected ? ' selected' : '');
      button.type = 'button'; button.setAttribute('data-id', fit.id);
      var ship = document.createElement('strong'); ship.textContent = fit.ship;
      var name = document.createElement('span'); name.textContent = fit.name;
      button.appendChild(ship); button.appendChild(name);
      button.addEventListener('click', function () { selected = fit.id; render(); }); list.appendChild(button);
    });
    var active = fits.find(function (fit) { return fit.id === selected; });
    $('welcome').hidden = !!active; $('fitView').hidden = !active;
    if (active) renderFit(active);
    $('editArea').hidden = true; $('eftText').hidden = false; $('editBtn').hidden = !active; $('nativeImportBtn').hidden = !active || !window.PYFA_DESKTOP;
  }
  function formatCount(value) { return String(Math.round(Number(value) || 0)).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ' '); }
  function mapLimit(items, limit, mapper) { var next = 0; var results = new Array(items.length); function worker() { if (next >= items.length) return Promise.resolve(); var index = next++; return Promise.resolve(mapper(items[index], index)).then(function (value) { results[index] = value; return worker(); }); } var workers = []; for (var i = 0; i < Math.min(limit, items.length); i++) workers.push(worker()); return Promise.all(workers).then(function () { return results; }); }
  function directJson(url, options) {
    return fetch(url, options).then(function (response) { return response.text().then(function (text) { var data; try { data = JSON.parse(text); } catch (e) { throw new Error('Прямой запрос вернул не-JSON. Возможна блокировка CORS/источника.'); } if (!response.ok) throw new Error(data.error || ('HTTP ' + response.status)); return data; }); });
  }
  function directKillList(payload) {
    if (Array.isArray(payload)) return payload;
    if (payload && typeof payload === 'object') {
      var keys = ['kills', 'killmails', 'kms', 'data', 'result'];
      for (var i = 0; i < keys.length; i++) { var value = payload[keys[i]]; if (Array.isArray(value)) return value; if (value && typeof value === 'object') { try { return directKillList(value); } catch (e) {} } }
      if (payload.victim && (payload.killmail_id || payload.killID || payload.id)) return [payload];
    }
    throw new Error('Zkillboard не вернул список киллмейлов.');
  }
  function reportFromEsi(kills, originalUrl, nameMap) {
    var normalized = [], pilots = Object.create(null);
    function nm(id, fallback) { return id && nameMap[id] ? nameMap[id] : (fallback || (id ? 'ID ' + id : 'Неизвестно')); }
    kills.forEach(function (raw, index) {
      var victimRaw = raw.victim || {}; var attackers = raw.attackers || []; var id = raw.killmail_id || raw.killID || raw.id || index + 1;
      var victim = { name: nm(victimRaw.character_id, victimRaw.character_name), ship: nm(victimRaw.ship_type_id, victimRaw.ship_type_name), ship_id: victimRaw.ship_type_id, alliance: nm(victimRaw.alliance_id, victimRaw.alliance_name || 'Без альянса'), corp: nm(victimRaw.corporation_id, victimRaw.corporation_name || 'Без корпорации'), damage: victimRaw.damage_taken || 0 };
      function add(person, side, damage, final) {
        var charId = person.character_id; var name = nm(charId, person.character_name); var key = String(charId || name);
        var p = pilots[key] || (pilots[key] = { id: key, name: name, ship: nm(person.ship_type_id, person.ship_type_name), alliance: nm(person.alliance_id, person.alliance_name || 'Без альянса'), corp: nm(person.corporation_id, person.corporation_name || 'Без корпорации'), fit_source: 'killmail', damage: 0, kills: 0, losses: 0, final_blows: 0, assists: 0, victim_damage_taken: 0, sides: [] });
        if (p.sides.indexOf(side) < 0) p.sides.push(side); p.damage += Number(damage || 0); if (final) p.final_blows++;
      }
      attackers.forEach(function (a) { add(a, 'attacker', a.damage_done, a.final_blow); });
      var victimId = victimRaw.character_id; if (victimId) { add(victimRaw, 'victim', 0, false); pilots[String(victimId)].losses++; pilots[String(victimId)].victim_damage_taken += Number(victim.damage || 0); }
      attackers.forEach(function (a) { var key = String(a.character_id || nm(null, a.character_name)); if (pilots[key]) { pilots[key].kills++; if (!a.final_blow) pilots[key].assists++; } });
      var destroyed = [], dropped = [];
      (victimRaw.items || []).forEach(function (item) { var typeId = item.item_type_id; var name = nm(typeId, 'Тип ' + (typeId || '?')); if (item.quantity_destroyed) destroyed.push({ name: name, qty: item.quantity_destroyed, type_id: typeId }); if (item.quantity_dropped) dropped.push({ name: name, qty: item.quantity_dropped, type_id: typeId }); });
      normalized.push({ id: String(id), victim: victim, victim_ship_id: victim.ship_id, attackers: attackers.length, items: { destroyed: destroyed, dropped: dropped }, url: 'https://zkillboard.com/kill/' + encodeURIComponent(id) + '/' });
    });
    var participants = Object.keys(pilots).map(function (key) { var p = pilots[key]; p.effectiveness = Math.round((p.kills * 2 + p.assists + p.final_blows * 2 + Math.min(p.damage / 1000000, 10)) / Math.max(p.losses, 1) * 10) / 10; return p; });
    return { source: 'zkillboard (browser direct)', url: originalUrl, fit_source: 'killmail', view_format: 'pyfa', participant_scope: 'battle', kills: normalized, participants: participants, summary: { kill_count: normalized.length, participant_count: participants.length, total_damage: participants.reduce(function (sum, p) { return sum + p.damage; }, 0), loss_count: participants.reduce(function (sum, p) { return sum + p.losses; }, 0) } };
  }
  function directPageKillIds(html) {
    var doc = new DOMParser().parseFromString(html, 'text/html'); var links = doc.querySelectorAll('a[href]'); var ids = Object.create(null);
    Array.prototype.forEach.call(links, function (link) {
      try { var path = new URL(link.getAttribute('href'), 'https://zkillboard.com').pathname; var match = path.match(/\/kill\/(\d+)/); if (match) ids[match[1]] = true; } catch (e) {}
    });
    return Object.keys(ids);
  }
  function directRelatedPage(url) {
    var parsed = new URL(url); var hosts = ['zkillboard.com', 'www.zkillboard.com'];
    function getPage(index, failures) {
      if (index >= hosts.length) return Promise.reject(new Error(failures.join(' · ')));
      var pageUrl = 'https://' + hosts[index] + parsed.pathname + parsed.search;
      return fetch(pageUrl, { mode: 'cors', headers: { 'Accept': 'text/html,application/xhtml+xml' } }).then(function (response) {
        return response.text().then(function (html) { if (!response.ok) throw new Error(hosts[index] + ' HTTP ' + response.status); return html; });
      }).then(function (html) {
        var ids = directPageKillIds(html).slice(0, 300); if (!ids.length) throw new Error(hosts[index] + ': HTML без ссылок на killmail');
        return mapLimit(ids, 4, function (id) {
          function getKill(hostIndex) {
            if (hostIndex >= hosts.length) return Promise.reject(new Error('killID ' + id + ': оба домена недоступны'));
            return directJson('https://' + hosts[hostIndex] + '/api/killID/' + encodeURIComponent(id) + '/', { headers: { 'Accept': 'application/json' }, mode: 'cors' }).then(directKillList).catch(function () { return getKill(hostIndex + 1); });
          }
          return getKill(0);
        }).then(function (groups) { return Array.prototype.concat.apply([], groups); });
      }).catch(function (error) { failures.push(error.message); return getPage(index + 1, failures); });
    }
    return getPage(0, []);
  }
  function finishDirectKillList(compact, originalUrl) {
    compact = compact.filter(function (k) { return !!(k.killmail_id || k.killID || k.id); });
    var seen = Object.create(null); compact = compact.filter(function (k) { var key = String(k.killmail_id || k.killID || k.id); if (seen[key]) return false; seen[key] = true; return true; });
    if (!compact.length) throw new Error('В related-отчёте не найдено киллмейлов.');
    return mapLimit(compact, 5, function (k) {
      var id = k.killmail_id || k.killID || k.id; var hash = k.hash || k.killmail_hash || (k.zkb && k.zkb.hash);
      if (!/^[a-f0-9]{20,64}$/i.test(String(hash || ''))) throw new Error('В ответе zKillboard нет ESI hash для killmail ' + id);
      return directJson('https://esi.evetech.net/latest/killmails/' + encodeURIComponent(id) + '/' + encodeURIComponent(hash) + '/?datasource=tranquility');
    }).then(function (kills) {
      var ids = Object.create(null);
      kills.forEach(function (k) { var objects = [k.victim].concat(k.attackers || []); objects.forEach(function (person) { ['character_id', 'corporation_id', 'alliance_id', 'ship_type_id', 'weapon_type_id'].forEach(function (field) { if (person && person[field]) ids[person[field]] = true; }); }); (k.victim.items || []).forEach(function (item) { if (item.item_type_id) ids[item.item_type_id] = true; }); });
      var idList = Object.keys(ids).map(Number); var batches = []; for (var i = 0; i < idList.length; i += 900) batches.push(idList.slice(i, i + 900));
      return mapLimit(batches, 3, function (batch) { return directJson('https://esi.evetech.net/latest/universe/names/?datasource=tranquility', { method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: JSON.stringify(batch) }); }).then(function (nameGroups) { var nameMap = Object.create(null); nameGroups.forEach(function (names) { names.forEach(function (item) { nameMap[item.id] = item.name; }); }); return reportFromEsi(kills, originalUrl, nameMap); });
    });
  }
  function loadZkillboardDirect(originalUrl) {
    var parsed; try { parsed = new URL(originalUrl); } catch (e) { return Promise.reject(new Error('Некорректная ссылка.')); }
    if (!/^(www\.)?zkillboard\.com$/i.test(parsed.hostname)) return Promise.reject(new Error('Прямой fallback поддерживает только zKillboard.'));
    var match = parsed.pathname.match(/\/related\/(\d+)\/(\d{12})/) || parsed.pathname.match(/\/kill\/(\d+)/);
    if (!match) return Promise.reject(new Error('Поддерживаются ссылки /related/system/timestamp/ и /kill/id/.'));
    var apiPath = match.length === 3 ? '/api/related/' + match[1] + '/' + match[2] + '/' : '/api/killID/' + match[1] + '/';
    function getRelatedApi(hostIndex) {
      var hosts = ['zkillboard.com', 'www.zkillboard.com'];
      if (hostIndex >= hosts.length) return Promise.reject(new Error('оба домена zKillboard недоступны'));
      return directJson('https://' + hosts[hostIndex] + apiPath, { headers: { 'Accept': 'application/json' }, mode: 'cors' }).catch(function (error) { if (hostIndex + 1 >= hosts.length) throw error; return getRelatedApi(hostIndex + 1); });
    }
    return getRelatedApi(0).then(function (payload) { return finishDirectKillList(directKillList(payload), originalUrl); }).catch(function (apiError) {
      if (match.length !== 3) throw apiError;
      return directRelatedPage(originalUrl).then(function (compact) { return finishDirectKillList(compact, originalUrl); }).catch(function (pageError) { throw new Error('API напрямую: ' + apiError.message + ' · HTML страницы: ' + pageError.message); });
    });
  }
  function showView(name) {
    var battles = name === 'battles'; $('fitsWorkspace').hidden = battles; $('battleWorkspace').hidden = !battles;
    $('showFits').classList.toggle('active', !battles); $('showBattles').classList.toggle('active', battles);
  }
  function validateBattle(data) {
    if (!data || !Array.isArray(data.participants) || !Array.isArray(data.kills) || !data.summary) throw new Error('Ожидается нормализованный Pyfa JSON с summary, participants и kills.');
    return data;
  }
  function importBattlePayload(payload) {
    if (payload && Array.isArray(payload.participants) && Array.isArray(payload.kills) && payload.summary) return Promise.resolve(payload);
    var sourceUrl = $('battleUrl').value.trim(); var parsedUrl;
    try { parsedUrl = new URL(sourceUrl); } catch (error) { return Promise.reject(new Error('Для сырого zKillboard JSON сначала укажите ссылку related report в поле URL.')); }
    if (parsedUrl.protocol !== 'https:' || !/^(www\.)?zkillboard\.com$/i.test(parsedUrl.hostname)) return Promise.reject(new Error('Для сырого zKillboard JSON сначала укажите ссылку related report в поле URL.'));
    try { return finishDirectKillList(directKillList(payload), sourceUrl); }
    catch (error) { return Promise.reject(new Error('JSON не похож на список zKillboard killID/hash: ' + error.message)); }
  }
  function battleNode(tag, text, className) { var node = document.createElement(tag); if (text !== undefined) node.textContent = String(text); if (className) node.className = className; return node; }
  function renderBattle(report) {
    battleReport = validateBattle(report); $('battleResults').hidden = false; $('battleStatus').textContent = (report.source || 'JSON') + ' · ' + (report.url || 'локальный отчёт');
    var summary = $('battleSummary'); summary.textContent = '';
    [[report.summary.kill_count || report.kills.length, 'уничтожений'], [report.summary.participant_count || report.participants.length, 'пилотов'], [report.summary.loss_count || 0, 'потерь'], [formatCount(report.summary.total_damage || 0), 'урон атакующих']].forEach(function (item) { var card = battleNode('div', undefined, 'battle-metric'); card.appendChild(battleNode('strong', item[0])); card.appendChild(battleNode('small', item[1])); summary.appendChild(card); });
    renderBattleInsights(report); renderPilots(); renderKills(); $('battleDetailTitle').textContent = 'Выберите участника или киллмейл'; $('battleDetail').textContent = 'Имена и показатели отображаются только в том виде, в котором они пришли в отчёте.';
  }
  function renderBattleInsights(report) {
    var root = $('battleInsights'); root.textContent = '';
    var participants = report.participants || []; var damages = participants.filter(function (p) { return Number(p.damage) > 0; }).sort(function (a, b) { return Number(b.damage) - Number(a.damage); });
    var total = Number(report.summary.total_damage) || participants.reduce(function (sum, p) { return sum + (Number(p.damage) || 0); }, 0);
    var finals = participants.filter(function (p) { return Number(p.final_blows) > 0; }).sort(function (a, b) { return Number(b.final_blows) - Number(a.final_blows); });
    var topThree = damages.slice(0, 3).reduce(function (sum, p) { return sum + Number(p.damage || 0); }, 0);
    function card(label, title, detail) { var box = battleNode('article', undefined, 'insight-card'); box.appendChild(battleNode('small', label)); box.appendChild(battleNode('strong', title)); box.appendChild(battleNode('p', detail)); root.appendChild(box); }
    if (damages.length && total > 0) {
      var lead = damages[0]; card('Наибольший урон', lead.name + ' · ' + formatCount(lead.damage), (Number(lead.damage) / total * 100).toFixed(1) + '% от суммы урона, указанного в загруженных killmail.');
      card('Концентрация урона', (topThree / total * 100).toFixed(1) + '% у трёх лидеров', 'Доля суммы урона трёх пилотов с наибольшим damage_done; это не оценка полезности или победы стороны.');
    } else {
      card('Урон', 'Нет данных', 'Во входных killmail отсутствуют значения урона атакующих.');
      card('Концентрация урона', 'Не рассчитана', 'Для расчёта нужны поля damage_done в killmail.');
    }
    if (finals.length) card('Финальные удары', finals[0].name + ' · ' + formatCount(finals[0].final_blows), 'Счётчик взят из отметок final_blow в killmail; не включает контроль, репарации и другие роли.');
    else card('Финальные удары', 'Нет данных', 'Ни в одном загруженном killmail не отмечен final_blow.');
    root.appendChild(battleNode('p', 'Автоматический срез описывает только загруженные killmail. Он не определяет победителя, тактическую ценность пилотов или полные фиты; результат зависит от полноты исходных данных.', 'insight-note'));
  }
  function renderPilots() {
    var list = $('pilotList'); list.textContent = ''; var q = $('pilotSearch').value.toLowerCase();
    var pilots = (battleReport ? battleReport.participants : []).filter(function (p) { return [p.name, p.ship, p.alliance, p.corp].join(' ').toLowerCase().indexOf(q) !== -1; });
    if (!pilots.length) list.appendChild(battleNode('div', 'Участники не найдены', 'list-empty'));
    pilots.forEach(function (p) { var button = battleNode('button', undefined, 'battle-entry'); button.type = 'button'; button.appendChild(battleNode('strong', p.name || 'Неизвестный пилот')); button.appendChild(battleNode('span', (p.ship || 'Неизвестный корабль') + ' · ' + (p.alliance || p.corp || 'Без альянса'))); button.appendChild(battleNode('small', formatCount(p.damage || 0) + ' урона · ' + (p.kills || 0) + ' участий · ' + (p.losses || 0) + ' потерь')); button.addEventListener('click', function () { showPilot(p); }); list.appendChild(button); });
  }
  function showPilot(p) {
    $('battleDetailTitle').textContent = (p.name || 'Неизвестный пилот') + ' · ' + (p.ship || 'Корабль неизвестен'); var panel = $('battleDetail'); panel.textContent = '';
    [['Корпорация', p.corp], ['Альянс', p.alliance], ['Урон', p.damage], ['Участия', p.kills], ['Финальные удары', p.final_blows], ['Потери', p.losses], ['Получено урона как жертва', p.victim_damage_taken]].forEach(function (row) { var line = battleNode('p', undefined, 'detail-line'); line.appendChild(battleNode('b', row[0] + ': ')); line.appendChild(document.createTextNode(row[1] == null ? 'нет данных' : String(row[1]))); panel.appendChild(line); });
    panel.appendChild(battleNode('p', 'Полный fit участника из killmail не восстанавливается; локальные фиты не подставляются.', 'warning'));
  }
  function renderKills() {
    var list = $('killList'); list.textContent = '';
    (battleReport ? battleReport.kills : []).forEach(function (k) { var button = battleNode('button', undefined, 'battle-entry'); button.type = 'button'; button.appendChild(battleNode('strong', 'Уничтожение ' + (k.id || '?') + ' · ' + ((k.victim || {}).name || 'Неизвестный пилот'))); button.appendChild(battleNode('span', ((k.victim || {}).ship || 'Корабль неизвестен') + ' · атакующих: ' + (k.attackers || 0))); button.addEventListener('click', function () { showKill(k); }); list.appendChild(button); });
    if (!list.children.length) list.appendChild(battleNode('div', 'В отчёте нет killmail.', 'list-empty'));
  }
  function showKill(k) {
    var victim = k.victim || {}; $('battleDetailTitle').textContent = 'Киллмейл ' + (k.id || '?') + ' · ' + (victim.name || 'Неизвестная жертва'); var panel = $('battleDetail'); panel.textContent = '';
    panel.appendChild(battleNode('p', (victim.ship || 'Корабль неизвестен') + ' · получено урона: ' + (victim.damage || 0), 'muted'));
    [['destroyed', 'Уничтожено'], ['dropped', 'Выпало']].forEach(function (part) { var section = battleNode('div', undefined, 'item-section'); section.appendChild(battleNode('h3', part[1])); var rows = ((k.items || {})[part[0]] || []); if (!rows.length) section.appendChild(battleNode('p', 'Нет сведений', 'muted')); rows.forEach(function (item) { section.appendChild(battleNode('p', (item.name || 'Неизвестный предмет') + ' × ' + (item.qty == null ? 1 : item.qty), 'detail-line')); }); panel.appendChild(section); });
    if (k.url) { var link = battleNode('a', 'Открыть killmail ↗'); link.href = k.url; link.target = '_blank'; link.rel = 'noopener'; panel.appendChild(link); }
    if (k.victim_ship_id && /^\d+$/.test(String(k.victim_ship_id))) { var similar = battleNode('a', 'Похожие киллы этого корабля ↗'); similar.href = 'https://zkillboard.com/ship/' + encodeURIComponent(k.victim_ship_id) + '/'; similar.target = '_blank'; similar.rel = 'noopener'; panel.appendChild(similar); }
    var partial = battleNode('button', 'Скопировать список имущества (не полный фит)', 'secondary'); partial.type = 'button'; partial.addEventListener('click', function () { var rows = ['Состав по killmail ' + (k.url || ''), (victim.ship || 'Неизвестный корабль') + ' — неполный список, не готовый фит.']; ['destroyed', 'dropped'].forEach(function (key) { ((k.items || {})[key] || []).forEach(function (item) { rows.push((key === 'destroyed' ? 'Уничтожено: ' : 'Выпало: ') + item.name + ' x' + item.qty); }); }); copyText(rows.join('\\n')); }); panel.appendChild(partial);
  }
  function copyText(text) { var box = document.createElement('textarea'); box.value = text; document.body.appendChild(box); box.select(); try { document.execCommand('copy'); toast('Скопировано в буфер обмена.'); } catch (e) { toast('Копирование не удалось.'); } box.remove(); }
  function renderTypeCatalog() {
    var list = $('typeResults'); if (!list) return; list.textContent = '';
    var query = $('typeSearch').value.trim().toLowerCase(); var category = $('categoryFilter').value;
    if (!typeData.length) { $('catalogStatus').textContent = 'Каталог недоступен'; return; }
    var matches = typeData.filter(function (item) { return (category === 'all' || String(item[6]) === category) && (!query || (item[1] + ' ' + item[2] + ' ' + item[4] + ' ' + item[5] + ' ' + item[0]).toLowerCase().indexOf(query) !== -1); }).slice(0, 30);
    $('catalogStatus').textContent = matches.length ? 'Найдено: ' + matches.length + (query ? '+' : ' показано') : 'Совпадений нет';
    matches.forEach(function (item) {
      var button = document.createElement('button'); button.type = 'button'; button.className = 'type-item';
      var title = document.createElement('strong'); title.textContent = item[2] || item[1];
      var meta = document.createElement('span'); meta.textContent = (item[5] || item[4]) + ' · #' + item[0];
      button.appendChild(title); button.appendChild(meta); button.addEventListener('click', function () {
        var area = $('eftEdit'); var lines = area.value.replace(/\\s+$/, ''); area.value = lines + (lines ? '\\n' : '') + item[1]; area.focus(); toast('Добавлено в EFT-текст: ' + item[1]);
      }); list.appendChild(button);
    });
  }
  function renderDogmaSummary(fit) {
    var root = $('dogmaSummary'); root.textContent = '';
    if (!typeData.length) { root.textContent = 'Загрузка snapshot dogma…'; return; }
    var hull = typesByName[fit.ship.toLowerCase()];
    if (!hull || hull[6] !== 6) { root.textContent = 'Корабль не распознан в локальном каталоге — базовая вместимость недоступна.'; return; }
    var attrs = hull[7] || {}; var cpu = 0; var pg = 0; var modules = 0; var rawLines = fit.raw.split('\n').slice(1);
    rawLines.forEach(function (line) {
      if (!line.trim()) return;
      var part = line.split(',')[0].trim(); var amountMatch = part.match(/\\s+x\\s*(\\d+)$/i); var amount = amountMatch ? Math.max(1, Number(amountMatch[1])) : 1;
      if (amountMatch) part = part.slice(0, amountMatch.index).trim();
      var item = typesByName[part.toLowerCase()]; if (!item || (item[6] !== 7 && item[6] !== 32)) return;
      cpu += Number((item[7] || {})[50] || 0) * amount; pg += Number((item[7] || {})[30] || 0) * amount; modules += amount;
    });
    var hullCpu = Number(attrs[48] || 0); var hullPg = Number(attrs[11] || 0);
    root.innerHTML = '';
    var title = document.createElement('div'); title.className = 'dogma-title'; title.textContent = 'БАЗОВЫЙ БЮДЖЕТ КОРПУСА · БЕЗ НАВЫКОВ И МОДИФИКАТОРОВ'; root.appendChild(title);
    var stats = document.createElement('div'); stats.className = 'dogma-grid';
    [["CPU", cpu, hullCpu], ["Powergrid", pg, hullPg]].forEach(function (entry) {
      var box = document.createElement('div'); box.className = 'dogma-cell'; var key = document.createElement('small'); key.textContent = entry[0]; var value = document.createElement('strong'); value.textContent = entry[1].toFixed(1) + ' / ' + entry[2].toFixed(1); var remaining = document.createElement('span'); remaining.textContent = 'базовый остаток: ' + (entry[2] - entry[1]).toFixed(1); if (entry[2] - entry[1] < 0) remaining.className = 'over'; box.appendChild(key); box.appendChild(value); box.appendChild(remaining); stats.appendChild(box);
    }); root.appendChild(stats);
    var slots = document.createElement('p'); slots.className = 'muted'; slots.textContent = 'Слоты корпуса (база): high ' + (attrs[14] || 0) + ' · medium ' + (attrs[13] || 0) + ' · low ' + (attrs[12] || 0) + ' · rigs ' + (attrs[1137] || 0) + ' · распознано модулей: ' + modules + '. Это предварительная сумма CPU/PG без навыков, эффектов, rigs, повреждений и модификаторов; EFT-строки могут содержать неполные/неустановленные предметы.'; root.appendChild(slots);
  }
  function renderRecognizedLines(fit) {
    var root = $('fitItems'); root.textContent = '';
    var lines = fit.raw.split('\n').slice(1).filter(function (line) { return line.trim(); });
    if (!typeData.length) { root.textContent = 'Загружается локальный каталог EVE…'; return; }
    lines.forEach(function (line) {
      var entries = line.split(',').map(function (part) { return part.trim().replace(/^(\\d+)\\s+x\\s+/i, '').replace(/\\s+x\\s*\\d+$/i, ''); }).filter(Boolean);
      entries.forEach(function (entry) {
        var item = typesByName[entry.toLowerCase()]; var row = document.createElement('div'); row.className = 'recognized-row';
        var name = document.createElement('span'); name.textContent = entry;
        var meta = document.createElement('small'); meta.textContent = item ? ((item[5] || item[4]) + ' · Type ID ' + item[0]) : 'не найден в локальном каталоге';
        if (!item) row.className += ' unknown'; row.appendChild(name); row.appendChild(meta); root.appendChild(row);
      });
    });
    if (!root.children.length) root.textContent = 'В EFT указаны только заголовок и пустые строки.';
  }
  function renderFit(fit) {
    safeText($('fitTitle'), fit.name); safeText($('fitMeta'), fit.ship + ' · импортирован ' + new Date(fit.created).toLocaleDateString());
    safeText($('shipStat'), fit.ship);
    var rows = fit.raw.split('\n').slice(1).filter(function (x) { return x.trim(); });
    var modules = rows.filter(function (x) { return !/\bx\s*\d+\s*$/i.test(x) && !/^\s*\d+\s+x\s+/i.test(x); }).length;
    var extras = rows.length - modules;
    safeText($('moduleStat'), String(modules) + ' строк'); safeText($('cargoStat'), extras ? String(extras) + ' строк с количеством' : 'не указано');
    safeText($('eftText'), fit.raw); renderRecognizedLines(fit); renderDogmaSummary(fit);
  }
  function importText(text) {
    var blocks = parseBlocks(text);
    if (!blocks.length) { $('importError').textContent = 'Не найден заголовок EFT вида [Корабль, Название фита]. Проверьте формат и попробуйте снова.'; return; }
    blocks.forEach(function (block) { fits.unshift({ id: id(), ship: block.ship, name: block.name, raw: block.raw, created: new Date().toISOString() }); });
    selected = fits[0].id; persist(); $('pasteDialog').close(); render(); toast('Импортировано фитов: ' + blocks.length);
  }
  function downloadFit(fit) {
    var blob = new Blob([fit.raw + '\n'], { type: 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob); var a = document.createElement('a');
    a.href = url; a.download = (fit.ship + ' - ' + fit.name).replace(/[\\/:*?"<>|]/g, '_') + '.eft';
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
  }
  function currentFit() { return fits.find(function (fit) { return fit.id === selected; }); }
  ['importTop', 'importEmpty', 'importWelcome'].forEach(function (key) { $(key).addEventListener('click', openImport); });
  $('pasteImport').addEventListener('click', function () { importText($('eftInput').value); });
  $('chooseFile').addEventListener('click', function () { $('filePicker').click(); });
  $('filePicker').addEventListener('change', function () {
    var file = this.files && this.files[0]; if (!file) return;
    var reader = new FileReader(); reader.onload = function () { $('eftInput').value = String(reader.result || ''); importText($('eftInput').value); };
    reader.onerror = function () { $('importError').textContent = 'Не удалось прочитать файл.'; }; reader.readAsText(file);
    this.value = '';
  });
  $('search').addEventListener('input', render);
  $('nativeImportBtn').addEventListener('click', function () { var fit = currentFit(); if (fit) window.location.href = 'pyfa://import?eft=' + encodeURIComponent(fit.raw); });
  $('exportBtn').addEventListener('click', function () {
    var fit = currentFit(); if (!fit) return;
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(fit.raw).then(function () { toast('EFT скопирован в буфер обмена.'); }, function () { downloadFit(fit); });
    else downloadFit(fit);
  });
  $('renameBtn').addEventListener('click', function () {
    var fit = currentFit(); if (!fit) return; var name = window.prompt('Название фита:', fit.name);
    if (name && name.trim()) { fit.name = name.trim(); fit.raw = fit.raw.replace(/^(\s*\[[^,\]]+,\s*)[^\]]+(\])/, function (_, prefix, suffix) { return prefix + fit.name + suffix; }); persist(); render(); }
  });
  $('deleteBtn').addEventListener('click', function () {
    var fit = currentFit(); if (!fit || !window.confirm('Удалить «' + fit.name + '» из локальной библиотеки?')) return;
    if (location.protocol.indexOf('http') === 0 && window.fetch) fetch('/api/fits/' + encodeURIComponent(fit.id), { method: 'DELETE' }).catch(function () {});
    fits = fits.filter(function (x) { return x.id !== fit.id; }); selected = fits.length ? fits[0].id : null; persist(); render(); toast('Фит удалён из библиотеки.');
  });
  $('editBtn').addEventListener('click', function () { var fit = currentFit(); if (!fit) return; $('eftEdit').value = fit.raw; $('eftText').hidden = true; $('editArea').hidden = false; $('eftEdit').focus(); });
  $('cancelEdit').addEventListener('click', function () { $('editArea').hidden = true; $('eftText').hidden = false; });
  $('saveEdit').addEventListener('click', function () {
    var fit = currentFit(); if (!fit) return; var blocks = parseBlocks($('eftEdit').value);
    if (blocks.length !== 1) { toast('Для редактирования нужен ровно один EFT-блок.'); return; }
    fit.raw = blocks[0].raw; fit.ship = blocks[0].ship; fit.name = blocks[0].name; persist(); render(); toast('Фит обновлён.');
  });
  $('backupExport').addEventListener('click', function () {
    var blob = new Blob([JSON.stringify({ format: 'pyfa-web-library', version: 1, exported: new Date().toISOString(), fits: fits }, null, 2)], { type: 'application/json' });
    var url = URL.createObjectURL(blob); var a = document.createElement('a'); a.href = url; a.download = 'pyfa-web-library.json'; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url); toast('Резервная копия скачана.');
  });
  $('backupImport').addEventListener('click', function () { $('backupPicker').click(); });
  $('backupPicker').addEventListener('change', function () {
    var file = this.files && this.files[0]; if (!file) return; var reader = new FileReader();
    reader.onload = function () {
      try {
        var data = JSON.parse(String(reader.result || ''));
        var candidates = Array.isArray(data) ? data : data.fits;
        if ((data.format && data.format !== 'pyfa-web-library') || !Array.isArray(candidates)) throw new Error('unsupported');
        var restored = candidates.filter(function (x) { return x && typeof x.raw === 'string' && parseBlocks(x.raw).length === 1; }).map(function (x) { var b = parseBlocks(x.raw)[0]; return { id: id(), ship: b.ship, name: b.name, raw: b.raw, created: new Date().toISOString() }; });
        if (!restored.length) throw new Error('empty');
        if (!window.confirm('Добавить фитов из копии: ' + restored.length + '? Существующие фиты останутся.')) return;
        fits = restored.concat(fits); selected = restored[0].id; persist(); render(); toast('Восстановлено фитов: ' + restored.length);
      } catch (e) { toast('Файл копии повреждён или имеет неподдерживаемый формат.'); }
    };
    reader.onerror = function () { toast('Не удалось прочитать JSON-файл.'); }; reader.readAsText(file); this.value = '';
  });
  $('typeSearch').addEventListener('input', renderTypeCatalog); $('categoryFilter').addEventListener('change', renderTypeCatalog);
  $('openZkillApi').addEventListener('click', function (event) {
    var parsed; try { parsed = new URL($('battleUrl').value.trim()); } catch (error) { event.preventDefault(); toast('Сначала укажите related-ссылку zKillboard.'); return; }
    if (!/^(www\.)?zkillboard\.com$/i.test(parsed.hostname)) { event.preventDefault(); toast('Этот способ работает для ссылки zKillboard.'); return; }
    var match = parsed.pathname.match(/\/related\/(\d+)\/(\d{12})/) || parsed.pathname.match(/\/kill\/(\d+)/);
    if (!match) { event.preventDefault(); toast('Не удалось распознать /related/ или /kill/ в ссылке.'); return; }
    this.href = 'https://zkillboard.com' + (match.length === 3 ? '/api/related/' + match[1] + '/' + match[2] + '/' : '/api/killID/' + match[1] + '/');
  });
  $('showFits').addEventListener('click', function () { showView('fits'); }); $('showBattles').addEventListener('click', function () { showView('battles'); });
  $('pilotSearch').addEventListener('input', renderPilots);
  $('parseBattle').addEventListener('click', function () { var payload; try { payload = JSON.parse($('battleJson').value); } catch (e) { $('battleStatus').textContent = 'Ошибка отчёта: ' + e.message; return; } $('parseBattle').disabled = true; $('battleStatus').textContent = 'Разбираю JSON killmail…'; importBattlePayload(payload).then(function (data) { renderBattle(data); $('battleJson').value = JSON.stringify(data, null, 2); }).catch(function (e) { $('battleStatus').textContent = 'Ошибка отчёта: ' + e.message; }).then(function () { $('parseBattle').disabled = false; }); });
  $('importBattleFile').addEventListener('click', function () { $('battleFile').click(); });
  $('battleFile').addEventListener('change', function () { var file = this.files && this.files[0]; if (!file) return; var reader = new FileReader(); reader.onload = function () { $('battleJson').value = String(reader.result || ''); var payload; try { payload = JSON.parse($('battleJson').value); } catch (e) { $('battleStatus').textContent = 'Некорректный JSON отчёта.'; return; } $('battleStatus').textContent = 'Разбираю JSON killmail…'; importBattlePayload(payload).then(function (data) { renderBattle(data); $('battleJson').value = JSON.stringify(data, null, 2); }).catch(function (e) { $('battleStatus').textContent = 'Ошибка отчёта: ' + e.message; }); }; reader.onerror = function () { $('battleStatus').textContent = 'Не удалось прочитать файл.'; }; reader.readAsText(file); this.value = ''; });
  $('loadBattle').addEventListener('click', function () {
    var url = $('battleUrl').value.trim(); if (!url) { $('battleStatus').textContent = 'Укажите ссылку на battle report.'; return; }
    $('loadBattle').disabled = true; $('battleStatus').textContent = 'Python backend загружает и нормализует киллмейлы…';
    fetch('/api/reports/load', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ url: url }) }).then(function (response) { return response.text().then(function (text) { var data; try { data = JSON.parse(text); } catch (e) { throw new Error('Сервер вернул HTML вместо API JSON (HTTP ' + response.status + '). Откройте web_client через Python server.py, а не статический HTTP-сервер.'); } if (!response.ok) throw new Error(data.error || 'Backend вернул ошибку'); return data; }); }).then(function (data) { renderBattle(data); $('battleJson').value = JSON.stringify(data, null, 2); }).catch(function (error) { $('battleStatus').textContent = 'Backend недоступен: ' + error.message + '. Пробую получить related напрямую из браузера…'; return loadZkillboardDirect(url).then(function (data) { renderBattle(data); $('battleJson').value = JSON.stringify(data, null, 2); $('battleStatus').textContent = 'Загружено напрямую через браузер · ' + data.kills.length + ' killmail'; }, function (directError) { $('battleStatus').textContent = 'Backend: ' + error.message + ' · Прямой запрос: ' + directError.message + '. Проверьте CORS/доступ к zKillboard или импортируйте JSON ниже.'; }); }).then(function () { $('loadBattle').disabled = false; });
  });
  $('catalogStatus').textContent = typeData.length ? typeData.length + ' предметов' : 'Каталог не загружен'; renderTypeCatalog();
  if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) navigator.serviceWorker.register('service-worker.js?v=7').catch(function () {});
  render(); loadServerFits();
})();
