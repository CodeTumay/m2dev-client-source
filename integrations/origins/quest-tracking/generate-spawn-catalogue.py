from collections import defaultdict
import json
from pathlib import Path
import re
import sys


OPEN_MAPS = {1, 3, 5, 21, 23, 25, 41, 43, 45, 61, 62, 63, 64, 65, 66, 67,
             68, 69, 70, 71, 79, 104, 108, 109}


def group_table(path):
    groups = {}
    for block in re.findall(rb"\{([^}]+)\}", path.read_bytes()):
        match = re.search(rb"(?mi)^\s*vnum\s+(\d+)", block)
        if not match:
            continue
        group = int(match[1])
        races = set()
        for line in block.splitlines():
            fields = line.split(b"//", 1)[0].split()
            if len(fields) >= 3 and (fields[0].isdigit() or fields[0].lower() == b"leader"):
                value = fields[-1] if path.name == "group.txt" else fields[1]
                if value.isdigit():
                    races.add(int(value))
        groups[group] = races
    return groups


def make_catalog(locale, map_index, names, output):
    maps = [row for row in json.loads(map_index.read_text()) if row[0] in OPEN_MAPS]
    groups = group_table(locale / "group.txt")
    group_groups = {
        group: set().union(*(groups.get(member, ()) for member in members))
        for group, members in group_table(locale / "group_group.txt").items()
    }
    warps = {}
    for line in names.read_bytes().splitlines():
        match = re.fullmatch(rb"(1\d{4})\s+\S+\s+(\d+)\s+(\d+)\s*", line)
        if match:
            warps[int(match[1])] = int(match[2]) * 100, int(match[3]) * 100
    spawns = defaultdict(lambda: defaultdict(dict))
    exits = defaultdict(set)
    for map_id, key, left, top, width, height in maps:
        assert (locale / "map" / key).is_dir(), key
        for name in ("npc.txt", "regen.txt", "stone.txt", "boss.txt"):
            path = locale / "map" / key / name
            if not path.exists():
                continue
            for line in path.read_bytes().splitlines():
                fields = line.split(b"//", 1)[0].split()
                if len(fields) != 11 or fields[0][:1] not in (b"m", b"g", b"r"):
                    continue
                try:
                    x, y = int(fields[1]) * 100, int(fields[2]) * 100
                    amount, vnum = int(fields[9]), int(fields[10])
                except ValueError:
                    continue
                if amount <= 0 or not (0 < x < width * 25600 and 0 < y < height * 25600):
                    continue
                kind = fields[0][:1]
                if kind == b"m" and vnum in warps:
                    wx, wy = warps[vnum]
                    for destination, _, bx, by, bw, bh in maps:
                        if destination != map_id and bx <= wx < bx + bw * 25600 and by <= wy < by + bh * 25600:
                            exits[map_id].add((destination, x, y))
                            break
                    continue
                races = groups.get(vnum, ()) if kind == b"g" else group_groups.get(vnum, ()) if kind == b"r" else (vnum,)
                for race in races:
                    spawns[map_id][race].setdefault((x // 800, y // 800), (x, y))
    with output.open("w", encoding="ascii", newline="\n") as file:
        file.write("# Generated from the Golden Age map spawn and warp tables.\n")
        file.write("MAPS = {\n")
        for map_id, key, left, top, _, _ in maps:
            file.write("    %d: (%r, %d, %d),\n" % (map_id, key, left, top))
        file.write("}\n\nPORTALS = {\n")
        for map_id, links in sorted(exits.items()):
            file.write("    %d: %r,\n" % (map_id, tuple(sorted(links))))
        file.write("}\n\nSPAWNS = {\n")
        for map_id, races in sorted(spawns.items()):
            file.write("    %d: {\n" % map_id)
            for race, cells in sorted(races.items()):
                file.write("        %d: %r,\n" % (race, tuple(sorted(cells.values()))))
            file.write("    },\n")
        file.write("}\n")
    print(f"{len(maps)} maps, {sum(len(v) for v in exits.values())} physical exits, "
          f"{sum(len(cells) for races in spawns.values() for cells in races.values())} spawn cells")


if __name__ == "__main__":
    make_catalog(*map(Path, sys.argv[1:]))
