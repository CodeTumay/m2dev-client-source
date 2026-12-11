"""Localize the native MT2009 configuration tool without replacing its controls."""
import ctypes as c
import hashlib
from pathlib import Path
import re
import struct as s
import sys

base, out = map(Path, sys.argv[1:3])
data = base.read_bytes()
assert hashlib.sha256(data).hexdigest() == "c6a01520f80db8b2e3477841cc014f0f38fe4bc3f4238974b68a50ff92025d4d"
out.mkdir(parents=True, exist_ok=True)
api = c.WinDLL("kernel32", use_last_error=True)
ptr, word, dword = c.c_void_p, c.c_uint16, c.c_uint32
callback_type = c.WINFUNCTYPE(c.c_int, ptr, ptr, ptr, word, ptr)


def bind(name, result, *args):
    func = getattr(api, name)
    func.restype, func.argtypes = result, args
    return func


load = bind("LoadLibraryExW", ptr, c.c_wchar_p, ptr, dword)
find = bind("FindResourceExW", ptr, ptr, ptr, ptr, word)
load_resource = bind("LoadResource", ptr, ptr, ptr)
lock = bind("LockResource", ptr, ptr)
size = bind("SizeofResource", dword, ptr, ptr)
enumerate_languages = bind("EnumResourceLanguagesW", c.c_int, ptr, ptr, ptr, callback_type, ptr)
free = bind("FreeLibrary", c.c_int, ptr)
begin = bind("BeginUpdateResourceW", ptr, c.c_wchar_p, c.c_int)
update = bind("UpdateResourceW", c.c_int, ptr, ptr, ptr, word, ptr, dword)
end = bind("EndUpdateResourceW", c.c_int, ptr, c.c_int)


def checked(value):
    if not value:
        raise c.WinError(c.get_last_error())
    return value


def read_dialog(path):
    module = checked(load(str(path.resolve()), None, 2))
    languages = []
    collect = callback_type(lambda _a, _b, _c, language, _d: languages.append(language) or 1)
    try:
        checked(enumerate_languages(module, 5, 102, collect, None))
        dialogs = {}
        for language in languages:
            resource = checked(find(module, 5, 102, language))
            dialogs[language] = c.string_at(checked(lock(checked(load_resource(module, resource)))), size(module, resource))
        return dialogs
    finally:
        free(module)


def wide(text):
    return text.encode("utf-16le") + b"\0\0"


def field(raw, start):
    first, = s.unpack_from("<H", raw, start)
    if first in (0, 65535):
        return start + (2 if first == 0 else 4)
    end = start
    while raw[end:end+2] != b"\0\0":
        end += 2
    return end + 2


captions = {
    "Ayarlar": {"OK": "Tamam", "CANCEL": "İptal", "Display": "Görüntü",
               "Resolution": "Çözünürlük", "Frequency": "Frekans (Hz)", "Sound": "Ses",
               "BGM": "Müzik", "SFX": "Efekt", "Gamma": "Parlaklık", "FOG": "Sis",
               "GFX": "Grafik", "Window Mode": "Pencere modu", "Window mode": "Pencere",
               "Fullscreen Mode": "Tam ekran", "Fullscreen Windowed Mode": "Kenarlıksız tam ekran",
               "TNL": "Arazi işleme", "Shadow": "Gölge", "Antialiasing": "Kenar yumuşatma",
               "IME Mode": "Giriş yöntemi (IME)", "GAME IME": "Oyun IME",
               "External IME": "Windows IME", "Use Software cursor": "Yazılım imlecini kullan"},
    "Settings": {"CANCEL": "Cancel", "BGM": "Music", "SFX": "Effects", "FOG": "Fog",
                 "GFX": "Graphics", "TNL": "Terrain rendering", "GAME IME": "Game IME",
                 "Use Software cursor": "Use software cursor", "Fullscreen Windowed Mode": "Borderless fullscreen"},
}


def translate_dialog(raw, title, labels):
    header = "<HHIIIHhhhh"
    fields = list(s.unpack_from(header, raw))
    assert fields[:2] == [1, 65535]
    pos = s.calcsize(header)
    caption = field(raw, field(raw, pos))
    font = field(raw, caption)
    assert raw[caption:font] == wide("CONFIG")
    assert fields[4] & 0x40
    first_item = field(raw, font+6)
    fields[5] += 1
    result = bytearray(s.pack(header, *fields) + raw[pos:caption] + wide(title) + raw[font:first_item])
    item_header = "<IIIhhhhI"
    pos = first_item
    for _ in range(fields[5]-1):
        pos = (pos+3)&~3
        item = list(s.unpack_from(item_header, raw, pos))
        class_at = pos + s.calcsize(item_header)
        caption_at = field(raw, class_at)
        caption_end = field(raw, caption_at)
        count, = s.unpack_from("<H", raw, caption_end)
        item_end = caption_end+2+count
        original = raw[caption_at:caption_end]
        changed = next((wide(new) for old,new in labels.items() if original==wide(old)), original)
        if item[-1] in (1016, 1017):
            item[5] = 23
        if item[-1] == 1011:
            item[5] = 112
        if original == wide("Antialiasing"):
            item[5] = 58
        result.extend(b"\0"*((-len(result))%4))
        result.extend(s.pack(item_header,*item) + raw[class_at:caption_at] + changed + raw[caption_end:item_end])
        pos = item_end
    result.extend(b"\0"*((-len(result))%4))
    language_label = "Oyun dili" if title == "Ayarlar" else "Game language"
    result.extend(s.pack(item_header, 0, 0, 0x50000000, 17, 162, 49, 9, 1041) +
                  s.pack("<HH",65535,130)+wide(language_label)+b"\0\0")
    return bytes(result)


choices = {
    0x1E2644: ("Near", "Yakın", "Near"), 0x1E2688: ("Mid", "Orta", "Medium"),
    0x1E26B4: ("Far", "Uzak", "Far"), 0x1E26E0: ("Auto", "Otomatik", "Auto"),
    0x1E276C: ("Brak", "Kapalı", "Off"), 0x1E27A0: ("Teren", "Zemin", "Terrain"),
    0x1E27D8: ("Teren i gracz", "Zemin ve oyuncu", "Terrain and player"),
    0x1E2830: ("Teren, gracz i NPC", "Tüm karakterler", "All characters"),
    0x1E289C: ("Niskie", "Düşük", "Low"), 0x1E28E0: ("Srednie", "Orta", "Medium"),
    0x1E292C: ("Wysokie", "Yüksek", "High"), 0x1E2974: ("Ultra", "Çok yüksek", "Ultra"),
    0x1E2A3C: ("Polski", "Türkçe", "Turkish"), 0x1E2A78: ("English", "İngilizce", "English"),
}


def translate_choices(language):
    result = bytearray(data)
    pe, = s.unpack_from("<I",data,0x3c)
    optional = pe+24
    image_base, = s.unpack_from("<I",data,optional+28)
    table = optional+s.unpack_from("<H",data,pe+20)[0]
    sections = {}
    for slot in range(s.unpack_from("<H",data,pe+6)[0]):
        head = table+slot*40
        sections[data[head:head+8].rstrip(b"\0")] = (head,*s.unpack_from("<IIII",data,head+8))
    text = sections[b".text"]
    head, virtual_size, rva, raw_size, offset = sections[b".rdata"]
    cursor = offset+virtual_size
    limit = offset+raw_size
    assert cursor%2==0 and not any(data[cursor:limit])
    relocated = {}
    for address,(original,tr,en) in choices.items():
        assert data[address:address+len(wide(original))] == wide(original)
        translated = tr if language=="tr" else en
        if translated == original:
            continue
        old = wide(original)
        new = wide(translated)
        old_pointer = s.pack("<I",image_base+rva+address-offset)
        start = text[4]
        end_text = start+text[1]
        references = [match.start() for match in re.finditer(re.escape(old_pointer),data) if start<=match.start()<end_text]
        assert len(references) in (1,2), (original,references)
        for ref in references:
            assert data[ref-1] == 0x68
            length_at = ref-12 if ref==0x15AD8 else ref-5
            assert data[length_at-1:length_at+1] == bytes([0x6a,len(original)])
            result[length_at] = len(translated)
        if len(new)<=len(old):
            result[address:address+len(old)] = new.ljust(len(old),b"\0")
            continue
        if new not in relocated:
            assert cursor+len(new)<=limit
            relocated[new] = cursor
            result[cursor:cursor+len(new)] = new
            cursor += len(new)
        pointer = s.pack("<I",image_base+rva+relocated[new]-offset)
        for ref in references:
            result[ref:ref+4] = pointer
    assert data[0x6302:0x630b] == bytes.fromhex("6a 00 6a 00 68 4e 01 00 00")
    assert data[0x4b11:0x4b1b] == bytes.fromhex("6a 01 eb 02 6a 00 68 4e 01 00")
    for selection in (0x6305,0x4b12,0x4b16):
        result[selection] = int(language=="en")
    assert data[0x1e2624:0x1e2628] == b"pl\0\0"
    result[0x1e2624:0x1e2626] = b"tr"
    s.pack_into("<I",result,head+8,cursor-offset)
    return result


original_dialogs = read_dialog(base)
for language, title in (("tr","Ayarlar"),("en","Settings")):
    path = out / ("config-"+language+".exe")
    path.write_bytes(translate_choices(language))
    dialogs = {lang: translate_dialog(raw,title,captions[title]) for lang,raw in original_dialogs.items()}
    handle = checked(begin(str(path.resolve()),False))
    try:
        for lang,dialog in dialogs.items():
            checked(update(handle,5,102,lang,c.create_string_buffer(dialog),len(dialog)))
    except BaseException:
        end(handle,True)
        raise
    checked(end(handle,False))
    assert read_dialog(path)==dialogs
    payload = path.read_bytes()
    print(path.name,len(payload),hashlib.sha256(payload).hexdigest())
