// Tests for the SharePoint provisioning script (template and generated catalog script).
// Runs the browser script in a sandbox against an in-memory mock of the SharePoint REST API.
// Run: node --test tests/js/
// Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const WEB = 'https://contoso.sharepoint.com/sites/Test';

function mockSharePoint() {
  const state = { list: null, fields: new Set(['Title', 'ID', 'Created']), views: new Map(), items: new Map(), nextId: 1, writes: [], titleMerged: null };
  const reply = (status, body) => ({
    ok: status >= 200 && status < 300, status,
    headers: { get: () => null },
    json: async () => body, text: async () => (body === undefined ? '' : JSON.stringify(body))
  });
  const listBase = `${WEB}/_api/web/lists/getbytitle('`;
  async function fetch(url, init = {}) {
    const method = init.method || 'GET';
    const override = (init.headers || {})['X-HTTP-Method'];
    const body = init.body ? JSON.parse(init.body) : undefined;
    if (method !== 'GET' && !url.endsWith('/_api/contextinfo')) { state.writes.push({ url, override }); }
    if (url === `${WEB}/_api/contextinfo`) { return reply(200, { FormDigestValue: 'digest', FormDigestTimeoutSeconds: 1800 }); }
    if (url === `${WEB}/_api/web/lists` && method === 'POST') {
      state.list = { Id: 'list-guid', Title: body.Title, ListItemEntityTypeFullName: `SP.Data.${body.Title}ListItem` };
      return reply(201, { d: state.list });
    }
    if (!url.startsWith(listBase)) { return reply(400, { error: 'unexpected url ' + url }); }
    const rest = url.slice(url.indexOf("')") + 2);
    if (rest.startsWith('?$select=Id,Title,ListItemEntityTypeFullName')) { return state.list ? reply(200, { d: state.list }) : reply(404, {}); }
    if (rest.startsWith('/fields?')) { return reply(200, { d: { results: [...state.fields].map((n) => ({ InternalName: n })) } }); }
    if (rest === '/fields/createfieldasxml') {
      const name = /Name="([^"]+)"/.exec(body.parameters.SchemaXml)[1];
      state.fields.add(name);
      return reply(200, { d: { InternalName: name } });
    }
    if (rest === "/fields/getbyinternalnameortitle('Title')") { state.titleMerged = body; return reply(204); }
    if (rest.startsWith('/views?')) { return reply(200, { d: { results: [...state.views.keys()].map((t) => ({ Title: t, Id: t })) } }); }
    if (rest === '/views') { state.views.set(body.Title, { fields: [], default: false }); return reply(201, { d: { Id: body.Title } }); }
    let m = /^\/views\/getbytitle\('([^']+)'\)(.*)$/.exec(rest);
    if (m) {
      const view = state.views.get(decodeURIComponent(m[1]));
      if (m[2] === '/viewfields/removeallviewfields') { view.fields = []; return reply(200, { d: {} }); }
      const add = /^\/viewfields\/addviewfield\('([^']+)'\)$/.exec(m[2]);
      if (add) { view.fields.push(decodeURIComponent(add[1])); return reply(200, { d: {} }); }
      if (m[2] === '' && override === 'MERGE') { view.default = !!body.DefaultView; return reply(204); }
    }
    if (rest.startsWith('/items?')) { return reply(200, { d: { results: [...state.items.values()].map((i) => ({ Id: i.Id, Title: i.Title })) } }); }
    if (rest === '/items' && method === 'POST') {
      const id = state.nextId++;
      state.items.set(id, { ...body, Id: id });
      return reply(201, { d: { Id: id } });
    }
    m = /^\/items\((\d+)\)$/.exec(rest);
    if (m && override === 'MERGE') { const id = Number(m[1]); state.items.set(id, { ...state.items.get(id), ...body, Id: id }); return reply(204); }
    return reply(400, { error: 'unhandled ' + method + ' ' + rest });
  }
  return { state, fetch };
}

async function runScript(code, sp, options = {}) {
  let source = code;
  if (options.dryRun) { source = source.replace('dryRun: false', 'dryRun: true'); }
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    fetch: sp.fetch, setTimeout, location: { href: `${WEB}/SitePages/Home.aspx` },
    _spPageContextInfo: { webAbsoluteUrl: WEB }
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(source, sandbox);
  return sandbox.window.__spProvision;
}

function miniScript() {
  const template = fs.readFileSync(path.join(root, 'scripts', 'python', 'templates', 'provision-sharepoint-list.js'), 'utf8');
  const spec = {
    list: { title: 'TestList', description: 'test', baseTemplate: 100, enableVersioning: true },
    title: { name: 'Title', description: 'key', indexed: true, unique: true },
    fields: [
      { name: 'Topic_text', typeLabel: 'Single line of text', schemaXml: '<Field Type="Text" Name="Topic_text" StaticName="Topic_text" DisplayName="Topic_text" />' },
      { name: 'Count_num', typeLabel: 'Number', schemaXml: '<Field Type="Number" Name="Count_num" StaticName="Count_num" DisplayName="Count_num" />' },
      { name: 'Link_url', typeLabel: 'Hyperlink', schemaXml: '<Field Type="URL" Name="Link_url" StaticName="Link_url" DisplayName="Link_url" />' }
    ],
    views: [{ title: 'By Topic', default: true, rowLimit: 100, query: '<OrderBy><FieldRef Name="Count_num" /></OrderBy>', fields: ['Title', 'Topic_text'] }]
  };
  const items = [
    { Title: 'A-001', Topic_text: 'Alpha', Count_num: 1, Link_url: { url: 'https://example.org/a', description: 'A doc' } },
    { Title: 'A-002', Topic_text: 'Alpha', Count_num: 2, Link_url: null }
  ];
  return template.replace('/*__SPEC__*/null', JSON.stringify(spec)).replace('/*__ITEMS__*/[]', JSON.stringify(items));
}

test('template refuses to run without generated data', async () => {
  const template = fs.readFileSync(path.join(root, 'scripts', 'python', 'templates', 'provision-sharepoint-list.js'), 'utf8');
  await assert.rejects(runScript(template, mockSharePoint()), /template/i);
});

test('fresh site: creates list, exact columns, view and items', async () => {
  const sp = mockSharePoint();
  const result = await runScript(miniScript(), sp);
  assert.equal(sp.state.list.Title, 'TestList');
  for (const name of ['Topic_text', 'Count_num', 'Link_url']) { assert.ok(sp.state.fields.has(name), name); }
  assert.deepEqual(sp.state.titleMerged.Indexed, true);
  assert.equal(sp.state.titleMerged.EnforceUniqueValues, true);
  assert.deepEqual(sp.state.views.get('By Topic'), { fields: ['Title', 'Topic_text'], default: true });
  assert.equal(result.added, 2);
  assert.equal(result.columnsAdded, 3);
  const first = [...sp.state.items.values()].find((i) => i.Title === 'A-001');
  assert.deepEqual(first.Link_url, { __metadata: { type: 'SP.FieldUrlValue' }, Url: 'https://example.org/a', Description: 'A doc' });
  assert.equal(first.__metadata.type, 'SP.Data.TestListListItem');
});

test('re-run is idempotent: no duplicate columns, views or items', async () => {
  const sp = mockSharePoint();
  await runScript(miniScript(), sp);
  const result = await runScript(miniScript(), sp);
  assert.equal(result.columnsAdded, 0);
  assert.equal(result.added, 0);
  assert.equal(result.updated, 2);
  assert.equal(sp.state.items.size, 2);
  assert.equal(sp.state.views.size, 1);
});

test('dry run makes no changes', async () => {
  const sp = mockSharePoint();
  const result = await runScript(miniScript(), sp, { dryRun: true });
  assert.equal(result.dryRun, true);
  assert.equal(result.added, 2);
  assert.equal(sp.state.writes.length, 0);
  assert.equal(sp.state.list, null);
});

test('generated catalog script provisions every column and skill', async () => {
  const dist = path.join(root, 'dist');
  const file = fs.readdirSync(dist).filter((f) => /^v\d+\.\d+\.\d+_SP_HASCompetencyCatalog_Provision\.js$/.test(f)).sort().pop();
  assert.ok(file, 'generated provisioning script not found in dist/');
  const code = fs.readFileSync(path.join(dist, file), 'utf8');
  const sp = mockSharePoint();
  const result = await runScript(code, sp);
  const catalogDir = path.join(root, 'src', 'data', 'catalog');
  const json = fs.readdirSync(catalogDir).filter((f) => f.endsWith('_CompetencyCatalog.json')).sort().pop();
  const catalog = JSON.parse(fs.readFileSync(path.join(catalogDir, json), 'utf8'));
  assert.equal(result.failed, 0);
  assert.equal(result.added, catalog.skills.length);
  assert.equal(sp.state.items.size, catalog.skills.length);
  assert.ok(sp.state.fields.has('ResponseIndex_num') && sp.state.fields.has('SkillText_mtext'));
  assert.ok(sp.state.views.get('By System and Topic').default);
  const sample = [...sp.state.items.values()].find((i) => i.Title === catalog.skills[0].key);
  assert.equal(sample.ResponseIndex_num, catalog.skills[0].index);
  for (const field of Object.keys(sample)) {
    if (field === '__metadata' || field === 'Id') { continue; }
    assert.ok(field.length <= 32, `${field} longer than 32 characters`);
  }
});
