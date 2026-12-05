import argparse
from pathlib import Path
import shutil
import subprocess


arguments = argparse.ArgumentParser(description="Build the MT2009 Krallık Savaşı map packs")
arguments.add_argument("--stage", required=True, type=Path, help="Working directory with the unpacked gamedata and PackMakerLite.json")
arguments.add_argument("--assets", required=True, type=Path, help="Directory containing the original metin2_map_sungzi folders")
arguments.add_argument("--client-pack", required=True, type=Path, help="Installed MT2009 pack directory containing Index")
arguments.add_argument("--packer", required=True, type=Path, help="PackMakerLite executable")
options = arguments.parse_args()
stage = options.stage.resolve()
source = options.assets.resolve()
client_pack = options.client_pack.resolve()
packer = options.packer.resolve()

maps = {"metin2_map_sungzi": (921600, 0, 2, 2), "metin2_map_sungzi_snow": (1152000, 0, 3, 3),
        "metin2_map_sungzi_desert_01": (1228800, 0, 4, 4)}
for suffix, y in enumerate((102400, 204800, 307200), 1):
    maps[f"metin2_map_sungzi_flame_hill_{suffix:02}"] = (1126400, y, 2, 4)
    maps[f"metin2_map_sungzi_snow_pass{suffix:02}"] = (1177600, y, 2, 4)
    maps[f"metin2_map_sungzi_desert_hill_{suffix:02}"] = (1228800, y, 2, 4)

for name, (x, y, width, height) in maps.items():
    destination = stage / "war_maps/maps" / name
    shutil.copytree(source / name, destination, dirs_exist_ok=True)
    setting = destination / "setting.txt"
    data = setting.read_bytes()
    lines = data.splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.startswith(b"BasePosition"))
    assert tuple(map(int, next(line for line in lines if line.startswith(b"MapSize")).split()[1:])) == (width, height)
    assert (destination / "mapproperty.txt").is_file()
    for column in range(width):
        for row in range(height):
            assert (destination / f"{column:03}{row:03}" / "height.raw").is_file()
    lines[index] = f"BasePosition\t{x}\t{y}\r\n".encode()
    setting.write_bytes(b"".join(lines))

atlas = stage / "gamedata/gamedata/atlasinfo.txt"
original_atlas = stage / "atlasinfo.original"
if not original_atlas.exists():
    original_atlas.write_bytes(atlas.read_bytes())
original_lines = original_atlas.read_bytes().splitlines(keepends=True)
active_coordinates = {data[:2] for data in maps.values()}
prefix_entries = b"".join(f"{name}\t{x}\t{y}\t{width}\t{height}\r\n".encode()
                          for name, (x, y, width, height) in maps.items())
remaining_entries = []
for line in original_lines:
    fields = line.split()
    if len(fields) == 5 and fields[0].startswith(b"metin2_map_sungzi"):
        if tuple(map(int, fields[1:3])) in active_coordinates:
            continue
    remaining_entries.append(line)
atlas.write_bytes(prefix_entries + b"".join(remaining_entries))

index = (client_pack / "Index").read_bytes()
if b"war_maps" not in index.splitlines():
    index = index.rstrip(b"\r\n") + b"\r\n*\r\nwar_maps\r\n"
(stage / "Index").write_bytes(index)
for package in ("war_maps", "gamedata"):
    subprocess.run([str(packer), "--nolog", "--parallel", "-p", package], cwd=stage, check=True)
    for extension in (".data", ".index"):
        assert (stage / (package + extension)).stat().st_size > 0
print(f"Built client terrain and atlas for {len(maps)} war maps")
