/* Dependency-free smoke tests for the browser EFT parser and model: node test.js */
'use strict';
var fs = require('fs'); var vm = require('vm'); var assert = require('assert');
function Element(id) { this.id = id; this.value = ''; this.hidden = false; this.handlers = {}; this.children = []; this.classList = { add: function () {}, remove: function () {}, toggle: function () {} }; this.className = ''; this._text = ''; Object.defineProperty(this, 'textContent', { get: function () { return this._text + this.children.map(function (x) { return x.textContent; }).join(' '); }, set: function (v) { this._text = String(v); this.children = []; } }); }
Element.prototype.addEventListener = function (name, fn) { this.handlers[name] = fn; };
Element.prototype.appendChild = function (child) { this.children.push(child); return child; };
Element.prototype.setAttribute = function (key, value) { this[key] = value; };
Element.prototype.remove = function () {};
Element.prototype.focus = function () {};
Element.prototype.select = function () {};
Element.prototype.showModal = function () {};
Element.prototype.close = function () {};
var elements = {};
var document = { getElementById: function (id) { return elements[id] || (elements[id] = new Element(id)); }, createElement: function (tag) { return new Element(tag); }, body: new Element('body') };
var store = {};
var fullCatalog = JSON.parse(fs.readFileSync(__dirname + '/data/fitting-types.json', 'utf8')).items;
var smallCatalog = fullCatalog.filter(function (item) { return item[1] === 'Rifter' || item[1] === '200mm AutoCannon I'; });
var context = { document: document, localStorage: { getItem: function (key) { return store[key] || null; }, setItem: function (key, value) { store[key] = value; } },
  window: { clearTimeout: function () {}, setTimeout: function () { return 1; }, prompt: function () { return null; }, confirm: function () { return true; }, PYFA_DESKTOP: true, location: { href: '' }, PYFA_TYPE_CATALOG: { items: smallCatalog } },
  navigator: {}, location: { protocol: 'file:' }, Blob: function () {}, URL: require('url').URL, Date: Date, Math: Math, JSON: JSON, String: String, Array: Array, RegExp: RegExp, DOMParser: MockDOMParser, setTimeout: function () { return 1; } };
var browserPageFallback = false;
function MockDOMParser() {}
MockDOMParser.prototype.parseFromString = function (html) { var matches = []; String(html).replace(/href=[\"']([^\"']+)[\"']/g, function (_, href) { matches.push({ getAttribute: function () { return href; } }); }); return { querySelectorAll: function () { return matches; } }; };
var browserKill = { killmail_id: 777, victim: { character_id: 1, corporation_id: 10, alliance_id: 0, ship_type_id: 2, damage_taken: 123, items: [{ item_type_id: 99, quantity_destroyed: 1 }] }, attackers: [{ character_id: 3, corporation_id: 30, ship_type_id: 4, damage_done: 123, final_blow: true }] };
context.fetch = function (url) {
  var result;
  if (url === '/api/reports/load') result = { status: 422, ok: false, data: { error: 'TLS unavailable' } };
  else if (browserPageFallback && String(url).indexOf('/related/31002026/202612182000/') !== -1 && String(url).indexOf('zkillboard.com') !== -1) return Promise.resolve({ ok: true, status: 200, text: function () { return Promise.resolve('<a href="/kill/777/">KM</a>'); } });
  else if (browserPageFallback && String(url).indexOf('/api/related/31002026/202612182000/') !== -1) return Promise.reject(new Error('related API blocked'));
  else if (browserPageFallback && String(url).indexOf('/api/killID/777/') !== -1) result = { status: 200, ok: true, data: [{ killmail_id: 777, hash: 'a'.repeat(40) }] };
  else if (String(url).indexOf('/api/related/31002026/202612182000/') !== -1) result = { status: 200, ok: true, data: [{ killmail_id: 777, hash: 'a'.repeat(40) }] };
  else if (String(url).indexOf('/killmails/777/') !== -1) result = { status: 200, ok: true, data: browserKill };
  else if (String(url).indexOf('/universe/names/') !== -1) result = { status: 200, ok: true, data: [{ id: 1, name: 'Victim' }, { id: 10, name: 'Corp' }, { id: 2, name: 'Rifter' }, { id: 3, name: 'Killer' }, { id: 30, name: 'Killer Corp' }, { id: 4, name: 'Heron' }, { id: 99, name: 'Module' }] };
  else return Promise.reject(new Error('Unexpected URL: ' + url));
  return Promise.resolve({ ok: result.ok, status: result.status, text: function () { return Promise.resolve(JSON.stringify(result.data)); } });
};
(async function () {
  vm.runInNewContext(fs.readFileSync(__dirname + '/app.js', 'utf8'), context);
  elements.showBattles.handlers.click(); document.getElementById('battleJson').value = JSON.stringify({ source: 'fixture', summary: { kill_count: 1, participant_count: 1, loss_count: 1, total_damage: 2500 }, participants: [{ id: 'p1', name: 'Pilot', ship: 'Rifter', damage: 2500, kills: 1, losses: 0 }], kills: [{ id: 'k1', victim: { name: 'Victim', ship: 'Heron' }, attackers: 1, items: { destroyed: [], dropped: [] }, url: 'https://zkillboard.com/kill/1/' }] });
  elements.parseBattle.handlers.click(); await new Promise(function (resolve) { setTimeout(resolve, 0); }); assert.strictEqual(elements.battleResults.hidden, false, 'renders uploaded battle report'); assert(elements.battleInsights.textContent.indexOf('Pilot') !== -1 && elements.battleInsights.textContent.indexOf('100.0%') !== -1, 'derives damage concentration only from report values'); assert(elements.pilotList.textContent.indexOf('Pilot') !== -1, 'lists report participants'); assert(elements.killList.textContent.indexOf('Victim') !== -1, 'lists report killmails'); elements.showFits.handlers.click();
  document.getElementById('eftInput').value = '[Rifter, Test fit]\n[Empty High slot]\n\n[Heron, Scanner]\nCore Probe Launcher I'; elements.pasteImport.handlers.click();
  var saved = JSON.parse(store['pyfa-web-fits-v1']);
  assert.strictEqual(saved.length, 2, 'imports multiple blocks'); assert.strictEqual(saved[0].ship, 'Heron');
  assert.strictEqual(saved[1].raw, '[Rifter, Test fit]\n[Empty High slot]'); assert.strictEqual(elements.fitTitle.textContent, 'Scanner'); assert.strictEqual(elements.nativeImportBtn.hidden, false);
  elements.nativeImportBtn.handlers.click(); assert(context.window.location.href.indexOf('pyfa://import?eft=') === 0, 'offers native Pyfa import bridge');
  elements.editBtn.handlers.click(); elements.eftEdit.value = '[Heron, Updated]\nCore Probe Launcher I\nCore Scanner Probe I'; elements.saveEdit.handlers.click();
  saved = JSON.parse(store['pyfa-web-fits-v1']); assert.strictEqual(saved[0].name, 'Updated', 'edits and persists fit');
  assert.strictEqual(saved[0].raw, '[Heron, Updated]\nCore Probe Launcher I\nCore Scanner Probe I');
  document.getElementById('eftInput').value = '[Rifter, Test resource fit]\n200mm AutoCannon I'; elements.pasteImport.handlers.click();
  await new Promise(function (resolve) { setImmediate(resolve); });
  var summary = elements.dogmaSummary.textContent;
  assert(summary.indexOf('CPU') !== -1 && summary.indexOf('9.0 / 130.0') !== -1, 'calculates base CPU load from dogma');
  assert(summary.indexOf('Powergrid') !== -1 && summary.indexOf('4.0 / 41.0') !== -1, 'calculates base powergrid load from dogma');
  document.getElementById('battleUrl').value = 'https://zkillboard.com/related/31002026/202612182000/'; elements.loadBattle.handlers.click();
  await new Promise(function (resolve) { setTimeout(resolve, 0); });
  assert.strictEqual(elements.battleStatus.textContent, 'Загружено напрямую через браузер · 1 killmail', 'falls back to direct browser-side zKillboard/ESI reads');
  assert(elements.killList.textContent.indexOf('Victim') !== -1, 'direct fallback renders the returned killmail');
  browserPageFallback = true; elements.loadBattle.handlers.click(); await new Promise(function (resolve) { setTimeout(resolve, 0); });
  assert.strictEqual(elements.battleStatus.textContent, 'Загружено напрямую через браузер · 1 killmail', 'falls back to parsing kill links from the related HTML page');
  browserPageFallback = false; document.getElementById('battleUrl').value = 'https://zkillboard.com/related/31002026/202612182000/'; document.getElementById('battleJson').value = JSON.stringify([{ killmail_id: 777, hash: 'a'.repeat(40) }]); elements.parseBattle.handlers.click(); await new Promise(function (resolve) { setTimeout(resolve, 0); });
  assert.strictEqual(elements.battleResults.hidden, false, 'imports compact zKillboard ID/hash JSON and resolves ESI killmail data');
  console.log('Pyfa Web tests passed: fit library, dogma, battle JSON, direct API/page fallbacks and compact zKillboard JSON import.');
})().catch(function (error) { console.error(error); process.exitCode = 1; });
