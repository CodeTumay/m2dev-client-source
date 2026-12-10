from pathlib import Path


def apply(root):
    module = root / "UserInterface/PythonApplicationModule.cpp"
    data = module.read_bytes()
    nl = b"\r\n" if b"\r\n" in data else b"\n"
    fragment = Path(__file__).with_name("saved-account-protection.cpp").read_bytes().replace(b"\r\n", b"\n")
    start = b"void initapp()" + nl
    table = nl.join((b"\tstatic PyMethodDef s_methods[] =", b"\t{", b""))
    assert data.count(start) == data.count(table) == 1
    methods = b"".join(
        b'\t\t{"' + name + b'", app' + name + b', METH_VARARGS},' + nl
        for name in (b"ProtectSavedAccount", b"UnprotectSavedAccount", b"CommitSavedAccountCache")
    )
    module.write_bytes(data.replace(start, fragment.replace(b"\n", nl) + nl + start).replace(table, table + methods))
