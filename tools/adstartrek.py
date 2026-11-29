#!/usr/bin/env python3
"""Export the 1992 Star Trek modules' original bitmaps, controls and text.

Input is the expanded floppy tree produced by admedia.py. No original code runs.
"""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import struct

from PIL import Image
from adextract import extract, dib_to_bmp

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    'BRAINCEL': ('brain-cells', 'Brain Cells'), 'COMMS': ('communications', 'Communications'),
    'FINAL': ('final-exam', 'Final Exam'), 'FRONTIER': ('final-frontier', 'Final Frontier'),
    'HORTA': ('horta', 'Horta'), 'IONSTORM': ('ion-storm', 'Ion Storm'), 'MISSION': ('mission', 'The Mission'),
    'PANELS': ('ship-panels', 'Ship Panels'), 'PLANETS': ('planetary-atlas', 'Planetary Atlas'),
    'SCOTTYS': ('scottys-files', "Scotty's Files"), 'SICKBAY': ('sickbay', 'Sickbay'),
    'SOUNDER': ('sounder', 'Sounder'), 'SPACE': ('space', 'Space'), 'SPOCK': ('spock', 'Spock'),
    'THOLIAN': ('tholian-web', 'Tholian Web'), 'TRIBBLE': ('tribbles', 'Tribbles')
}


def resource_classes(resources):
    classes = {}
    for resource in resources:
        if resource.type != 15: continue
        pos, data = 0, resource.data
        while pos + 6 <= len(data):
            size, kind, rid = struct.unpack_from('<HHH', data, pos)
            if size < 6 or pos + size > len(data): break
            classes[kind & 32767] = data[pos + 6:pos + size].split(b'\0')[0].decode('cp1252')
            pos += size
    return classes


def controls(resources):
    fields = []
    for resource in resources:
        if resource.type != 1000 or len(resource.data) < 32: continue
        data = resource.data; kind = struct.unpack_from('<H', data)[0]
        label = data[2:22].split(b'\0')[0].decode('cp1252', 'replace').rstrip(':')
        if kind not in (1, 3, 5) or not label: continue
        count, value = struct.unpack_from('<HH', data, 22)
        name = re.sub('[^a-z0-9]+', '-', label.lower()).strip('-')
        if kind == 5:
            fields.append(dict(name=name, label=label, type='boolean', default='yes' if value else 'no', values=[], editable=False))
        elif 0 < count <= 100:
            values = [data[32 + i * 16:48 + i * 16].split(b'\0')[0].decode('cp1252', 'replace') for i in range(count)]
            if any(not text or '\ufffd' in text for text in values): raise ValueError('Invalid control labels')
            if kind == 3: selected = min(value, count - 1)
            else:
                cuts = struct.unpack_from('<' + 'H' * count, data, 32 + 16 * count)
                selected = next((i for i, cut in enumerate(cuts) if value <= cut), count - 1)
            fields.append(dict(name=name, label=label, type='choice', default=values[selected], values=list(dict.fromkeys(values)), editable=False))
    return fields


def bitmap_data(resources):
    result = defaultdict(list)
    for resource in resources:
        data = resource.data if resource.data[:2] == b'BM' else dib_to_bmp(resource.data) if resource.type == 2 else None
        if data:
            image = Image.open(io.BytesIO(data)); image.load()
            result[resource.id].append((resource, image, struct.unpack_from('<H', data, 28)[0]))
    return result


def sickbay_data(resources, classes):
    """Decode the two original Sickbay record formats without assigning units.

    SKDI contains four Pascal strings. SKSD contains selectors, six rows of
    five 16-bit values, a mode byte, a Pascal tag and six rows of five bytes.
    Profile/disease associations and the physical meaning of the values require
    code or runtime evidence; the resource IDs are deliberately kept separate.
    """
    cases, profiles = {}, {}
    def pascal(data, pos):
        if pos >= len(data) or pos + 1 + data[pos] > len(data):
            raise ValueError('Truncated Sickbay Pascal string')
        end = pos + 1 + data[pos]
        return data[pos + 1:end].decode('cp1252'), end
    for resource in resources:
        kind, data, rid = classes.get(resource.type), resource.data, str(resource.id)
        if kind == 'SKDI':
            record, pos = {}, 0
            for field in ('name', 'symptoms', 'treatment', 'notes'):
                record[field], pos = pascal(data, pos)
            if any(data[pos:]): raise ValueError('Unexpected trailing SKDI data')
            cases[rid] = record
        elif kind == 'SKSD':
            if len(data) < 72: raise ValueError('Truncated Sickbay profile')
            tag, pos = pascal(data, 71)
            if len(data) < pos + 30: raise ValueError('Truncated Sickbay pattern')
            values = struct.unpack_from('<30H', data, 10)
            profiles[rid] = dict(selectors=list(data[:10]),
                gauges=[list(values[i:i + 5]) for i in range(0, 30, 5)],
                mode=data[70], tag=tag,
                pattern=[list(data[pos + i:pos + i + 5]) for i in range(0, 30, 5)])
            if any(data[pos + 30:]): raise ValueError('Unexpected trailing SKSD data')
    return dict(diagnosticCases=cases, medicalProfiles=profiles)


def animation_groups(resources, classes, bitmaps):
    """Keep the AINF header and each original RECT, including empty frames.

    Header word six is a flags field, not a palette resource ID. RECTs are
    literal source bounds (left, top, right, bottom); they are not character
    attachment offsets, and need not equal the decoded bitmap's padded size.
    """
    groups = {}
    for resource in resources:
        if classes.get(resource.type) != 'AINF': continue
        data = resource.data
        if len(data) < 14: raise ValueError('Truncated AINF header')
        version, x, y, w, h, count, flags = struct.unpack_from('<7H', data)
        if count >= 500 or 14 + count * 8 > len(data): raise ValueError('Invalid AINF frame count')
        rects = {str(resource.id + i): list(struct.unpack_from('<4h', data, 14 + i * 8)) for i in range(count)}
        groups[str(resource.id)] = dict(version=version, origin=[x, y], w=w, h=h,
            flags=flags, frameCount=count, frameRects=rects,
            frames=[str(resource.id + i) for i in range(count) if str(resource.id + i) in bitmaps])
    return groups


def export_fonts(resources, images, out, manifest, ids):
    """Decode original STFT glyph positions and their monochrome atlas."""
    manifest['fonts'] = {}
    for resource in resources:
        if resource.type != 32515 or resource.id not in images or resource.id not in ids: continue
        image = images[resource.id][0][1]
        ascent, descent = struct.unpack_from('<2H', resource.data)
        if ascent + descent != image.height - 2: raise ValueError('Unexpected bitmap font registration footer')
        offsets = list(struct.unpack_from('<94H', resource.data, 8))
        if offsets != sorted(offsets) or offsets[-1] >= image.width: raise ValueError('Invalid bitmap font offsets')
        key = 'font' + str(resource.id)
        # The last two source rows are registration marks at every glyph
        # start, not visible glyph strokes. STFT supplies ascent + descent.
        glyphs = image.crop((0, 0, image.width, ascent + descent))
        rgba = Image.new('RGBA', glyphs.size, 'white')
        rgba.putalpha(glyphs.convert('L').point(lambda value: 255-value))
        rgba.save(out / (key + '.png'))
        manifest['bitmaps'][key] = dict(file=key+'.png', w=rgba.width, h=rgba.height, monochrome=False)
        # The original atlas has no space glyph. The renderer's space advance
        # is still an explicit approximation until the font code is traced.
        manifest['fonts'][str(resource.id)] = dict(bitmap=key, offsets=offsets, first=33,
            ascent=ascent, descent=descent, sourceHeight=image.height, registrationRows=2,
            space=max(3,round(rgba.height*.35)))


def planet_metadata(resources, classes):
    """PLNT is five words, copied into the module object at offset 0x1f0.

    PLANETS segment 3 uses +0x1f4 as both dimensions of the globe's RECT,
    +0x1f8 to choose procedural/image paths, and +0x1f2 to load either TXTR
    or XImage group 2000. It replaces the TXTR seed with the first word.
    """
    result = {}
    for resource in resources:
        if classes.get(resource.type) != 'PLNT': continue
        if len(resource.data) < 10: raise ValueError('Truncated PLNT record')
        record, texture, size, reserved, procedural = struct.unpack_from('<5H', resource.data)
        result[resource.id] = dict(recordId=record, textureId=texture,
            renderSize=size, procedural=bool(procedural), textureSeed=record,
            staticBitmap=None if procedural else str(2000 + texture))
    return result


def export_metadata(source):
    """Refresh decoded record metadata without touching artwork or UI defaults."""
    _, font_resources = extract(source / 'ST_RESDB.DLL')
    font_images = bitmap_data(font_resources)
    for original, (slug, _) in MODULES.items():
        _, resources = extract(source / (original + '.AD'))
        classes = resource_classes(resources)
        path = ROOT / 'all/art/startrek' / slug / 'index.json'
        manifest = json.loads(path.read_text())
        manifest['groups'] = animation_groups(resources, classes, manifest['bitmaps'])
        export_fonts(font_resources, font_images, path.parent, manifest,
            range(100, 106) if original == 'COMMS' else range(100, 103))
        if original == 'SICKBAY': manifest.update(sickbay_data(resources, classes))
        if original == 'PLANETS':
            records = planet_metadata(resources, classes)
            for planet in manifest['planets']: planet.update(records[planet['id']])
            # Geographic maps are opaque rectangles, not keyed sprites.
            _, shared_resources = extract(source / 'ST_SVGA.DLL')
            maps = bitmap_data(shared_resources)
            for rid in (2000, 2001, 2002):
                max(maps[rid], key=lambda item: item[2])[1].convert('RGBA').save(path.parent / (str(rid) + '.png'))
        path.write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':')) + '\n')
    print('16 Star Trek manifests refreshed with AINF bounds and Sickbay records')


def export(source):
    destination = ROOT / 'all/art/startrek'; destination.mkdir(parents=True, exist_ok=True)
    _, shared_resources = extract(source / 'ST_SVGA.DLL')
    _, masks_resources = extract(source / 'ST_MASKS.DLL')
    shared, masks = bitmap_data(shared_resources), bitmap_data(masks_resources)
    _, font_resources = extract(source / 'ST_RESDB.DLL')
    font_images = bitmap_data(font_resources)
    catalog, inventory = [], []
    for original, (slug, title) in MODULES.items():
        path = source / (original + '.AD'); _, resources = extract(path)
        classes = resource_classes(resources); local = bitmap_data(resources)
        out = destination / slug; out.mkdir(exist_ok=True)
        manifest = {'module': original, 'title': title, 'bitmaps': {}, 'groups': {}, 'strings': {}, 'texts': {}, 'planets': [], 'palettes': {}}
        for rid, variants in (shared | local).items():
            resource, image, depth = max(variants, key=lambda item: (item[2], item[0].type))
            rgba = image.convert('RGBA')
            own_masks = [item[1] for item in variants if item[2] == 1 and item[1].size == image.size] if depth > 1 else []
            mask = own_masks[0] if own_masks else masks.get(rid, [(None, None, None)])[0][1] if rid in shared and rid not in local else None
            if original == 'PLANETS' and rid in (2000, 2001, 2002):
                pass  # Opaque geographic map, not a keyed sprite.
            elif mask and mask.size == rgba.size:
                rgba.putalpha(mask.convert('L').point(lambda value: 255 - value))
            elif depth > 1:
                # Classic artwork has a flat transparent palette index around its border.
                indices = image.convert('P'); pixels = list(indices.getdata()); w, h = image.size
                from collections import Counter
                edge = pixels[:w] + pixels[-w:] + pixels[::w] + pixels[w - 1::w]
                border = Counter(edge).most_common(1)[0][0]
                rgba.putalpha(Image.frombytes('L', image.size, bytes(0 if pixel == border else 255 for pixel in pixels)))
            file = str(rid) + '.png'; rgba.save(out / file)
            manifest['bitmaps'][str(rid)] = {'file': file, 'w': image.width, 'h': image.height, 'monochrome': depth == 1}
        for resource in resources:
            kind, data, rid = classes.get(resource.type), resource.data, str(resource.id)
            if resource.type == 2000: manifest['texts'][rid] = data.split(b'\0')[0].decode('cp1252', 'replace')
            elif kind == 'STRINGLIST':
                count = struct.unpack_from('<H', data)[0]
                if 0 < count < 1000: manifest['strings'][rid] = [item.decode('cp1252', 'replace') for item in data[2:].split(b'\0')[:count]]
            elif kind == 'PAL' and len(data) >= 4:
                count = struct.unpack_from('<H',data,2)[0]
                if 0 < count <= 256 and 4+count*4 <= len(data): manifest['palettes'][rid] = [list(data[4+i*4:7+i*4]) for i in range(count)]
        manifest['groups'] = animation_groups(resources, classes, manifest['bitmaps'])
        export_fonts(font_resources, font_images, out, manifest,
            range(100, 106) if original == 'COMMS' else range(100, 103))
        if original == 'PLANETS':
            records = planet_metadata(resources, classes)
            texts = {r.id: r.data.split(b'\0')[0].decode('cp1252', 'replace') for r in resources if classes.get(r.type) == 'TEXT'}
            textures = {r.id: list(struct.unpack_from('<' + 'H' * 20, r.data)) for r in resources if classes.get(r.type) == 'TXTR'}
            for resource in resources:
                if classes.get(resource.type) != 'PLNT': continue
                palette, text, angle = struct.unpack_from('<3H', resource.data)
                attributes = manifest['strings'].get(str(resource.id), [])
                manifest['planets'].append({'id': resource.id, 'name': attributes[0] if attributes else '', 'attributes': attributes,
                    'description': texts.get(text, ''), 'angle': angle, 'palette': palette, 'texture': textures.get(resource.id, []),
                    **records[resource.id]})
        if original == 'SICKBAY': manifest.update(sickbay_data(resources, classes))
        (out / 'index.json').write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':')) + '\n')
        fields = controls(resources)
        def choice(name, label, values, default, editable=False): fields.append(dict(name=name,label=label,type='choice',values=values,default=default,editable=editable))
        if original == 'COMMS': choice('custom-message', 'Custom message', ['Live long and prosper.'], 'Live long and prosper.', True)
        if original == 'SOUNDER':
            choice('sounds', 'Sounds', ['Jim clip', 'Star Trek library'], 'Jim clip')
            choice('sound-directory', 'WAV folder (optional)', [''], '', True)
        if original in ['BRAINCEL','COMMS','FINAL','FRONTIER','HORTA','MISSION','PANELS','SICKBAY','SOUNDER','SPOCK','TRIBBLE']:
            fields.append(dict(name='sound',label='Sound effects',type='boolean',default='yes',values=[],editable=False))
        interaction = 'numlock' if original == 'FINAL' else 'action' if original in ['IONSTORM', 'PLANETS'] else ''
        uses_desktop = original in ['BRAINCEL','HORTA','SOUNDER','SPOCK','THOLIAN','TRIBBLE']
        ident = 'star-trek-' + slug
        page = f'''<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Star Trek: {title}</title><link rel="stylesheet" href="base.css"></head><body style="margin:0;overflow:hidden;background:#000"><after-dark-star-trek module="{slug}" art="art/startrek/{slug}" style="position:absolute;inset:0"></after-dark-star-trek><script src="ad.js"></script><script src="modules/startrek.js"></script></body></html>\n'''
        (ROOT / 'all' / (ident + '.html')).write_text(page)
        manifest['defaults'] = {field['name']:field['default'] for field in fields}
        (out / 'index.json').write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':')) + '\n')
        catalog.append(dict(id=ident,name='Star Trek: ' + title,file='all/' + ident + '.html',edition=original + '.AD · Star Trek 1992',
                            kind='ripped',fields=fields,usesDesktop=uses_desktop,interaction=interaction))
        inventory.append(dict(id=ident,source=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),images=len(local),groups=len(manifest['groups']),fields=fields,description=manifest['texts'].get('30','')))
    (ROOT / 'desktop/extra-modules.json').write_text(json.dumps({'schemaVersion':1,'modules':catalog},ensure_ascii=False,indent=2)+'\n')
    (ROOT / 'docs/star-trek-inventory.json').write_text(json.dumps({'source':'1992 Star Trek Edition, two Windows floppies','modules':inventory},ensure_ascii=False,indent=2)+'\n')
    print(len(catalog),'Star Trek modules exported')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('source',type=Path)
    parser.add_argument('--metadata-only', action='store_true', help='Refresh decoded record metadata without artwork, pages or catalog changes')
    args = parser.parse_args()
    (export_metadata if args.metadata_only else export)(args.source)
