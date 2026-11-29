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
ST_SOUND = {'sickbay':1000,'ship-panels':1100,'tribbles':1200,'final-exam':1300,'brain-cells':1400,
            'spock':1500,'horta':1600,'communications':1700,'final-frontier':1800,'mission':1900}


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
    for ident,base in ST_SOUND.items(): modules['star-trek-'+ident]={'cues':{key:cue for key,cue in st.items() if base<=int(key)<base+100}}
    modules['star-trek-sounder']={'cues':{'jim':jim,**st}}
    target.write_text(json.dumps(manifest,indent=2)+'\n')
    inventory.append(dict(id='toilets-shared',source='TT_SND.DLL',waves=len(shared)))
    inventory.append(dict(id='star-trek-shared',source='ST_SND.DLL',waves=len(st)))
    (ROOT/'docs/additional-audio-inventory.json').write_text(json.dumps({'modules':inventory},indent=2)+'\n')
    print('Imported',sum(row['waves'] for row in inventory),'WAV resources and four MIDI tracks')


if __name__=='__main__':main()
