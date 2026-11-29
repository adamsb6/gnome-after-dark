#!/usr/bin/env python3
"""Render a repeatable Star Trek reference frame with the production renderer.

Uses installed Chromium headlessly. No live desktop, settings, audio or lock
integration is used. Downloaded reference recordings stay outside the repository.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]


def snapshot(module, output, seconds=15, width=640, height=360, seed=1992, options=None):
    from PIL import Image
    chromium = shutil.which('chromium') or shutil.which('chromium-browser')
    if not chromium:
        raise RuntimeError('Chromium is required for reference snapshots')
    if not (ROOT / 'all/art/startrek' / module / 'index.json').is_file():
        raise ValueError('Unknown Star Trek module: ' + module)
    settings = dict(options or {}, module=module)
    script = '''<!doctype html><meta charset="utf-8"><style>
html,body{margin:0;background:black;overflow:hidden}canvas{display:block}
</style><canvas id="frame" width="WIDTH" height="HEIGHT"></canvas>
<script src="/all/ad.js"></script><script>
let seed=SEED; Math.random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296};
const RealDate=Date, epoch=RealDate.UTC(1992,8,8,12,0,0);
globalThis.Date=class extends RealDate{constructor(...args){super(...(args.length?args:[epoch]))}static now(){return epoch}};
const setting=SETTINGS;
AfterDark.define=()=>{};
AfterDark.setting=(_,name)=>setting[name]??null;
</script><script src="/all/modules/startrek.js"></script><script>
(async()=>{
 try {
  if(innerWidth!==WIDTH || innerHeight!==HEIGHT)throw Error('Unexpected viewport '+innerWidth+'x'+innerHeight);
  const base='/all/art/startrek/'+setting.module;
  const data=await (await fetch(base+'/index.json')).json(), images={};
  await Promise.all(Object.entries(data.bitmaps).map(([id,meta])=>new Promise((resolve,reject)=>{
   const image=new Image(); image.onload=()=>{images[id]=image;resolve()};image.onerror=reject;image.src=base+'/'+meta.file;
  })));
  const sim=new AfterDarkStarTrek({});sim.loaded(data,images);sim.resize(WIDTH,HEIGHT);
  const ctx=document.getElementById('frame').getContext('2d');
  for(let frame=0;frame<Math.max(1,Math.round(SECONDS*30));frame++)sim.step(1/30,ctx,WIDTH,HEIGHT);
  document.title='trek-snapshot-ready';
 } catch(error) {document.title='trek-snapshot-error';document.body.append(String(error));}
})();</script>'''
    for key, value in {'WIDTH': width, 'HEIGHT': height, 'SEED': seed,
                       'SECONDS': seconds, 'SETTINGS': settings}.items():
        script = script.replace(key, json.dumps(value).replace('<', '\\u003c').replace('&', '\\u0026'))

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    directory = ROOT / 'build'
    directory.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='trek-snapshot-', dir=directory) as scratch:
        scratch = Path(scratch)
        (scratch / 'snapshot.html').write_text(script)
        handler = partial(QuietHandler, directory=str(ROOT))
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        output = Path(output).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        captured = scratch / 'frame.png'
        try:
            command = [
                chromium, '--headless', '--disable-gpu', '--hide-scrollbars',
                '--no-first-run', '--no-default-browser-check', '--mute-audio',
                '--user-data-dir=' + str(scratch / 'profile'),
                '--force-device-scale-factor=1', '--virtual-time-budget=10000',
                '--run-all-compositor-stages-before-draw', '--dump-dom',
                '--screenshot=' + str(captured),
                'http://127.0.0.1:' + str(server.server_port) + '/' +
                (scratch / 'snapshot.html').relative_to(ROOT).as_posix()
            ]
            outer_width, outer_height = width, height
            for attempt in range(3):
                result = subprocess.run(command + [f'--window-size={outer_width},{outer_height}'],
                                        capture_output=True, text=True, timeout=120)
                mismatch = re.search(r'Error: Unexpected viewport (\d+)x(\d+)', result.stdout)
                if not mismatch:
                    break
                # Headless Chromium still subtracts window chrome from CSS
                # height on some versions. Measure it, then capture a genuine
                # requested-size viewport instead of silently clipping content.
                actual_width, actual_height = map(int, mismatch.groups())
                outer_width += width - actual_width
                outer_height += height - actual_height
            if result.returncode or '<title>trek-snapshot-ready</title>' not in result.stdout:
                raise RuntimeError(result.stdout + '\n' + result.stderr)
            with Image.open(captured) as frame:
                if frame.width < width or frame.height < height:
                    raise RuntimeError('Chromium returned an incomplete frame')
                frame.crop((0, 0, width, height)).save(output)
        finally:
            server.shutdown()
            server.server_close()
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module', help='Module slug, e.g. sickbay or tholian-web')
    parser.add_argument('output', type=Path)
    parser.add_argument('--seconds', type=float, default=15)
    parser.add_argument('--width', type=int, default=640)
    parser.add_argument('--height', type=int, default=360)
    parser.add_argument('--seed', type=int, default=1992)
    parser.add_argument('--option', action='append', default=[], metavar='NAME=VALUE')
    args = parser.parse_args()
    if not 0 <= args.seconds <= 600 or not 160 <= args.width <= 4096 or not 120 <= args.height <= 4096:
        parser.error('Time must be 0–600 seconds and dimensions 160–4096 by 120–4096')
    if any('=' not in option for option in args.option):
        parser.error('Options must use NAME=VALUE')
    print(snapshot(args.module, args.output, args.seconds, args.width, args.height,
                   args.seed, dict(option.split('=', 1) for option in args.option)))
