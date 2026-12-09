from pathlib import Path
import sys


def apply(source):
    project=Path(source)/'UserInterface/UserInterface.vcxproj'
    raw=project.read_bytes()
    original=b'<AdditionalDependencies>legacy_stdio_definitions.lib;'
    win32=original+b'$(WebView2SdkDirectory)\\x86\\WebView2LoaderStatic.lib;version.lib;'
    if raw.count(win32)==3:
        return
    if raw.count(original)!=3 or win32 in raw:
        raise ValueError(f'Unexpected linker configuration in {project}')
    project.write_bytes(raw.replace(original,win32))


if __name__=='__main__':
    apply(sys.argv[1])
