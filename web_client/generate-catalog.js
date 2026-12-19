'use strict';
/* Rebuild the compact browser catalogue from Pyfa's checked-in EVE SDE snapshot. */
var fs = require('fs'); var path = require('path');
var root = path.resolve(__dirname, '..', 'staticdata', 'fsd_built');
var out = path.join(__dirname, 'data', 'fitting-types.json');
var jsOut = path.join(__dirname, 'data', 'fitting-types.js');
var allowed = [6, 7, 8, 18, 20, 32, 87];
function readShards(prefix) {
  var files = fs.readdirSync(root).filter(function (name) { return name.indexOf(prefix + '.') === 0 && name.endsWith('.json'); }).sort();
  return files.reduce(function (result, file) { Object.assign(result, JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'))); return result; }, {});
}
var categories = readShards('categories'); var groups = readShards('groups');
var selectedGroups = {};
Object.keys(groups).forEach(function (key) { var g = groups[key]; if (allowed.indexOf(g.categoryID) !== -1) selectedGroups[key] = g; });
var items = [];
var dogma = {};
var dogmaFiles = fs.readdirSync(root).filter(function (name) { return name.indexOf('typedogma.') === 0 && name.endsWith('.json'); }).sort();
dogmaFiles.forEach(function (file) {
  var shard = JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'));
  Object.keys(shard).forEach(function (id) {
    var attrs = {}; (shard[id].dogmaAttributes || []).forEach(function (entry) { if ([11, 12, 13, 14, 30, 48, 50, 1137].indexOf(entry.attributeID) !== -1) attrs[entry.attributeID] = entry.value; });
    if (Object.keys(attrs).length) dogma[id] = attrs;
  });
});
var typeFiles = fs.readdirSync(root).filter(function (name) { return name.indexOf('types.') === 0 && name.endsWith('.json'); }).sort();
typeFiles.forEach(function (file) {
  var types = JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'));
  Object.keys(types).forEach(function (key) {
    var type = types[key]; var group = selectedGroups[String(type.groupID)]; if (!type.published || !group) return;
    var names = type.typeName || {}; var groupNames = group.groupName || {}; var en = names['en-us'] || names.en || Object.keys(names).map(function (lang) { return names[lang]; })[0];
    if (!en) return;
    items.push([Number(key), en, names.ru || en, type.groupID, groupNames['en-us'] || '', groupNames.ru || groupNames['en-us'] || '', group.categoryID, dogma[key] || {}]);
  });
});
items.sort(function (a, b) { return a[1].toLowerCase().localeCompare(b[1].toLowerCase(), 'en') || a[0] - b[0]; });
var output = { source: 'Pyfa staticdata/fsd_built (EVE SDE-derived, local snapshot)', categories: {}, fields: ['type_id', 'name_en', 'name_ru', 'group_id', 'group_en', 'group_ru', 'category_id', 'base_dogma_attributes'], items: items };
allowed.forEach(function (id) { var names = (categories[String(id)] || {}).categoryName || {}; output.categories[String(id)] = { en: names['en-us'] || '', ru: names.ru || '' }; });
fs.mkdirSync(path.dirname(out), { recursive: true }); var serialized = JSON.stringify(output); fs.writeFileSync(out, serialized); fs.writeFileSync(jsOut, 'window.PYFA_TYPE_CATALOG=' + serialized + ';');
console.log('Wrote ' + items.length + ' fitting types to ' + out + ' and ' + jsOut);
