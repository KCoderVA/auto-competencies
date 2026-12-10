/*
 * SharePoint list provisioning script (template).
 * The build script scripts/python/build_sp_catalog_workbook.py fills in SPEC and ITEMS and writes the
 * runnable copy to dist/vX.Y.Z_SP_<List>_Provision.js. Do not paste this template itself.
 *
 * What the generated script does, as the signed-in user, through the SharePoint REST API:
 *   1. creates the list if it does not exist (custom list, version history on);
 *   2. adds every column with its exact internal name (decision D-019), e.g. TopicName_text;
 *      existing columns are left as they are;
 *   3. makes Title indexed and unique, then verifies that every internal name exists;
 *   4. creates the views that do not exist yet (the first one becomes the default view);
 *   5. creates or updates one item per row, matched by Title (re-running never duplicates items).
 * Items that exist in the list but not in this catalog are reported, never deleted.
 *
 * Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
 */
(function () {
  'use strict';

  // ---- Options: change before pasting ------------------------------------------------------
  var OPTIONS = {
    dryRun: false,     // true = only report what would be created or updated; changes nothing
    concurrency: 4,    // parallel item requests
    skipItems: false   // true = create the list, columns and views only
  };

  var SPEC = /*__SPEC__*/null;
  var ITEMS = /*__ITEMS__*/[];

  var MERGE = { 'X-HTTP-Method': 'MERGE', 'IF-MATCH': '*' };

  function sleep(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }
  function log() { console.log.apply(console, ['%c[provision]', 'color:#205493;font-weight:bold'].concat([].slice.call(arguments))); }
  function warn() { console.warn.apply(console, ['[provision]'].concat([].slice.call(arguments))); }
  function odataString(value) { return encodeURIComponent(String(value).replace(/'/g, "''")); }

  async function run() {
    if (!SPEC || !SPEC.list) { throw new Error('This is the template. Paste the generated dist/..._Provision.js file instead.'); }
    var ctx = (typeof _spPageContextInfo !== 'undefined') ? _spPageContextInfo : null;
    var match = /^(https:\/\/[^\/]+(?:\/(?:sites|teams)\/[^\/?#]+)?)/i.exec(location.href);
    var web = (ctx && ctx.webAbsoluteUrl) || (match && match[1]);
    if (!web || !/\.sharepoint\.(com|us)/i.test(web)) {
      throw new Error('Open the target SharePoint site in this tab first (for example https://<tenant>.sharepoint.com/sites/<site>).');
    }
    var listTitle = SPEC.list.title;
    var listUrl = web + "/_api/web/lists/getbytitle('" + odataString(listTitle) + "')";

    var digest = '';
    var digestUntil = 0;
    async function formDigest() {
      if (digest && Date.now() < digestUntil) { return digest; }
      var response = await fetch(web + '/_api/contextinfo', {
        method: 'POST', credentials: 'include', headers: { Accept: 'application/json;odata=nometadata' }
      });
      if (!response.ok) { throw new Error('contextinfo -> HTTP ' + response.status); }
      var info = await response.json();
      digest = info.FormDigestValue;
      digestUntil = Date.now() + Math.max(60, (info.FormDigestTimeoutSeconds || 1800) - 120) * 1000;
      return digest;
    }

    async function call(method, url, body, extraHeaders) {
      var headers = { Accept: 'application/json;odata=verbose' };
      if (method !== 'GET') {
        headers['X-RequestDigest'] = await formDigest();
        headers['Content-Type'] = 'application/json;odata=verbose';
      }
      Object.keys(extraHeaders || {}).forEach(function (k) { headers[k] = extraHeaders[k]; });
      for (var attempt = 1; ; attempt++) {
        var response = await fetch(url, {
          method: method === 'GET' ? 'GET' : 'POST',
          credentials: 'include',
          headers: headers,
          body: body === undefined ? undefined : JSON.stringify(body)
        });
        if ((response.status === 429 || response.status === 503) && attempt < 6) {
          var wait = Number(response.headers.get('Retry-After')) || 2 * attempt;
          warn('Throttled; retrying in ' + wait + ' s');
          await sleep(wait * 1000);
          continue;
        }
        if (response.status === 404 && method === 'GET') { return null; }
        if (!response.ok) {
          var text = await response.text();
          throw new Error(method + ' ' + url + ' -> HTTP ' + response.status + ': ' + text.slice(0, 500));
        }
        if (response.status === 204) { return {}; }
        var raw = await response.text();
        return raw ? (JSON.parse(raw).d || {}) : {};
      }
    }

    var dry = !!OPTIONS.dryRun;
    log('Site: ' + web);
    log('List: ' + listTitle + ' | ' + SPEC.fields.length + ' columns | ' + ITEMS.length + ' items' + (dry ? ' | DRY RUN (no changes)' : ''));

    // 1. List
    var list = await call('GET', listUrl + '?$select=Id,Title,ListItemEntityTypeFullName');
    if (!list) {
      log('Creating list ' + listTitle);
      if (!dry) {
        list = await call('POST', web + '/_api/web/lists', {
          __metadata: { type: 'SP.List' }, BaseTemplate: SPEC.list.baseTemplate || 100, Title: listTitle,
          Description: SPEC.list.description || '', EnableVersioning: SPEC.list.enableVersioning !== false
        });
      }
    } else {
      log('List exists.');
    }
    var listExists = !!(list && list.Id);

    // 2. Columns
    var existing = {};
    if (listExists) {
      var fieldResponse = await call('GET', listUrl + '/fields?$select=InternalName&$top=500');
      (fieldResponse.results || []).forEach(function (f) { existing[f.InternalName] = true; });
    }
    var created = 0;
    for (var i = 0; i < SPEC.fields.length; i++) {
      var field = SPEC.fields[i];
      if (field.name === 'Title' || existing[field.name]) { continue; }
      log('Adding column ' + field.name + ' (' + field.typeLabel + ')');
      created++;
      if (!dry) {
        await call('POST', listUrl + '/fields/createfieldasxml', {
          parameters: { __metadata: { type: 'SP.XmlSchemaFieldCreationInformation' }, SchemaXml: field.schemaXml, Options: 12 }
        });
      }
    }
    if (!dry && SPEC.title) {
      await call('POST', listUrl + "/fields/getbyinternalnameortitle('Title')", {
        __metadata: { type: 'SP.Field' }, Description: SPEC.title.description || '',
        Indexed: !!SPEC.title.indexed, EnforceUniqueValues: !!SPEC.title.unique
      }, MERGE);
    }
    if (!dry) {
      var check = await call('GET', listUrl + '/fields?$select=InternalName&$top=500');
      var names = {};
      (check.results || []).forEach(function (f) { names[f.InternalName] = true; });
      var missing = SPEC.fields.filter(function (f) { return !names[f.name]; }).map(function (f) { return f.name; });
      if (missing.length) { throw new Error('Columns missing after creation (unexpected internal names?): ' + missing.join(', ')); }
      log('All ' + SPEC.fields.length + ' columns present with their exact internal names.');
    }

    // 3. Views
    var viewTitles = {};
    if (listExists) {
      var viewResponse = await call('GET', listUrl + '/views?$select=Title,Id');
      (viewResponse.results || []).forEach(function (v) { viewTitles[v.Title] = true; });
    }
    for (var v = 0; v < (SPEC.views || []).length; v++) {
      var view = SPEC.views[v];
      if (viewTitles[view.title]) { log('View exists: ' + view.title); continue; }
      log('Creating view ' + view.title);
      if (dry) { continue; }
      await call('POST', listUrl + '/views', {
        __metadata: { type: 'SP.View' }, Title: view.title, PersonalView: false,
        ViewQuery: view.query, RowLimit: view.rowLimit || 100, Paged: true
      });
      var viewUrl = listUrl + "/views/getbytitle('" + odataString(view.title) + "')";
      await call('POST', viewUrl + '/viewfields/removeallviewfields');
      for (var vf = 0; vf < view.fields.length; vf++) {
        await call('POST', viewUrl + "/viewfields/addviewfield('" + odataString(view.fields[vf]) + "')");
      }
      if (view.default) {
        await call('POST', viewUrl, { __metadata: { type: 'SP.View' }, DefaultView: true }, MERGE);
      }
    }

    // 4. Items
    var result = { columnsAdded: created, added: 0, updated: 0, failed: 0, notInCatalog: 0, dryRun: dry };
    if (OPTIONS.skipItems) { log('Items skipped (skipItems = true).'); return result; }
    var entityType = (list && list.ListItemEntityTypeFullName) || ('SP.Data.' + listTitle + 'ListItem');
    var idByTitle = {};
    if (listExists) {
      var next = listUrl + '/items?$select=Id,Title&$top=5000';
      while (next) {
        var page = await call('GET', next);
        (page.results || []).forEach(function (item) { idByTitle[item.Title] = item.Id; });
        next = page.__next || null;
      }
    }
    function toBody(item) {
      var body = { __metadata: { type: entityType } };
      Object.keys(item).forEach(function (k) {
        var value = item[k];
        if (value && typeof value === 'object' && 'url' in value) {
          body[k] = { __metadata: { type: 'SP.FieldUrlValue' }, Url: value.url, Description: value.description || value.url };
        } else {
          body[k] = value;
        }
      });
      return body;
    }
    var queue = ITEMS.slice();
    var done = 0;
    async function worker() {
      while (queue.length) {
        var item = queue.shift();
        var id = idByTitle[item.Title];
        try {
          if (dry) {
            if (id) { result.updated++; } else { result.added++; }
          } else if (id) {
            await call('POST', listUrl + '/items(' + id + ')', toBody(item), MERGE);
            result.updated++;
          } else {
            await call('POST', listUrl + '/items', toBody(item));
            result.added++;
          }
        } catch (error) {
          result.failed++;
          warn(item.Title + ': ' + error.message);
        }
        done++;
        if (done % 100 === 0) { log(done + ' / ' + ITEMS.length + ' items'); }
      }
    }
    var workers = [];
    for (var w = 0; w < Math.max(1, OPTIONS.concurrency); w++) { workers.push(worker()); }
    await Promise.all(workers);
    var known = {};
    ITEMS.forEach(function (item) { known[item.Title] = true; });
    var extra = Object.keys(idByTitle).filter(function (t) { return !known[t]; });
    result.notInCatalog = extra.length;
    if (extra.length) { warn(extra.length + ' list items are not in this catalog and were left unchanged: ' + extra.slice(0, 20).join(', ')); }
    log((dry ? 'Dry run complete. Would add ' : 'Done. Added ') + result.added + ', ' + (dry ? 'would update ' : 'updated ') + result.updated +
        ', failed ' + result.failed + '. Columns ' + (dry ? 'to add: ' : 'added: ') + created + '.');
    return result;
  }

  var promise = run();
  if (typeof window !== 'undefined') { window.__spProvision = promise; }
  promise.then(function (r) { log('Result', r); }, function (e) { console.error('[provision] FAILED:', e && e.message ? e.message : e); });
})();
