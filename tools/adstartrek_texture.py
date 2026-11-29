#!/usr/bin/env python3
"""Recover original Planetary Atlas fields with bounded, math-only emulation.

This is an extraction-time tool (Python + Unicorn), not a Windows loader. Only
the original integer spectrum/FFT routines, Borland arithmetic/PRNG and integer
sine lookup execute in private emulated memory. There are no host API bridges;
interrupts and unresolved calls fail. The application receives plain JSON maps.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from adextract import extract
from adstartrek import ROOT, resource_classes

SOURCE_HASHES = {
    'PLANETS.AD': 'c7eb5372325821472521a21cf5ac9b7e08d22d9078a95ad4896b58cc9fab70b3',
    'AD_MOD.DLL': 'dbed8f20d028f94420dba25b34fea97785901f5517911f2a70a8639a0b3f3306',
}


def original_segments(path):
    """Read NE segments and resolve relocation chains, without loading a DLL."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_HASHES[path.name]:
        raise ValueError('Texture offsets are verified only for the supplied 1992 ' + path.name)
    def word(pos): return struct.unpack_from('<H', data, pos)[0]
    ne = struct.unpack_from('<I', data, 0x3c)[0]
    if data[ne:ne + 2] != b'NE': raise ValueError('Expected NE binary')
    segments = []
    for i in range(word(ne + 0x1c)):
        offset, size, flags, _ = struct.unpack_from('<4H', data, ne + word(ne + 0x22) + 8 * i)
        offset <<= word(ne + 0x32)
        size = size or 65536
        segment = bytearray(data[offset:offset + size])
        relocations = {}
        if flags & 0x100:
            for j in range(word(offset + size)):
                source, kind, address, a, b = struct.unpack_from('<BB3H', data, offset + size + 2 + 8 * j)
                target = (kind & 3, a, b)
                seen = set()
                while address != 65535:
                    if address in seen or address + 2 > size: raise ValueError('Invalid NE relocation chain')
                    seen.add(address)
                    relocations[address] = (source, target)
                    if kind & 4: break
                    address = struct.unpack_from('<H', segment, address)[0]
        segments.append((bytes(segment), relocations))
    return segments


class TextureEmulator:
    def __init__(self, source):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_HOOK_CODE
        self.registers = __import__('unicorn.x86_const', fromlist=['UC_X86_REG_AX'])
        self.u = u = Uc(UC_ARCH_X86, UC_MODE_16)
        u.mem_map(0, 0x100000)
        planets = original_segments(source / 'PLANETS.AD')
        engine = original_segments(source / 'AD_MOD.DLL')
        for index, base in ((0, 0x10000), (3, 0x20000), (7, 0x30000)):
            u.mem_write(base, planets[index][0])
        u.mem_write(0x40000, engine[42][0])
        u.mem_write(0x50000, engine[62][0])
        for address, (width, target) in planets[3][1].items():
            # Far pointers to compiler arithmetic, PRNG and engine FSINI only.
            # Segment/offset fixups belong to the unused canvas/render paths.
            if width == 5 and target == (1, 3, 113):
                # __AHSHIFT: real-mode segment increment is 4096 paragraphs
                # per 64 KiB, instead of Windows protected-mode selectors.
                u.mem_write(0x20000 + address, struct.pack('<H', 12))
                continue
            if width != 3: continue
            if target[0] == 0 and target[1] == 1: replacement = (target[2], 0x1000)
            elif target == (1, 1, 620): replacement = (166, 0x4000)
            else: replacement = (0x100, 0xf000)  # Forbidden external call trap.
            u.mem_write(0x20000 + address, struct.pack('<HH', *replacement))
        # FSINI's NE automatic-data-segment prologue and original sine table.
        if engine[42][1][0xa7] != (2, (0, 63, 778)):
            raise ValueError('Unexpected FSINI data-segment relocation')
        u.mem_write(0x400a7, struct.pack('<H', 0x5000))
        def interrupt(_u, number, _):
            raise RuntimeError('Forbidden emulated interrupt ' + str(number))
        def stop(_u, address, _size, _):
            if address != 0xf0000: raise RuntimeError('Forbidden external call')
            _u.emu_stop()
        u.hook_add(UC_HOOK_INTR, interrupt)
        u.hook_add(UC_HOOK_CODE, stop, begin=0xf0000, end=0xfffff)
        u.reg_write(self.registers.UC_X86_REG_DS, 0x3000)
        u.reg_write(self.registers.UC_X86_REG_SS, 0x6000)

    def call(self, offset, arguments):
        u, r = self.u, self.registers
        segment = getattr(self, 'code_segment', 0x2000)
        frame = struct.pack('<' + 'H' * (2 + len(arguments)), 0, 0xf000, *arguments)
        u.mem_write(0x6ff00, frame)
        for register, value in ((r.UC_X86_REG_SP, 0xff00), (r.UC_X86_REG_BP, 0),
                (r.UC_X86_REG_CS, segment), (r.UC_X86_REG_IP, offset)):
            u.reg_write(register, value)
        u.emu_start(segment * 16 + offset, 0xfffff, count=10000000, timeout=2000000)
        if u.reg_read(r.UC_X86_REG_CS) != 0xf000 or u.reg_read(r.UC_X86_REG_IP) != 0:
            raise RuntimeError('Texture instruction/time budget exhausted')

    def parameters(self):
        """Run original blend/rate setup, stopping before canvas API setup."""
        from unicorn import UC_HOOK_CODE
        u, r = self.u, self.registers
        # This contiguous portion of the original method uses only its `this`
        # argument; provide its normal Borland stack frame at the slice start.
        u.mem_write(0x6fefe, struct.pack('<5H', 0, 0, 0xf000, 0, 0x7000))
        u.reg_write(r.UC_X86_REG_SP, 0xfefe)
        u.reg_write(r.UC_X86_REG_BP, 0xfefe)
        u.reg_write(r.UC_X86_REG_CS, 0x2000)
        hook = u.hook_add(UC_HOOK_CODE, lambda cpu, _address, _size, _: cpu.emu_stop(),
            begin=0x21ec5, end=0x21ec5)
        try:
            u.emu_start(0x21cf9, 0xfffff, count=1000000, timeout=2000000)
            if u.reg_read(r.UC_X86_REG_IP) != 0x1ec5:
                raise RuntimeError('Texture parameter setup budget exhausted')
        finally: u.hook_del(hook)

    def combine(self, size):
        """Original scanline sampling, seven blend modes and palette indexing."""
        if not 1 <= size <= 256: raise ValueError('Unexpected original globe size')
        u = self.u
        width, height = size * 2, size
        stride = (width + 3) & ~3
        self.call(0x5f7, [0, 0x7000])  # Original two 16x16 blend lookup tables.
        self.parameters()
        def word(offset, value):
            u.mem_write(0x70000 + offset, struct.pack('<H', value))
        word(0x7c, 8)  # Original 8-bit scanline renderer.
        u.mem_write(0x70486, struct.pack('<4H', 0, 0, width, height))
        word(0x48c, height)
        word(0x4ce, 1)
        u.mem_write(0x70028, struct.pack('<HH', 0, 0xa000))
        word(0x42, stride)
        word(0x44, 0)
        # Keep original palette indices for portable JSON. The Windows
        # palette installs its 14 colors in slots 1..14 and duplicates the
        # endpoint colors into slots 0 and 15.
        for index in range(16):
            u.mem_write(0x7048e + 4 * index, struct.pack('<I', index))
        u.mem_write(0xa0000, bytes(stride * height))
        for _ in range(height): self.call(0x1ffb, [0, 0x7000])
        raw = u.mem_read(0xa0000, stride * height)
        indices = [value for y in range(height) for value in raw[y * stride:y * stride + width]]
        if any(value > 15 for value in indices): raise ValueError('Original palette index exceeds 4 bits')
        return dict(w=width, h=height, indices=indices,
            sha256=hashlib.sha256(bytes(indices)).hexdigest())

    def generate(self, texture, seed=None, render_size=None):
        if len(texture) < 38: raise ValueError('Truncated original texture recipe')
        if seed is not None:
            # PLANETS seg3:3d73 replaces the resource seed with PLNT word0.
            texture = struct.pack('<I', seed) + texture[4:]
        u = self.u
        u.mem_write(0x70000, bytes(0x1000))
        u.mem_write(0x80000, bytes(0x8000))
        u.mem_write(0x90000, bytes(0x4000))
        u.mem_write(0x70056, texture[:38])
        u.mem_write(0x7047e, struct.pack('<HH', 0, 0x8000))
        u.mem_write(0x70482, struct.pack('<HH', 0, 0x9000))
        u.mem_write(0x704d2, texture[:4])
        surface = None
        for stage in range(9):
            # The original scheduler resets the PRNG, selects each field's
            # spectral profile, runs its FFT, normalizes and adds perturbation.
            self.call(0x6af, [0, 0x7000])
            if stage == 3: surface = list(struct.unpack('<8192i', u.mem_read(0x80000, 0x8000))[::2])
        detail = list(struct.unpack('<8192i', u.mem_read(0x80000, 0x8000))[::2])
        if any(value < 0 or value > 15 for value in surface + detail):
            raise ValueError('Original normalized texture field exceeds its 4-bit range')
        size = max(struct.unpack_from('<2H', texture, 34))
        sampled = struct.unpack('<4096i', u.mem_read(0x90000, 0x4000))
        result = dict(w=64, h=64, surface=surface, detail=detail,
            seed=struct.unpack_from('<I', texture)[0],
            sampledSurface=dict(w=size, h=size,
                values=[value for y in range(size) for value in sampled[y * 64:y * 64 + size]]),
            sha256=hashlib.sha256(bytes(surface + detail)).hexdigest())
        if render_size is not None: result['combined'] = self.combine(render_size)
        return result


class GlobeProjectionEmulator(TextureEmulator):
    """Original XGlobe quarter-circle and equatorial fixed-point UV tables."""
    def __init__(self, source):
        super().__init__(source)
        engine = original_segments(source / 'AD_MOD.DLL')
        self.code_segment = 0xc000
        self.u.mem_write(0xc0000, engine[34][0])
        self.u.mem_write(0xd0000, engine[0][0])
        for index, base in ((34, 0xc0000), (42, 0x40000)):
            for address, (width, target) in engine[index][1].items():
                if width == 2 and target[0] == 0 and target[1] == 63:
                    self.u.mem_write(base + address, struct.pack('<H', 0x5000))
                elif width == 5 and target == (1, 1, 113):
                    self.u.mem_write(base + address, struct.pack('<H', 12))
                elif width == 3:
                    replacement = (target[2], 0xd000 if target[1] == 1 else 0x4000) \
                        if target[0] == 0 and target[1] in (1, 43) else (0x100, 0xf000)
                    self.u.mem_write(base + address, struct.pack('<HH', *replacement))

    def generate(self, size):
        self.u.mem_write(0x70000, bytes(0x1000))
        self.u.mem_write(0x7003c, struct.pack('<2H', size * 2, size // 2))
        self.call(0xb34, [0, 0x7000, 0, 0x8000])
        rows = list(self.u.mem_read(0x80000, size // 2))
        self.call(0xbcf, [0, 0x7000, 0, 0x9000])
        equator = list(self.u.mem_read(0x90000, 256))
        return dict(mapWidth=size * 2, diameter=size, radius=size // 2,
            rowHalfWidths=rows, equatorOffsets=equator,
            sha256=hashlib.sha256(bytes(rows + equator)).hexdigest())


def export(source, output, projection_only=False):
    _, resources = extract(source / 'PLANETS.AD')
    classes = resource_classes(resources)
    textures = {r.id: r.data for r in resources if classes.get(r.type) == 'TXTR'}
    manifest = json.loads(output.read_text())
    if not projection_only:
        emulator = TextureEmulator(source)
        for planet in manifest['planets']:
            if planet['id'] in textures:
                planet['textureMap'] = emulator.generate(textures[planet['id']], planet['recordId'], planet['renderSize'])
    globe = GlobeProjectionEmulator(source)
    manifest['projectionTables'] = {str(size): globe.generate(size) for size in sorted({p['renderSize'] for p in manifest['planets']})}
    manifest['textureMapSource'] = dict(method='Original 1992 integer spectrum/FFT routines in bounded math-only emulation',
        sourceSha256=SOURCE_HASHES, stages=9, dimensions=[64, 64],
        seedSource='PLNT word 0 replaces TXTR seed at runtime',
        combinedMethod='Original 8-bit scanline sampler and color-combination lookup tables',
        projectionMethod='Original XGlobe BuildRowTable and BuildEquTable integer routines',
        paletteIndex='palette[max(1, min(14, index)) - 1]')
    output.write_text(json.dumps(manifest, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(len(manifest['projectionTables']), 'original globe projection tables exported' if projection_only else
        'projection tables and 69 original Planetary Atlas texture pairs exported')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'all/art/startrek/planetary-atlas/index.json')
    parser.add_argument('--projection-only', action='store_true', help='Refresh original XGlobe tables without recomputing texture maps')
    args = parser.parse_args()
    export(args.source, args.output, args.projection_only)
