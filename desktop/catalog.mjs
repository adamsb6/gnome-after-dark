// Extract the upstream catalog without running its UI or maintaining a second options list.
import {readFileSync, writeFileSync, existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname, resolve} from 'node:path';
import vm from 'node:vm';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const html = readFileSync(resolve(root, 'index.html'), 'utf8');
function declaration(name, end) {
  const start = html.indexOf(`var ${name} = `);
  if (start < 0 || html.indexOf(end, start) < 0) throw Error(`Missing ${name}`);
  const context = {};
  vm.runInNewContext(html.slice(start, html.indexOf(end, start)), context, {timeout: 1000});
  return context[name];
}
const savers = declaration('SAVERS', 'var list =');
const options = declaration('OPTIONS', '/** What the user has picked');
const audio = JSON.parse(readFileSync(resolve(root, 'desktop/audio-manifests.json'), 'utf8'));
const modules = savers.map(s => {
  const id = s.file.replace(/^all\//, '').replace(/\.html$/, '');
  if (!/^[a-z0-9-]+$/.test(id) || !existsSync(resolve(root, s.file))) throw Error(`Invalid page ${s.file}`);
  const attrs = {};
  for (const m of (s.attrs || '').matchAll(/([\w-]+)(?:="([^"]*)")?/g)) attrs[m[1]] = m[2] ?? 'yes';
  const fields = (options[s.js] || []).map(o => {
    const value = attrs[o.name] ?? (o.check ? (o.on ? 'yes' : 'no') : o.values[0]);
    const values = o.values ? Array.from(o.values, String) : [];
    if (!o.check && !values.includes(value)) values.unshift(value);
    return {name: o.name, label: o.label, type: o.check ? 'boolean' : 'choice',
      default: o.check ? (!['no', 'off', 'false'].includes(value) ? 'yes' : 'no') : value,
      values, editable: s.js === 'messages' && o.name === 'message'};
  });
  const page = readFileSync(resolve(root, s.file), 'utf8');
  const usesDesktop = Array.from(page.matchAll(/<script[^>]*src="(modules\/[^"?]+)(?:\?[^"]*)?"/g))
    .some(m => /(?:AfterDark|AD)\.desktop\s*\(/.test(readFileSync(resolve(root, 'all', m[1]), 'utf8')));
  return {id, name: s.name, file: s.file, edition: s.tag || 'CSS recreation', usesDesktop,
    kind: s.kind, fields, audio: {version: 1, cues: audio.modules[id]?.cues || {}}};
});
const output = JSON.stringify({schemaVersion: 1, modules}, null, 2) + '\n';
const target = resolve(root, 'desktop/catalog.json');
if (process.argv.includes('--check')) {
  if (!existsSync(target) || readFileSync(target, 'utf8') !== output) throw Error('Run node desktop/catalog.mjs');
} else writeFileSync(target, output);
console.log(`${modules.length} modules, ${modules.reduce((n, s) => n + s.fields.length, 0)} controls`);
