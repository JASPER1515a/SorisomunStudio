"""Recreate the signed 2.1.4 distribution using only public 2.1.3 assets and the binary delta."""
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

delta = Path('Studio-2.1.4.delta.zip')
checked(delta, 'd405aaf0cef2ae0cced9ff3745f4a0c0f52b8e97733dcd6e7712a708000768ef')
base = checked(Path('baseline.msi'), '48782e14954ec75939d5df1c28dcf28beedcf931136b00027afb82493d0b3172')
guide = checked(Path('baseline.html'), '80db35559d74f675799337e95215dbce1b6cd754243e240ec19ad2772dffa351')
output = Path('SorisomunStudio-2.1.4-x64.msi')
with TemporaryDirectory() as tmp, ZipFile(delta) as patch:
    folder = Path(tmp)
    cab = folder / 'baseline.cab'
    offset = base.index(b'MSCF')
    length = struct.unpack_from('<I', base, offset + 8)[0]
    cab.write_bytes(base[offset:offset+length])
    del base
    subprocess.run(['expand.exe', '-F:StudioFile', str(cab), str(folder)], check=True)
    old = checked(folder / 'StudioFile', 'aa4f25021c9688284c4fe505261cdc88897bc929f2f9644c411848a39c3841b9')
    app = folder / 'SorisomunStudio.exe'
    helper = folder / 'SorisomunStudio.Update.exe'
    app.write_bytes(apply_delta(patch, 'app', old))
    del old
    helper.write_bytes(patch.read('helper.bin'))
    checked(app, '3a770c517cb19c41636420ef3c7b5e5a2352a62262fa9f732ba03100d2609fe7')
    checked(helper, 'a9ce559c1f718c2d01fba93dec666eac97ab9cae32d345606e9f331434877ca3')
    payload = folder / 'payload.cab'
    msilib.FCICreate(str(payload), [(str(app), 'StudioFile'), (str(helper), 'UpdaterFile')])
    # The original 107-byte cabinet header includes the release file timestamps.
    output.write_bytes(patch.read('prefix.bin') + payload.read_bytes()[107:] + patch.read('suffix.bin'))
    Path('default.html').write_bytes(apply_delta(patch, 'guide', guide))
    Path('latest.txt').write_bytes(patch.read('latest.txt'))
checked(output, '57beca1e89b80ad9a52230e9f41e433f802e19fbd8ea4af110e84d26d9e717ad')
checked(Path('latest.txt'), 'b481a9c4c6c33841d3a983017e0288ca2764ac77b4d77f5e357d3bf81523b0a9')
checked(Path('default.html'), 'f51b4b98de89f34b65f611f3a2e157a15dadd791f254e690057d5e20a4ca3a57')
print('Verified all three files against the original 2.1.4 distribution.')
