import app
import pack


_catalogs = {}
_extra_titles = {
    "tr": {72350: "Oto Av Paketi (7 G\xfcn)"},
    "en": {72350: "Auto Hunt Pack (7 Days)"},
}


def _load(path, language):
    exact = _extra_titles.get(language, {}).copy()
    ranges = {}
    filename = path + "/item_names.txt"
    if pack.Exist(filename):
        for line in pack.Get(filename).splitlines():
            fields = line.split("\t", 1)
            if len(fields) != 2:
                continue
            key, name = (field.strip() for field in fields)
            bounds = key.split("~")
            if not name or not all(bound.isdigit() for bound in bounds):
                continue
            if len(bounds) == 1:
                exact[int(bounds[0])] = name
            elif len(bounds) == 2:
                lower, upper = map(int, bounds)
                for vnum in xrange(lower, upper + 1):
                    ranges.setdefault(vnum, name)
    ranges.update(exact)
    return ranges


def GetTitle(vnum):
    path = app.GetLocalePath().replace("\\", "/").lower().rstrip("/")
    if path not in _catalogs:
        _catalogs[path] = _load(path, path.rsplit("/", 1)[-1])
    return _catalogs[path].get(vnum)


def UnknownTitle(vnum):
    if app.GetLocalePath().lower().rstrip("/\\").endswith("/tr"):
        return "E\xfeya #%d" % vnum
    return "Item #%d" % vnum
