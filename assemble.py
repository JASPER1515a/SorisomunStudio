"""Recreate the signed 2.1.3 distribution using only public 2.0.8 assets and the binary delta."""
from hashlib import sha256
import json
import msilib
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f'Hash mismatch for {path.name}')
    return data

def apply_delta(archive, part, original):
    data = {'old': original, 'new': archive.read(part + '.delta')}
    return b''.join(data[source][start:start+size] for source, start, size in json.loads(archive.read(part + '.json')))

delta = Path('Studio-2.1.3.delta.zip')
checked(delta, '5745c464c0d2806c5b512ef001e87da2b98e24d84c4f1882e3b2866c808b2732')
base = checked(Path('baseline.msi'), 'c55896306e6046eb8ea62d962616f54bf1cedfad0e0b7fb93d04dabd4b70bc94')
guide = checked(Path('baseline.html'), 'b8477f9d8ab99b8d2ba580ad3529d9d7760a010dc4d2d6cb69ab309c6eadcd2f')
output = Path('SorisomunStudio-2.1.3-x64.msi')
with TemporaryDirectory() as tmp, ZipFile(delta) as patch:
    folder = Path(tmp)
    cab = folder / 'baseline.cab'
    offset = base.index(b'MSCF')
    length = struct.unpack_from('<I', base, offset + 8)[0]
    cab.write_bytes(base[offset:offset+length])
    del base
    subprocess.run(['expand.exe', '-F:StudioFile', str(cab), str(folder)], check=True)
    old = checked(folder / 'StudioFile', 'a9d182378de3360ce68bccd9bb4ec8b298ad0c0d522c2e3b4d229eaa97abb818')
    app = folder / 'SorisomunStudio.exe'
    helper = folder / 'SorisomunStudio.Update.exe'
    app.write_bytes(apply_delta(patch, 'app', old))
    del old
    helper.write_bytes(patch.read('helper.bin'))
    checked(app, 'aa4f25021c9688284c4fe505261cdc88897bc929f2f9644c411848a39c3841b9')
    checked(helper, 'c2c6e75e9e37a541ae9d2f22ad01ca0c39cfbdd0271341299b670076a05c13d7')
    payload = folder / 'payload.cab'
    msilib.FCICreate(str(payload), [(str(app), 'StudioFile'), (str(helper), 'UpdaterFile')])
    # The original 107-byte cabinet header includes the release file timestamps.
    output.write_bytes(patch.read('prefix.bin') + payload.read_bytes()[107:] + patch.read('suffix.bin'))
    Path('default.html').write_bytes(apply_delta(patch, 'guide', guide))
    Path('latest.txt').write_bytes(patch.read('latest.txt'))
checked(output, '48782e14954ec75939d5df1c28dcf28beedcf931136b00027afb82493d0b3172')
checked(Path('latest.txt'), 'de9d1f16259c71057170c4e014157f3ff016fa449e362560a4ddd45363eb08de')
checked(Path('default.html'), '80db35559d74f675799337e95215dbce1b6cd754243e240ec19ad2772dffa351')
print('Verified all three files against the original 2.1.3 distribution.')
