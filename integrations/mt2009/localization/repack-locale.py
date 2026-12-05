from pathlib import Path
import shutil
import subprocess
import re

base = Path(r"D:\CodexBuild\mt2009-aervyron")
stage = base / "localize"
out = stage / "repack"
out.mkdir(exist_ok=True)
source = stage / "locale/locale"
destination = out / "locale/locale"
tool = Path(r"D:\CodexBuild\marty58-client\sources\source-client\Srcs\Tools\PackMakerLite\PackMakerLite.exe")
config = stage / "PackMakerLite.json"
shutil.copy2(config, out / config.name)

# Both client languages share the same map and UI graphics. Language tables stay separate.
for language in ("en", "tr"):
    target = destination / language
    shutil.copytree(source / "pl", target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("locale_game_marty.txt"))
    shutil.copytree(stage / "translated-client" / language, target, dirs_exist_ok=True)

shutil.copytree(source / "common", destination / "common", dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("locale_game_*.txt", "locale_interface_*.txt"))
shutil.copytree(stage / "root", out / "root", dirs_exist_ok=True)

literal_keys = {
    "b3b2c0ba20bdc3b0a320c0d4b4cfb4d9": "AERVYRON_TIME_LEFT",
    "b3b2c0ba20b0b3bcf620c0d4b4cfb4d9": "AERVYRON_COUNT_LEFT",
    "53746174757320706f7374616369": "AERVYRON_CHARACTER_STATUS",
    "c7d5bcbabfa120bcbab0f820c7dfbdc0b4cfb4d9": "AERVYRON_CUBE_SUCCESS",
    "b9b0b0edb1e220c0ccb8a7": "AERVYRON_FISH_NAME",
    "b3acbdc3": "AERVYRON_FISHING",
    "2d20b0a1b3aab4d9b6f3b8b6b9d9bbe7203031": "AERVYRON_HELP_ONE",
    "2d20b0a1b3aab4d9b6f3b8b6b9d9bbe7203032": "AERVYRON_HELP_TWO",
    "bdbac5b3c6f7c0cec6ae20b8aebcc2": "AERVYRON_SKILL_RESET",
    "576572736a613a20312e302e30": "AERVYRON_SYSTEM_VERSION",
}
for path in out.rglob("*.py"):
    data = path.read_bytes()
    updated = data.replace(b"locale/pl/", b"locale/en/").replace(b"locale\\pl\\", b"locale\\en\\")
    localized = False
    for raw, key in literal_keys.items():
        literal = bytes.fromhex(raw)
        for quote in (b'"', b"'"):
            value = quote + literal + quote
            if value in updated:
                updated = updated.replace(value, b"uiScriptLocale." + key.encode("ascii"))
                localized = True
    if localized and not re.search(rb"(?m)^import\s+uiScriptLocale\b", updated):
        first_import = re.search(rb"(?m)^import\s+", updated)
        header = re.match(rb"^(?:\xef\xbb\xbf)?(?:#[^\r\n]*\r?\n){0,2}", updated)
        pos = first_import.start() if first_import else header.end()
        newline = b"\r\n" if b"\r\n" in updated else b"\n"
        updated = updated[:pos] + b"import uiScriptLocale" + newline + updated[pos:]
    if data != updated:
        path.write_bytes(updated)

for name in ("root", "locale"):
    subprocess.run([str(tool), "--nolog", "--parallel", "-p", name], cwd=out, check=True)
    for ext in (".index", ".data"):
        path = out / (name + ext)
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Packed file missing: {path}")
print("Localized game packs built.", flush=True)
