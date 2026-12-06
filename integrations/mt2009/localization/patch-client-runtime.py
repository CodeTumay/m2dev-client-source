from pathlib import Path
import re

base = Path(r"D:\CodexBuild\mt2009-aervyron")
root = base / "localize/root"
native = base / "mt2009 - FULL SOURCE/Source/Source Client/UserInterface"


def edit(path, transform):
    original = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    body = original.replace(b"\r\n", b"\n")
    updated = transform(body)
    if updated != body:
        path.write_bytes(updated.replace(b"\n", newline))


def replace_once(body, old, new):
    if new in body:
        return body
    if body.count(old) != 1:
        raise ValueError(f"Missing or ambiguous target: {old[:70]}")
    return body.replace(old, new)


def tooltip(body):
    body = re.sub(rb'(?m)^\t\t(?:self\.auxiliaryDict = ""|#self\.auxiliaryDict = .*?)\n', b"", body)
    body = re.sub(rb'(?m)^\t\t\tself\.AppendTextLine\("Auxs: "\)\n\t\t\tfor _, val in self\.auxiliaryDict\.items\(\):\n\t\t\t\tself\.AppendTextLine\([^\n]+\)\n', b"", body)
    if b"auxiliaryDict" in body:
        raise ValueError("Unexpected auxiliary tooltip implementation")
    body = replace_once(body, b'"VNUM: {}".format(itemVnum)', b'localeInfo.AERVYRON_TOOLTIP_VNUM % itemVnum')
    body = replace_once(body, b'"TYPE: {} SUBTYPE {}".format(itemType, itemSubType)',
                        b'localeInfo.AERVYRON_TOOLTIP_TYPE % (itemType, itemSubType)')
    body = replace_once(body, b'"SOCKET: {}".format(\',\'.join([str(i) for i in metinSlot]))',
                        b'localeInfo.AERVYRON_TOOLTIP_SOCKET % \', \'.join(str(value) for value in metinSlot)')
    body = replace_once(body, b'Emoji("icon\\shortcut\\shift.tga"), Emoji("icon\\shortcut\\mleft.tga")',
                        b'Emoji(r"icon\\shortcut\\shift.tga"), Emoji(r"icon\\shortcut\\mleft.tga")')
    old = b"""\tdef SetInventoryItem(self, slotIndex, window_type = player.INVENTORY):
\t\titemVnum = player.GetItemIndex(window_type, slotIndex)
\t\tif 0 == itemVnum:
\t\t\treturn
"""
    new = old.replace(b"\t\t\treturn\n", b"\t\t\tself.HideToolTip()\n\t\t\treturn False\n")
    body = replace_once(body, old, new)
    return replace_once(
        body, b"\t\tself.AddItemData(itemVnum, metinSlot, attrSlot, 0, 0, window_type, slotIndex)\n\n\tdef SetMyShopItem",
        b"\t\tself.AddItemData(itemVnum, metinSlot, attrSlot, 0, 0, window_type, slotIndex)\n\t\treturn True\n\n\tdef SetMyShopItem",
    )


def inventory(body):
    return replace_once(
        body, b"\t\tif None != self.tooltipItem:\n\t\t\tself.tooltipItem.SetInventoryItem(slotIndex)",
        b"\t\tif self.tooltipItem is not None and self.tooltipItem.SetInventoryItem(slotIndex):",
    )


def game(body):
    return replace_once(
        body, b"localeInfo.GAME_PICK_MONEY % localeInfo.MoneyFormat(money)",
        b"localeInfo.GAME_PICK_MONEY % localeInfo.NumberToMoneyString(money)",
    )


def music(body):
    body = replace_once(body, b'METIN2THEMA = "M2BG.mp3"',
                        b'import os\n\nMETIN2THEMA = "enter_the_east.mp3"')
    return replace_once(
        body,
        b'\ttry:\n\t\tlastPlayFile=old_open("BGM/lastplay.inf", "r")\n\texcept IOError:\n\t\treturn\n\n\tfieldMusic=lastPlayFile.read()',
        b'\ttry:\n\t\twith old_open("BGM/lastplay.inf", "r") as lastPlayFile:\n\t\t\tprevious = lastPlayFile.read().strip()\n\texcept IOError:\n\t\treturn\n\n\tif previous and os.path.basename(previous) == previous and os.path.isfile(os.path.join("BGM", previous)):\n\t\tfieldMusic = previous',
    )


def mitigations(body):
    marker = b"int APIENTRY WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow)\n{"
    function = b"""static void EnableClientMitigations()
{
    HMODULE kernel = GetModuleHandleW(L"kernel32.dll");
    if (!kernel)
        return;

    using SetDllSearchPolicy = BOOL (WINAPI*)(DWORD);
    const auto setDllSearchPolicy = reinterpret_cast<SetDllSearchPolicy>(
        GetProcAddress(kernel, "SetDefaultDllDirectories"));
    if (setDllSearchPolicy)
        setDllSearchPolicy(LOAD_LIBRARY_SEARCH_APPLICATION_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);

    using SetMitigation = BOOL (WINAPI*)(PROCESS_MITIGATION_POLICY, PVOID, SIZE_T);
    const auto setMitigation = reinterpret_cast<SetMitigation>(
        GetProcAddress(kernel, "SetProcessMitigationPolicy"));
    if (!setMitigation)
        return;

    PROCESS_MITIGATION_IMAGE_LOAD_POLICY image = {};
    image.NoRemoteImages = 1;
    image.NoLowMandatoryLabelImages = 1;
    image.PreferSystem32Images = 1;
    setMitigation(ProcessImageLoadPolicy, &image, sizeof(image));

    PROCESS_MITIGATION_EXTENSION_POINT_DISABLE_POLICY extensions = {};
    extensions.DisableExtensionPoints = 1;
    setMitigation(ProcessExtensionPointDisablePolicy, &extensions, sizeof(extensions));

    PROCESS_MITIGATION_DYNAMIC_CODE_POLICY code = {};
    code.ProhibitDynamicCode = 1;
    setMitigation(ProcessDynamicCodePolicy, &code, sizeof(code));
}

"""
    return replace_once(body, marker, function + marker + b"\n    EnableClientMitigations();")


def project(body):
    start = body.index(b"""<ItemDefinitionGroup Condition="'$(Configuration)|$(Platform)'=='Release|Win32'">""")
    end = body.index(b"</ItemDefinitionGroup>", start)
    release = body[start:end]
    release = replace_once(release, b"<ClCompile>", b"<ClCompile>\n      <ControlFlowGuard>Guard</ControlFlowGuard>\n      <BufferSecurityCheck>true</BufferSecurityCheck>")
    release = replace_once(release, b"<Link>", b"<Link>\n      <RandomizedBaseAddress>true</RandomizedBaseAddress>\n      <DataExecutionPrevention>true</DataExecutionPrevention>")
    release = replace_once(release, b"<AdditionalOptions>/ignore:4099 %(AdditionalOptions)</AdditionalOptions>",
                           b"<AdditionalOptions>/ignore:4099 /GUARD:CF %(AdditionalOptions)</AdditionalOptions>")
    return body[:start] + release + body[end:]


edit(root / "uitooltip.py", tooltip)
edit(root / "uiinventory.py", inventory)
edit(root / "game.py", game)
edit(root / "musicinfo.py", music)
edit(native / "UserInterface.cpp", mitigations)
edit(native / "UserInterface.vcxproj", project)

from runpy import run_path

run_path(str(Path(__file__).resolve().parents[1] / "patch-yang-limit.py"))["apply"](root)
