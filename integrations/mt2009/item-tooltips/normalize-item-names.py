"""Write explicit VNUM names for the client's native item catalogue loader."""

from pathlib import Path
import sys


def normalize(source, language):
    exact, defaults = {}, {}
    for line in source.splitlines():
        if not line.strip():
            continue
        key, name = line.split(b"\t", 1)
        name = name.strip()
        lower, separator, upper = key.partition(b"~")
        if separator:
            for vnum in range(int(lower), int(upper) + 1):
                defaults.setdefault(vnum, name)
        else:
            exact[int(key)] = name
    pack_name = {"tr": b"Oto Av Paketi (7 G\xfcn)", "en": b"Auto Hunt Pack (7 Days)"}[language]
    exact.setdefault(72350, pack_name)
    defaults.update(exact)
    return b"".join(f"{vnum}\t".encode() + name + b"\t\n" for vnum, name in sorted(defaults.items()))


if __name__ == "__main__":
    locale = Path(sys.argv[1])
    for language in ("tr", "en"):
        path = locale / language / "item_names.txt"
        path.write_bytes(normalize(path.read_bytes(), language))
