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
const playback = JSON.parse(readFileSync(resolve(root, 'desktop/audio-playback.json'), 'utf8'));
const interactions = {
  'marbles-tilt': 'direct', lunatic: 'toggle', rodger: 'toggle', mimehunt: 'toggle', rps: 'toggle', ybyh: 'toggle',
  time: 'action', nirvana: 'action', franken: 'action', swirling: 'action', mandelbrot: 'action', confetti: 'action',
  fishpro: 'action', psycho: 'action', cham: 'action', points: 'action', tunnel: 'action', shadow: 'action',
  satori: 'action', strange: 'toggle'
};
const extras = existsSync(resolve(root, 'desktop/extra-modules.json')) ? JSON.parse(readFileSync(resolve(root, 'desktop/extra-modules.json'), 'utf8')).modules : [];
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
  const sound = audio.modules[id];
  const choice = (name, label, values, value) => ({name, label, type: 'choice', values, default: value, editable: false});
  if (sound && playback.modules[id] && Object.values(sound.cues).some(c => !c.music) && !['hula', 'toasters-40', 'ratrace', 'ybyh'].includes(id))
    fields.push({name: 'sound', label: 'Sound effects', type: 'boolean', default: 'yes', values: [], editable: false});
  if (['points', 'slowburn', 'swirling'].includes(id))
    fields.push(choice('music', 'Music duration', ['always', 'never', '1 min.', '2 min.', '5 min.', '30 min.'], 'always'));
  if (['ratrace', 'ybyh'].includes(id))
    fields.push(choice('music', 'Music', ['never', 'once', 'twice', 'always'], id === 'ratrace' ? 'never' : 'always'));
  if (id === 'toasters') {
    fields.push(choice('music', 'Music', ['never', 'once', 'twice', 'thrice', 'always'], 'once'));
    fields.push(choice('song', 'Song type', ['anthem', 'wagner'], 'anthem'));
  }
  if (id === 'clocks') fields.push(choice('sounds', 'Sounds', ['both', 'ticks', 'chimes', 'neither'], 'both'));
  const page = readFileSync(resolve(root, s.file), 'utf8');
  const usesDesktop = Array.from(page.matchAll(/<script[^>]*src="(modules\/[^"?]+)(?:\?[^"]*)?"/g))
    .some(m => /(?:AfterDark|AD)\.desktop\s*\(/.test(readFileSync(resolve(root, 'all', m[1]), 'utf8')));
  return {id, name: s.name, file: s.file, edition: s.tag || 'CSS recreation', usesDesktop, interaction: interactions[id] || '',
    kind: s.kind, fields, audio: {version: 1, moduleId: id, playback: playback.modules[id] || '', cues: sound?.cues || {}}};
});
for (const module of extras) {
  if (!/^[a-z0-9-]+$/.test(module.id) || modules.some(m => m.id === module.id) || !existsSync(resolve(root, module.file))) throw Error(`Invalid extra module ${module.id}`);
  modules.push({...module, audio: {version:1, moduleId:module.id, playback:playback.modules[module.id] || '', cues:audio.modules[module.id]?.cues || {}}});
}
const output = JSON.stringify({schemaVersion: 1, modules}, null, 2) + '\n';
const target = resolve(root, 'desktop/catalog.json');
if (process.argv.includes('--check')) {
  if (!existsSync(target) || readFileSync(target, 'utf8') !== output) throw Error('Run node desktop/catalog.mjs');
} else writeFileSync(target, output);
console.log(`${modules.length} modules, ${modules.reduce((n, s) => n + s.fields.length, 0)} controls`);
