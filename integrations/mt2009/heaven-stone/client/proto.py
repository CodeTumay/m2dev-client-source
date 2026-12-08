import importlib.util
from pathlib import Path
import struct
import subprocess
import tempfile

stage = Path(__file__).resolve().parent
settings = importlib.util.spec_from_file_location('heaven',stage.parent/'mt2009-heaven-stone-settings.py')
feature = importlib.util.module_from_spec(settings)
settings.loader.exec_module(feature)
path = stage/'gamedata/gamedata/item_proto'
codec = stage/'lzo-file.exe'
original = (stage/'item_proto.before').read_bytes() if (stage/'item_proto.before').exists() else path.read_bytes()
(stage/'item_proto.before').write_bytes(original)
key = (173217, 72619434, 408587239, 27973291)
mask = 0xffffffff
delta = 0x9e3779b9


def decrypt(data):
    out = bytearray()
    for left, right in struct.iter_unpack('<II', data):
        total = (32 * delta) & mask
        for _ in range(32):
            right = (right - ((((left << 4) ^ (left >> 5)) + left) ^ (total + key[(total >> 11) & 3]))) & mask
            total = (total - delta) & mask
            left = (left - ((((right << 4) ^ (right >> 5)) + right) ^ (total + key[total & 3]))) & mask
        out.extend(struct.pack('<II', left, right))
    return out


def lzo(mode, data, size):
    with tempfile.TemporaryDirectory(dir=stage) as temp:
        source = Path(temp)/'input'
        target = Path(temp)/'output'
        source.write_bytes(data)
        subprocess.run([str(codec),mode,str(source),str(target),str(size)],check=True)
        return target.read_bytes()


magic, version, stride, size, packed_size = struct.unpack_from('<4s4I',original)
marker, encrypted_size, compressed_size, raw_size = struct.unpack_from('<4s3I',original,20)
assert magic == b'MIPX' and version == 1 and stride == 184 and marker == b'MCOZ'
assert raw_size == size * stride and packed_size == len(original)-20
if encrypted_size:
    compressed = decrypt(original[36:36+encrypted_size])
else:
    compressed = original[36:]
assert compressed.startswith(b'MCOZ'),bytes(compressed[:4])
raw = lzo('unpack',compressed[4:4+compressed_size],raw_size)
records = [bytearray(raw[i:i+stride]) for i in range(0,len(raw),stride)]
by_id = {struct.unpack_from('<I', record)[0]: record for record in records}
assert len(by_id) == size
scroll = by_id[feature.SCROLL]
assert scroll[74] == 16
scroll[74:78] = bytes((3,2,0,1))
struct.pack_into('<III',scroll,78,200,0,8196)
scroll[114:124] = bytes(10)
scroll[139:163] = bytes(24)
for vnum in feature.STONES:
    source, target = by_id[vnum], by_id[vnum+100]
    assert source[74] == 10 and target[74] in (0,10), (vnum, source[74],target[74])
    target[74:] = source[74:]
    struct.pack_into('<IH',target,175,0,0)
    if vnum in feature.STRENGTH:
        struct.pack_into('<i',target,125,feature.STRENGTH[vnum])
    struct.pack_into('<IH',source,175,vnum+100,feature.RECIPES[vnum])
after = b''.join(records)
encoded = lzo('pack',after,0)
assert lzo('unpack',encoded,raw_size) == after
payload = struct.pack('<4s3I',b'MCOZ',0,len(encoded),raw_size) + b'MCOZ' + encoded
path.write_bytes(struct.pack('<4s4I',magic,version,stride,size,len(payload)) + payload)
changed = {vnum for i,vnum in enumerate(by_id) if records[i] != raw[i*stride:(i+1)*stride]}
assert feature.SCROLL in changed
assert changed <= {feature.SCROLL,*feature.STONES,*(v+100 for v in feature.STONES)},changed
icons = path.with_name('item_list.txt')
data = icons.read_bytes()
placeholder = b'71056\tETC\ticon/item/25040.tga'
original_icon = b'71056\tETC\ticon/item/71056.tga'
if placeholder in data:
    assert data.count(placeholder) == 1 and original_icon not in data
    icons.write_bytes(data.replace(placeholder,original_icon))
elif b'71056\tETC\t' not in data:
    ending = b'\r\n' if b'\r\n' in data else b'\n'
    icons.write_bytes(data.rstrip(b'\r\n') + ending + original_icon + ending)
print(f'{len(changed)} item records verified after compression; all unrelated records identical')
