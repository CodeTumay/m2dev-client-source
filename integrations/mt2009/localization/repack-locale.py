from pathlib import Path
import shutil
import subprocess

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

for path in out.rglob("*.py"):
    data = path.read_bytes()
    updated = data.replace(b"locale/pl/", b"locale/en/").replace(b"locale\\pl\\", b"locale\\en\\")
    if data != updated:
        path.write_bytes(updated)

for name in ("root", "locale"):
    subprocess.run([str(tool), "--nolog", "--parallel", "-p", name], cwd=out, check=True)
    for ext in (".index", ".data"):
        path = out / (name + ext)
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Packed file missing: {path}")
print("Localized game packs built.", flush=True)
