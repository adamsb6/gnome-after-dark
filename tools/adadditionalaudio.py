#!/usr/bin/env python3
"""Import Totally Twisted and Star Trek audio into the existing cue catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from adextract import extract
from adaudio import encode, directory, ROOT

TWISTED = {'BUNGEE':'bungee','CHAM':'cham','TOXIC':'toxic','PHLEGM_B':'phlegm','MBORIS':'mboris',
           'FRANKEN':'franken','MIMEHUNT':'mimehunt','MIKES':'mikes','VOYEUR':'voyeur','TOILET':'toilets'}
# Explicit resource IDs: original modules share clips across hundred-number groups.
# Evidence and source offsets: docs/star-trek-audio.md.
ST_SOUND = {
    'sickbay': [1200, 1201, 1202, 1203, 1204, 1205, 1206, 1904],
    'ship-panels': [1100, 1101, 1102, 1103, 1104, 1105, 1106, 1107, 1108, 1109, 1110, 1300, 1301, 1302, 1303, 1304, 1305, 1306, 1307, 1308, 1002, 1905, 1906, 1910, 1913],
    'tribbles': [1600, 1601, 1602, 1603, 1905],
    'final-exam': [1000, 1001, 1002, 1003, 1105, 1106, 1202, 1308, 1501, 1504, 1505, 1507],
    'brain-cells': [1800, 1801, 1803, 1902],
    'spock': [1500, 1501, 1502, 1503, 1504, 1505, 1506, 1507, 1508, 1001, 1004, 1006, 1200, 1900, 1902, 1907, 1908, 1909, 1912],
    'horta': [1700],
    'communications': [1100, 1101, 1700, 1900, 1910],
    'final-frontier': [1005],
    'mission': [1000, 1001, 1002, 1003, 1006, 1007, 1102, 1103, 1104, 1105, 1106, 1107, 1108, 1110, 1300, 1301, 1302, 1303, 1304, 1305, 1306, 1307, 1400, 1401, 1402, 1403, 1404, 1500, 1501, 1600, 1601, 1901, 1906, 1909, 1911, 1912, 1913],
}


def waves(path, folder, previous):
    _, resources = extract(path); names = directory(resources); cues = {}
    with tempfile.TemporaryDirectory(prefix='after-dark-wave-') as scratch:
        for resource in resources:
            data = resource.data
            if data[:4] != b'RIFF' or data[8:12] != b'WAVE': continue
            data = data[:8 + struct.unpack_from('<I',data,4)[0]]
            key = str(resource.id).lower()
            if not key.replace('-','').replace('_','').isalnum(): raise ValueError('Unsafe resource name')
            digest = hashlib.sha256(data).hexdigest()
            dest = ROOT / 'all/audio' / folder / (key + '.ogg')
            old = previous.get(key, {})
            old_file = (ROOT / 'all' / old.get('src', '')).resolve()
            if old.get('sha256') == digest and old_file.is_relative_to((ROOT/'all/audio').resolve()) and old_file.is_file():
                cues[key] = old; continue
            wav = Path(scratch) / 'source.wav'; wav.write_bytes(data)
            cues[key] = dict(src=str(dest.relative_to(ROOT/'all')),duration=encode(wav,dest),sha256=digest,
                             name=names.get((resource.type, resource.id),str(resource.id)))
    return cues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--twisted',type=Path,required=True); parser.add_argument('--startrek',type=Path,required=True)
    parser.add_argument('--timidity',default='timidity'); parser.add_argument('--soundfont',type=Path,required=True)
    args = parser.parse_args()
    target=ROOT/'desktop/audio-manifests.json'; manifest=json.loads(target.read_text()); modules=manifest['modules']; inventory=[]
    for original,ident in TWISTED.items():
        path=args.twisted/(original+'.AD'); module=modules.setdefault(ident,{'cues':{}})
        cues=waves(path,'twisted/'+original.lower(),module['cues'])
        # Deluxe contains additional inline Flying Toilets sounds; retain those too.
        module['cues'].update(cues)
        inventory.append(dict(id=ident,source=path.name,waves=len(cues),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    shared=waves(args.twisted/'TT_SND.DLL','twisted/shared',{key[7:]:cue for key,cue in modules['toilets']['cues'].items() if key.startswith('shared-')})
    modules['toilets']['cues'].update({'shared-'+key:cue for key,cue in shared.items()})
    with tempfile.TemporaryDirectory(prefix='after-dark-midi-') as scratch:
        config=Path(scratch)/'timidity.cfg';config.write_text('soundfont "'+str(args.soundfont.resolve())+'"\n')
        for ident,midi in [('franken','HORROR'),('mimehunt','MIMEHUNT'),('mboris','DAWN'),('twisted-coming-soon','FTTHEME')]:
            modules.setdefault(ident, {'cues':{}})
            path=args.twisted/(midi+'.MID');dest=ROOT/'all/audio/twisted/music'/(midi.lower()+'.ogg');key=midi.lower()
            digest=hashlib.sha256(path.read_bytes()).hexdigest();old=modules[ident]['cues'].get(key,{})
            if dest.exists() and old.get('sha256')==digest:continue
            wav=Path(scratch)/'midi.wav'
            subprocess.run([args.timidity,'-c',str(config),'-s','44100','-Ow','-o',str(wav),str(path)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            modules[ident]['cues'][key]=dict(src=str(dest.relative_to(ROOT/'all')),duration=encode(wav,dest),sha256=digest,music=True)
    old_shared=modules.get('star-trek-sounder',{}).get('cues',{})
    st=waves(args.startrek/'ST_SND.DLL','startrek/shared',old_shared)
    with tempfile.TemporaryDirectory(prefix='after-dark-jim-') as scratch:
        path=args.startrek/'JIM.WAV';data=path.read_bytes();dest=ROOT/'all/audio/startrek/jim.ogg'
        old=old_shared.get('jim',{});digest=hashlib.sha256(data).hexdigest()
        jim=old if dest.exists() and old.get('sha256')==digest else dict(src=str(dest.relative_to(ROOT/'all')),duration=encode(path,dest),sha256=digest,name='JIM.WAV')
    for ident,ids in ST_SOUND.items():
        modules['star-trek-'+ident]={'cues':{str(key):st[str(key)] for key in ids}}
    modules['star-trek-sounder']={'cues':{'jim':jim,**st}}
    target.write_text(json.dumps(manifest,indent=2)+'\n')
    inventory.append(dict(id='toilets-shared',source='TT_SND.DLL',waves=len(shared)))
    inventory.append(dict(id='star-trek-shared',source='ST_SND.DLL',waves=len(st)))
    (ROOT/'docs/additional-audio-inventory.json').write_text(json.dumps({'modules':inventory},indent=2)+'\n')
    print('Imported',sum(row['waves'] for row in inventory),'WAV resources and four MIDI tracks')


if __name__=='__main__':main()
