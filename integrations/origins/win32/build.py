from argparse import ArgumentParser
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
from zipfile import ZipFile
from xml.sax.saxutils import escape


here = Path(__file__).resolve().parent
origins = here.parent
lock = json.loads((here / "inputs.json").read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")


def run(program, *args, **kwargs):
    subprocess.run([str(program), *map(str, args)], check=True, **kwargs)


def visual_studio(given):
    if given:
        return given.resolve()
    installer = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    selected = subprocess.check_output([
        str(installer), "-latest", "-products", "*", "-version", "[17.0,18.0)",
        "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath",
    ], text=True).strip()
    if not selected:
        raise ValueError("Visual Studio 2022 with C++ x86 support was not found")
    return Path(selected)


def configure_project(path, source_path):
    raw = path.read_bytes()
    text = raw.decode("latin1")

    def release_group(match):
        group = match.group(0)
        group = re.sub(r"<DebugInformationFormat>[^<]*</DebugInformationFormat>", "", group)
        group = group.replace("<ClCompile>", (
            "<ClCompile><DebugInformationFormat>None</DebugInformationFormat>"
            '<AdditionalOptions>/Brepro /experimental:deterministic /pathmap:"' + escape(str(source_path)) + '=/_/win32" '
            "%(AdditionalOptions)</AdditionalOptions>"
        ), 1)
        if "<Link>" in group:
            group = re.sub(r"<GenerateDebugInformation>[^<]*</GenerateDebugInformation>", "", group)
            group = group.replace("<Link>", "<Link><GenerateDebugInformation>false</GenerateDebugInformation>", 1)
            start = group.index("<Link>")
            end = group.index("</Link>", start)
            link = group[start:end]
            if "<AdditionalOptions>" in link:
                link = link.replace("<AdditionalOptions>", "<AdditionalOptions>/Brepro ", 1)
            else:
                link += "<AdditionalOptions>/Brepro %(AdditionalOptions)</AdditionalOptions>"
            group = group[:start] + link + group[end:]
        return re.sub(r"<PostBuildEvent>.*?</PostBuildEvent>", "", group, flags=re.S)

    text, count = re.subn(
        r"<ItemDefinitionGroup\b[^>\r\n]*Release\|Win32[^>\r\n]*>.*?</ItemDefinitionGroup>",
        release_group, text, flags=re.S,
    )
    if count != 1:
        raise ValueError(f"Expected exactly one Release Win32 project configuration: {path}")
    if path.name == "UserInterface.vcxproj":
        marker = "<AdditionalDependencies>legacy_stdio_definitions.lib;"
        if text.count(marker) != 3:
            raise ValueError("Unexpected game linker dependencies")
        text = text.replace(marker, marker + "$(WebView2SdkDirectory)\\x86\\WebView2LoaderStatic.lib;version.lib;")
    end = text.rindex("</Project>")
    text = text[:end] + '  <Target Name="BscMake" />\n' + text[end:]
    path.write_bytes(text.encode("latin1"))


def build_native(stage, output, studio, jobs):
    tools = stage / "tools"
    source = stage / "Source Client"
    sdk = stage / "WebView2SDK"
    with ZipFile(tools / lock["webview"]) as archive:
        for name in ("include/WebView2.h", "x86/WebView2LoaderStatic.lib"):
            target = sdk / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read("build/native/" + name))
    for patch in ("market-webview/native.patch", "loot-chest/loot-chest-names.patch"):
        run("git", "apply", "--ignore-space-change", "--whitespace=nowarn", origins / patch, cwd=source)
    shutil.copyfile(origins / "market-webview/MarketWebView.cpp", source / "CWebBrowser/MarketWebView.cpp")
    for feature, entry in (
        ("refine-glow/patch-client.py", "apply"),
        ("autohunt/patch-native.py", "apply"),
        ("autohunt/patch-package-item.py", "apply"),
        ("client-hardening/patch-native.py", "apply"),
        ("saved-account-native.py", "apply"),
        ("port-routing.py", "apply"),
        ("atlas-navigation/patch-atlas-navigation.py", "apply_native"),
        ("quest-tracking/patch-quest-tracking.py", "native"),
    ):
        runpy.run_path(str(origins / feature))[entry](source)
    shutil.copyfile(origins / "Launcher.ico", source / "UserInterface/metin2.ico")
    cpp = source / "UserInterface/UserInterface.cpp"
    cpp.write_bytes(cpp.read_bytes().replace(b"__TIMESTAMP__", b'"Golden Age Win32"'))
    xor_header = stage / "Extern/include/xorstr.h"
    xor_source = xor_header.read_bytes()
    time_seed = b"constexpr auto time = __TIME__;"
    if xor_source.count(time_seed) != 1:
        raise ValueError("Unexpected legacy XOR seed definition")
    # This seed obfuscates literals; it does not provide cryptographic security.
    xor_header.write_bytes(xor_source.replace(time_seed, b'constexpr auto time = "12:00:00";'))
    for project in source.glob("*/*.vcxproj"):
        configure_project(project, stage)
    build = stage / "out"
    environment = {name: value for name, value in os.environ.items()
                   if name.upper() not in {"CL", "_CL_", "LINK", "_LINK_", "INCLUDE", "LIB", "LIBPATH"}}
    with (output / "win32-build.log").open("wb") as stream:
        run(studio / "MSBuild/Current/Bin/amd64/MSBuild.exe", source / "Metin2Client.sln",
            "/t:Build", f"/m:{jobs}", "/p:Configuration=Release", "/p:Platform=Win32",
            "/p:PlatformToolset=v143", f"/p:VCToolsVersion={lock['msvc']}",
            f"/p:WindowsTargetPlatformVersion={lock['sdk']}",
            f"/p:WebView2SdkDirectory={sdk}", f"/p:OutDir={build}{os.sep}",
            f"/p:UserRootDir={stage / 'user-props'}", "/nodeReuse:false",
            "/nologo", "/v:minimal", stdout=stream, stderr=subprocess.STDOUT, env=environment)
    exe = output / "Metin2_Release.exe"
    shutil.copyfile(build / "metin2client.exe", exe)
    binary = exe.read_bytes()
    if not all(marker + b"\0" in binary for marker in (
        b"ProtectSavedAccount", b"ShowAutoHuntRange", b"M2O_LOOPBACK_%u", b"FindAtlasRoute", b"GetQuestWalkTargets"
    )):
        raise ValueError("The game EXE is missing an expected Golden Age integration")


def build_locale_logo_pack(editing, destination, packer, candidate_pack):
    for name in ("locale.index", "locale.data"):
        shutil.copyfile(destination / name, editing / name)
    run(packer, "--nolog", "-u", "locale", cwd=editing)
    assets = origins / "runtime" / "locale"
    for language in ("tr", "en"):
        logo = Path("locale") / language / "ui" / "logo.tga"
        shutil.copyfile(assets / logo, editing / "locale" / logo)
    for name in ("locale.index", "locale.data"):
        (editing / name).unlink()
    run(packer, "--nolog", "-p", "locale", cwd=editing)
    index = editing / "locale.index"
    data = editing / "locale.data"
    if not candidate_pack:
        index = here / "locale-origins.index"
        verify(index, lock["locale_logo_index_sha256"])
        verify(data, lock["locale_logo_data_sha256"])
    shutil.copyfile(index, destination / "locale.index")
    shutil.copyfile(data, destination / "locale.data")


def build_packs(stage, output, base_pack, candidate_pack):
    destination = output / "pack"
    destination.mkdir()
    for name, expected in sorted(lock["base_pack_sha256"].items()):
        input_file = base_pack / name
        verify(input_file, expected)
        shutil.copyfile(input_file, destination / name)
    editing = stage / "editing"
    editing.mkdir()
    tools = stage / "tools"
    shutil.copyfile(tools / "PackMakerLite.json", editing / "PackMakerLite.json")
    roots = ("root.index", "root.data")
    for name in roots:
        shutil.copyfile(destination / name, editing / name)
    packer = tools / "PackMakerLite.exe"
    run(packer, "--nolog", "-u", "root", cwd=editing)
    runpy.run_path(str(origins / "quest-tracking/patch-quest-tracking.py"))["update_v84"](editing / "root")
    # Preserve the line endings of the two quest scripts in the verified v86 archive.
    for name in ("questtracking.py", "questnavigation.py"):
        script = editing / "root" / name
        source = script.read_bytes().replace(b"\r\n", b"\n")
        script.write_bytes(source.replace(b"\n", b"\r\n"))
    for name in roots:
        (editing / name).unlink()
    run(packer, "--nolog", "-p", "root", cwd=editing)
    index = editing / "root.index"
    data = editing / "root.data"
    if not candidate_pack:
        # PackMakerLite emits different index bytes for identical pack data.
        # Keep the verified encrypted index paired with its exact data file.
        index = tools / "golden-age-root.index"
        verify(index, lock["root_index_sha256"])
        verify(data, lock["root_data_sha256"])
    shutil.copyfile(index, destination / "root.index")
    shutil.copyfile(data, destination / data.name)
    build_locale_logo_pack(editing, destination, packer, candidate_pack)


def main():
    parser = ArgumentParser(description="Build Golden Age Win32 and packs in a fresh directory")
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--base-pack", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--vs", type=Path)
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=4, metavar="1-8")
    parser.add_argument("--candidate-pack", action="store_true",
                        help="Generate new indices for testing intentional root or locale pack changes")
    args = parser.parse_args()
    studio = visual_studio(args.vs)
    compiler = studio / "VC/Tools/MSVC" / lock["msvc"] / "bin/Hostx64/x86"
    for name, expected in lock["compiler_sha256"].items():
        verify(compiler / name, expected)
    verify(args.inputs, lock["inputs_sha256"])
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError(f"Output directory must be empty: {output}")
    with tempfile.TemporaryDirectory(prefix="build-", dir=output) as temporary:
        stage = Path(temporary)
        with ZipFile(args.inputs) as archive:
            archive.extractall(stage)
        build_native(stage, output, studio, args.jobs)
        build_packs(stage, output, args.base_pack.resolve(), args.candidate_pack)
    receipt = {
        "source_commit": subprocess.check_output(["git", "-C", str(origins), "rev-parse", "HEAD"], text=True).strip(),
        "inputs_sha256": lock["inputs_sha256"],
        "msvc": lock["msvc"],
        "sdk": lock["sdk"],
        "candidate_pack": args.candidate_pack,
        "artifacts": {path.relative_to(output).as_posix(): digest(path)
                      for path in [output / "Metin2_Release.exe", *sorted((output / "pack").iterdir())]},
    }
    (output / "build-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Golden Age build completed: {output}", flush=True)


if __name__ == "__main__":
    main()
