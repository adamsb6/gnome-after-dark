#!/usr/bin/env python3
"""Import audio from an extracted After Dark 4.0 Deluxe ADE/FILES directory.

The original executables are only read as resource containers, never executed.
Requires ffmpeg; MIDI rendering additionally needs TiMidity++ and a GM soundfont.
Example: python tools/adaudio.py /path/to/ADE/FILES --soundfont /path/to/GM.sf2
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from adextract import extract

ROOT = Path(__file__).resolve().parents[1]
MIDI = {
    'toasters': ['CLASSIC/MUSIC/VALKYRIE.MID', 'CLASSIC/MUSIC/OMTW.MID'],
    'toasters-40': ['AD40/TOASTERS.MID', 'AD40/BABY.MID'],
    'points': ['AD40/3DMINOR.MID'], 'slowburn': ['AD40/FIREBOMB.MID'],
    'swirling': ['AD40/SEAPIXIE.MID'],
    'ratrace': ['CLASSIC/MUSIC/TELLINTR.MID', 'CLASSIC/MUSIC/TELLLOOP.MID', 'CLASSIC/MUSIC/TELLEND.MID'],
    'ybyh': ['CLASSIC/MUSIC/YBYHTHEM.MID', 'CLASSIC/MUSIC/YBYHCLCK.MID', 'CLASSIC/MUSIC/YBYHWIN.MID'],
}


def directory(resources):
    # IDs repeat across resource types. A bitmap's name must not rename a sound.
    names = {}
    for resource in resources:
        if resource.type != 15:
            continue
        data, pos = resource.data, 0
        while pos + 6 <= len(data):
            size, kind, rid = struct.unpack_from('<HHH', data, pos)
            if size < 6 or pos + size > len(data):
                break
            _, _, name = data[pos + 6:pos + size].partition(b'\0')
            names[(kind & 32767, rid & 32767)] = name.split(b'\0')[0].decode('cp1252')
            pos += size
    return names


def source_for(module, source):
    match = re.match(r'(\S+)\.ad\b', module['edition'], re.I)
    name = 'MARBLES2' if module['id'] == 'marbles-tilt' else (match[1].upper() if match else '')
    folder = 'AD40' if re.search(r'4\.0|1996', module['edition']) else 'CLASSIC'
    path = source / folder / (name + '.AD')
    if name == 'STARRYNI' and not path.is_file():
        path = source / 'ENGINE/STARRYNI.AD'
    return path


def encode(wav, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(wav),
                    '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '4', str(dest)], check=True)
    duration = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                     'format=duration', '-of', 'default=nw=1:nk=1', str(dest)]))
    return round(duration, 4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--timidity', default='timidity')
    parser.add_argument('--soundfont', required=True, type=Path)
    args = parser.parse_args()
    catalog = json.loads((ROOT / 'desktop/catalog.json').read_text())
    manifests, coverage, converted = {}, [], {}
    with tempfile.TemporaryDirectory(prefix='after-dark-audio-') as temp:
        temp = Path(temp)
        config = temp / 'timidity.cfg'
        config.write_text('soundfont "' + str(args.soundfont.resolve()) + '"\n')
        for module in catalog['modules']:
            if module['kind'] == 'css':
                continue
            path = source_for(module, args.source)
            cues = {}
            row = {'id': module['id'], 'name': module['name'], 'source': None, 'waves': 0, 'midi': []}
            if path.is_file():
                row['source'] = str(path.relative_to(args.source))
                _, resources = extract(path)
                names = directory(resources)
                for resource in resources:
                    data = resource.data
                    if data[:4] != b'RIFF' or data[8:12] != b'WAVE':
                        continue
                    data = data[:8 + struct.unpack_from('<I', data, 4)[0]]
                    key = str(resource.id).lower()
                    if not re.fullmatch(r'[a-z0-9_-]+', key):
                        raise ValueError(f'Unsupported sound resource name: {resource.id!r}')
                    dest = ROOT / 'all/audio' / path.parent.name.lower() / path.stem.lower() / (key + '.ogg')
                    if dest not in converted:
                        wav = temp / 'source.wav'; wav.write_bytes(data)
                        converted[dest] = encode(wav, dest)
                    cues[key] = {'src': str(dest.relative_to(ROOT / 'all')),
                                 'duration': converted[dest], 'name': names.get((resource.type, resource.id), str(resource.id)),
                                 'sha256': hashlib.sha256(data).hexdigest()}
                row['waves'] = len(cues)
            for midi in MIDI.get(module['id'], []):
                path = args.source / midi
                dest = ROOT / 'all/audio/music' / (path.stem.lower() + '.ogg')
                if dest not in converted:
                    wav = temp / 'midi.wav'
                    subprocess.run([args.timidity, '-c', str(config), '-s', '44100', '-Ow', '-o', str(wav), str(path)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
                    converted[dest] = encode(wav, dest)
                cues[path.stem.lower()] = {'src': str(dest.relative_to(ROOT / 'all')), 'music': True,
                                          'duration': converted[dest], 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                row['midi'].append(midi)
            if cues:
                manifests[module['id']] = {'cues': cues}
            coverage.append(row)
        (ROOT / 'desktop/audio-manifests.json').write_text(json.dumps({'schemaVersion': 1, 'modules': manifests}, indent=2) + '\n')
        (ROOT / 'docs/audio-inventory.json').write_text(json.dumps({'source': 'After Dark 4.0 Deluxe / ADE/FILES',
            'midiRenderer': 'TiMidity++ 2.15.0 / FluidR3 GM / 44100 Hz / Vorbis quality 4',
            'modules': coverage}, indent=2) + '\n')
    print(f'{len(converted)} assets; {len(manifests)} modules have audio on this disc')


if __name__ == '__main__':
    main()
