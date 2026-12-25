"""Recreate the signed 2.1.6 distribution using only public 2.1.4 assets and the binary delta."""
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

delta = Path('Studio-2.1.6.delta.zip')
checked(delta, 'fa9c3302c4c46e028eb88865a290a8ca87f1b11cd573c9183a37ae189fd90fa4')
base = checked(Path('baseline.msi'), '57beca1e89b80ad9a52230e9f41e433f802e19fbd8ea4af110e84d26d9e717ad')
guide = checked(Path('baseline.html'), 'f51b4b98de89f34b65f611f3a2e157a15dadd791f254e690057d5e20a4ca3a57')
output = Path('SorisomunStudio-2.1.6-x64.msi')
with TemporaryDirectory() as tmp, ZipFile(delta) as patch:
    folder = Path(tmp)
    cab = folder / 'baseline.cab'
    offset = base.index(b'MSCF')
    length = struct.unpack_from('<I', base, offset + 8)[0]
    cab.write_bytes(base[offset:offset+length])
    del base
    subprocess.run(['expand.exe', '-F:StudioFile', str(cab), str(folder)], check=True)
    old = checked(folder / 'StudioFile', '3a770c517cb19c41636420ef3c7b5e5a2352a62262fa9f732ba03100d2609fe7')
    app = folder / 'SorisomunStudio.exe'
    helper = folder / 'SorisomunStudio.Update.exe'
    app.write_bytes(apply_delta(patch, 'app', old))
    del old
    helper.write_bytes(patch.read('helper.bin'))
    checked(app, 'cf1d1ad63b6398a3a32793e4e0e0829d8b7045b2d16dd73be7cbcde941010934')
    checked(helper, '14d7c0b6dd56efc3d30edcd1454959de404acba8a22ec55426ad86f33bfa45fc')
    payload = folder / 'payload.cab'
    msilib.FCICreate(str(payload), [(str(app), 'StudioFile'), (str(helper), 'UpdaterFile')])
    # The original 107-byte cabinet header includes the release file timestamps.
    output.write_bytes(patch.read('prefix.bin') + payload.read_bytes()[107:] + patch.read('suffix.bin'))
    Path('default.html').write_bytes(apply_delta(patch, 'guide', guide))
    Path('latest.txt').write_bytes(patch.read('latest.txt'))
checked(output, '303d48a434452d8f462eeeaf354792f5a537dbe39309e3c4eb114694ae1e38a2')
checked(Path('latest.txt'), '722fc7b877c40aed953e2344492a9a3309e610e623e3c55cb03860a65b5a7c71')
checked(Path('default.html'), '44bcbccb299543eb037b4481e045f5fb1fab9479566517afabe32d133fc26cdf')
print('Verified all three files against the original 2.1.6 distribution.')
