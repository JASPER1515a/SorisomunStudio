"""Recreate the signed 2.0.8 distribution using only public 2.0.6 assets and the binary delta."""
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

delta = Path('Studio-2.0.8.delta.zip')
checked(delta, 'd9c66ecd06748c65b871a862fc515b8426382431f01877a4133a3c395c4d59b6')
base = checked(Path('baseline.msi'), 'e5f7ebbdf09a27a8ad8f55801864385f0f2c0314f1828da60a5de47049c097e4')
guide = checked(Path('baseline.html'), 'b9ae3d0d0887297ed735b30959456c9cc9b5fab42f49cfee5a7953543b333606')
output = Path('SorisomunStudio-2.0.8-x64.msi')
with TemporaryDirectory() as tmp, ZipFile(delta) as patch:
    folder = Path(tmp)
    cab = folder / 'baseline.cab'
    offset = base.index(b'MSCF')
    length = struct.unpack_from('<I', base, offset + 8)[0]
    cab.write_bytes(base[offset:offset+length])
    del base
    subprocess.run(['expand.exe', '-F:StudioFile', str(cab), str(folder)], check=True)
    old = checked(folder / 'StudioFile', 'b52fad404f50ba0c68b8a139e492ae41fa9abf89907c0edc8dece46fc9e1b7b3')
    app = folder / 'SorisomunStudio.exe'
    helper = folder / 'SorisomunStudio.Update.exe'
    app.write_bytes(apply_delta(patch, 'app', old))
    del old
    helper.write_bytes(patch.read('helper.bin'))
    checked(app, 'a9d182378de3360ce68bccd9bb4ec8b298ad0c0d522c2e3b4d229eaa97abb818')
    checked(helper, 'b4890a4896aae246b0744442fcfc14d97d6eb3ae73fdda4fc9c990fa9dcfb04e')
    payload = folder / 'payload.cab'
    msilib.FCICreate(str(payload), [(str(app), 'StudioFile'), (str(helper), 'UpdaterFile')])
    # The original 107-byte cabinet header includes the release file timestamps.
    output.write_bytes(patch.read('prefix.bin') + payload.read_bytes()[107:] + patch.read('suffix.bin'))
    Path('default.html').write_bytes(apply_delta(patch, 'guide', guide))
    Path('latest.txt').write_bytes(patch.read('latest.txt'))
checked(output, 'c55896306e6046eb8ea62d962616f54bf1cedfad0e0b7fb93d04dabd4b70bc94')
checked(Path('latest.txt'), '15cc74b1329f25c70a24cd68d690be82adb35451278a84d8e35878ffc4ea39fe')
checked(Path('default.html'), 'b8477f9d8ab99b8d2ba580ad3529d9d7760a010dc4d2d6cb69ab309c6eadcd2f')
print('Verified all three files against the original 2.0.8 distribution.')
