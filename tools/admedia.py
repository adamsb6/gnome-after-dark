#!/usr/bin/env python3
"""Read FAT12 distribution floppies and expand SZDD files without running installers."""
import argparse
import io
from pathlib import Path, PurePosixPath
import struct
import subprocess
import tempfile
import zipfile
import zlib


def installer_strings(data):
    """Read InstallShield's length-prefixed string constants, without executing it."""
    for pos in range(len(data)-3):
        if data[pos] != ord('a'): continue
        size = struct.unpack_from('<H', data, pos+1)[0]
        value = data[pos+3:pos+3+size]
        if 4 <= size <= 128 and len(value) == size and all(32 <= byte < 127 for byte in value):
            yield value


def extract_twisted(image, destination):
    listing = subprocess.check_output(['bsdtar', '-tf', str(image)], text=True).splitlines()
    files = sorted({name for name in listing if name.upper().startswith('INSTALL/')})
    def read(name): return subprocess.check_output(['bsdtar', '-xOf', str(image), name])
    installer = next(name for name in files if name.upper().endswith('/INSTALL.INS'))
    probe = next(name for name in files if name.upper().endswith('/CHAM.ZIP'))
    password = None
    with zipfile.ZipFile(io.BytesIO(read(probe))) as archive:
        member = archive.namelist()[0]
        for candidate in dict.fromkeys(installer_strings(read(installer))):
            try: archive.read(member, pwd=candidate)
            except (RuntimeError, zipfile.BadZipFile, ValueError, zlib.error): continue
            password = candidate; break
    if password is None: raise ValueError('Cannot locate this distribution\'s archive key in its installer data')
    destination.mkdir(parents=True, exist_ok=True)
    count = 0
    for name in files:
        if not name.upper().endswith('.ZIP'): continue
        # The disc has alternate device arrangements under identical filenames.
        # Use the General MIDI set with the GM synthesizer used by our importer.
        if name.upper().endswith('/MUSIC.ZIP') and any(path.upper().endswith('/MUSICG.ZIP') for path in files): continue
        with zipfile.ZipFile(io.BytesIO(read(name))) as archive:
            for member in archive.infolist():
                if member.is_dir(): continue
                relative = PurePosixPath(member.filename.replace('\\', '/'))
                if relative.is_absolute() or '..' in relative.parts or member.file_size > 64*1024*1024:
                    raise ValueError('Unsafe installer archive entry')
                target = destination.joinpath(*relative.parts)
                if not target.resolve().is_relative_to(destination.resolve()): raise ValueError('Archive entry escapes output directory')
                data = archive.read(member, pwd=password)
                if target.exists() and target.read_bytes() != data: raise ValueError('Conflicting file: '+member.filename)
                target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(data); count += 1
    return count


def expand_szdd(data):
    if data[:8] != b'SZDD\x88\xf0\x27\x33':
        return data
    if len(data) < 14 or data[8] != ord('A'):
        raise ValueError('Unsupported SZDD header')
    size = struct.unpack_from('<I', data, 10)[0]
    if size > 64 * 1024 * 1024:
        raise ValueError('SZDD output is too large')
    ring, cursor, pos, out = bytearray(b' ' * 4096), 4080, 14, bytearray()
    while len(out) < size:
        if pos >= len(data):
            raise ValueError('Truncated SZDD stream')
        flags = data[pos]; pos += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (1 << bit):
                if pos >= len(data): raise ValueError('Truncated SZDD literal')
                chunk = bytes([data[pos]]); pos += 1
                ring[cursor] = chunk[0]; cursor = (cursor + 1) & 4095; out += chunk
            else:
                if pos + 2 > len(data): raise ValueError('Truncated SZDD match')
                offset = data[pos] | ((data[pos + 1] & 240) << 4)
                length = (data[pos + 1] & 15) + 3; pos += 2
                for index in range(length):
                    value = ring[(offset + index) & 4095]
                    ring[cursor] = value; cursor = (cursor + 1) & 4095; out.append(value)
                    if len(out) >= size: break
    return bytes(out)


def fat12_files(data):
    if len(data) < 512: raise ValueError('Truncated FAT boot sector')
    bps = struct.unpack_from('<H', data, 11)[0]
    spc, reserved, fats = data[13], struct.unpack_from('<H', data, 14)[0], data[16]
    entries, spf = struct.unpack_from('<H', data, 17)[0], struct.unpack_from('<H', data, 22)[0]
    if bps not in (512, 1024, 2048, 4096) or not spc or not spf or not fats:
        raise ValueError('Unsupported FAT12 geometry')
    fat = data[reserved * bps:(reserved + spf) * bps]
    root = (reserved + fats * spf) * bps
    first = root + ((entries * 32 + bps - 1) // bps) * bps
    cluster_size = spc * bps
    def chain(cluster):
        seen, out = set(), bytearray()
        while 2 <= cluster < 4080:
            if cluster in seen: raise ValueError('Cyclic FAT chain')
            seen.add(cluster)
            start = first + (cluster - 2) * cluster_size
            if start + cluster_size > len(data): raise ValueError('FAT cluster outside image')
            out += data[start:start + cluster_size]
            offset = cluster * 3 // 2
            if offset + 2 > len(fat): raise ValueError('Invalid FAT entry')
            value = struct.unpack_from('<H', fat, offset)[0]
            cluster = value >> 4 if cluster & 1 else value & 4095
        return bytes(out)
    directories = set()
    def walk(records, prefix=''):
        for offset in range(0, len(records) - 31, 32):
            record = records[offset:offset + 32]
            if record[0] == 0: break
            if record[0] == 229 or record[11] & 8: continue
            stem, ext = record[:8].decode('cp437').rstrip(), record[8:11].decode('cp437').rstrip()
            if stem in ('.', '..'): continue
            name = stem + ('.' + ext if ext else '')
            if '/' in name or '\\' in name: raise ValueError('Unsafe FAT filename')
            path = prefix + name
            cluster = struct.unpack_from('<H', record, 26)[0]
            if record[11] & 16:
                if cluster in directories: raise ValueError('Cyclic FAT directory')
                directories.add(cluster); yield from walk(chain(cluster), path + '/')
            else:
                size = struct.unpack_from('<I', record, 28)[0]
                content = chain(cluster) if size else b''
                if len(content) < size: raise ValueError('Truncated FAT file')
                yield path, content[:size]
    yield from walk(data[root:root + entries * 32])


def extract_floppy(image, destination, kwaj=None):
    count = 0
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in fat12_files(image.read_bytes()):
        if data[:8] == b'SZDD\x88\xf0\x27\x33':
            missing = chr(data[9]) if data[9] else ''
            name = name[:-1] + missing if name.endswith('_') else name
            data = expand_szdd(data)
        elif data[:8] == b'KWAJ\x88\xf0\x27\xd1':
            if not kwaj: raise ValueError('KWAJ input requires --kwaj /path/to/kwaj-expand (tools/kwaj-expand.c)')
            extensions = {'AD_': 'AD', 'DL_': 'DLL', 'EX_': 'EXE', 'WA_': 'WAV', 'BM_': 'BMP', 'HL_': 'HLP',
                          'IN_': 'INI', 'MS_': 'MST', 'CO_': 'COM', 'DR_': 'DRV', '38_': '386', 'NS_': 'NS3'}
            stem, _, ext = name.rpartition('.')
            if ext not in extensions: raise ValueError('Unknown compressed extension: ' + name)
            name = stem + '.' + extensions[ext]
            with tempfile.TemporaryDirectory(prefix='after-dark-kwaj-') as scratch:
                packed, unpacked = Path(scratch) / 'input', Path(scratch) / 'output'
                packed.write_bytes(data)
                subprocess.run([str(kwaj), str(packed), str(unpacked)], check=True)
                data = unpacked.read_bytes()
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts: raise ValueError('Unsafe output path')
        target = destination.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != data: raise ValueError('Conflicting file: ' + name)
        target.write_bytes(data); count += 1
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('images', type=Path, nargs='+'); parser.add_argument('-o', '--output', type=Path, required=True)
    parser.add_argument('--twisted', action='store_true', help='Read the Totally Twisted ISO and its installer archives')
    parser.add_argument('--kwaj', type=Path, help='Helper built from tools/kwaj-expand.c with libmspack')
    args = parser.parse_args()
    for image in args.images: print(image.name, extract_twisted(image, args.output) if args.twisted else extract_floppy(image, args.output, args.kwaj), 'files')
