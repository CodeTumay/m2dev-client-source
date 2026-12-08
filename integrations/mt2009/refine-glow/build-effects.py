from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

PACK='origins_yari_insan'
SWORD_FOLDER=Path('ymir work/pc/common/effect/sword')


def sword_effect(original):
    # The length from the attachment bone is larger than the mesh's span.
    # Use the visible tip measured with the equipped model in the preview.
    native=re.search(r'(?ms)^Group Particle[ \t]*\n\{\n.*?^\}',original)
    if not native:
        raise ValueError('Missing original blade emitter')
    group=native[0]
    motion=[(0.0,12.0),(0.37,138.0),(0.73,260.0),(0.94,325.0),(0.99,334.0)]
    points='\n'.join(f'        {time:.6f} "MOVING_TYPE_DIRECT" 0.000000 0.000000 {position:.6f}' for time,position in motion)
    group,count=re.subn(r'(?ms)(List TimeEventPosition[ \t]*\n[ \t]*\{\n).*?(\n[ \t]*\})',lambda match:match[1]+points+match[2],group,count=1)
    if count!=1:
        raise ValueError('Missing original motion track')
    for field,value in (('EmitterShape','0'),('AttachEnable','1'),('MaxEmissionCount','20')):
        group,count=re.subn(r'(?m)^([ \t]*'+field+r'[ \t]+)\d+',lambda match:match[1]+value,group,count=1)
        if count!=1:
            raise ValueError(f'Missing emitter setting {field}')
    group=re.sub(r'(?ms)(List TimeEventEmissionCountPerSecond\s*\{\s*0\.000000\s*)[\d.]+',r'\g<1>42.000000',group,count=1)
    group=re.sub(r'(?ms)(List TimeEventLifeTime\s*\{\s*0\.000000\s*)[\d.]+',r'\g<1>0.280000',group,count=1)
    return original[:native.start()]+group+original[native.end():]


def build(stage,current_pack,tool,config):
    output=stage/PACK/SWORD_FOLDER
    output.mkdir(parents=True,exist_ok=True)
    stock=stage/'pc_1/pc_1'/SWORD_FOLDER
    for grade in (7,8,9):
        original=(stock/f'sword_{grade}.mse').read_text(encoding='ascii')
        effect=sword_effect(original)
        assert '334.000000' in effect
        (output/f'origins_yari_insan_{grade}.mse').write_text(effect,encoding='ascii',newline='\r\n')
    shutil.copyfile(config,stage/'PackMakerLite.json')
    subprocess.run([str(tool),'--nolog','--parallel','-p',PACK],cwd=stage,check=True)
    check=Path(tempfile.mkdtemp(prefix='yari-insan-roundtrip-',dir=stage))
    for name in (PACK+'.index',PACK+'.data','PackMakerLite.json'):
        shutil.copyfile(stage/name,check/name)
    subprocess.run([str(tool),'--nolog','--parallel','-u',PACK],cwd=check,check=True)
    expected={file.relative_to(stage):file.read_bytes() for file in output.glob('*.mse')}
    actual={file.relative_to(check):file.read_bytes() for file in (check/PACK).rglob('*') if file.is_file()}
    assert len(expected)==3 and expected==actual
    index=(current_pack/'Index').read_bytes()
    assert index.startswith(b'PACK\r\n') and b'origins_glow' not in index and PACK.encode() not in index
    (stage/'Index').write_bytes(index.rstrip(b'\r\n')+b'\r\n*\r\n'+PACK.encode()+b'\r\n')
    print('Verified exactly three Yari Insan effect assets and the additive pack index.',flush=True)


if __name__=='__main__':
    if len(sys.argv)==5:
        build(*map(Path,sys.argv[1:]))
    else:
        root=Path(r'D:\CodexBuild\mt2009-aervyron')
        build(Path(__file__).resolve().parent/'mt2009-glow',root/'Aervyron-Mt2009/pack',Path(r'D:\CodexBuild\marty58-client\sources\source-client\Srcs\Tools\PackMakerLite\PackMakerLite.exe'),root/'localize/PackMakerLite.json')
