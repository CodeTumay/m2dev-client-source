from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def foot_effect(asset):
    groups=list(re.finditer(r'^Group Particle\s*\n\{\n[\s\S]*?^\}',asset,re.M))
    if not groups:
        raise ValueError('Missing armor particles')
    group=next((m[0] for m in groups if '40.000000 40.000000 110.000000' in m[0]),None)
    if not group:
        raise ValueError('Missing attached armor sparkle emitter')
    group=emitter_path(group,[(0.0,18.0),(0.50,7.0),(0.90,0.0)])
    group=re.sub(r'(?m)^(\s*MaxEmissionCount\s*)\d+',r'\g<1>6',group,count=1)
    group=re.sub(r'(?m)^(\s*EmittingSize\s*)[\d. ]+$',r'\g<1>22.000000 20.000000 20.000000',group,count=1)
    group=re.sub(r'(?m)^(\s*EmitterEmitFromEdgeFlag\s*)1',r'\g<1>0',group,count=1)
    group=re.sub(r'(?ms)(List TimeEventEmissionCountPerSecond\s*\{\s*0\.000000\s*)[\d.]+',r'\g<1>8.000000',group,count=1)
    group=re.sub(r'(?ms)(List TimeEventSize[XY]\s*\{\s*0\.000000\s*)[\d.]+',r'\g<1>44.000000',group)
    assert re.search(r'AttachEnable\s+1',group)
    return 'BoundingSphereRadius   38.000000\nBoundingSpherePosition 0.000000 0.000000 0.000000\n\n'+group+'\n'


def emitter_path(group, samples):
    points='\n'.join(f'        {time:.6f} "MOVING_TYPE_DIRECT" 0.000000 0.000000 {position:.6f}' for time,position in samples)
    updated,count=re.subn(r'(?ms)(List TimeEventPosition[ \t]*\n[ \t]*\{\n).*?(\n[ \t]*\})',lambda match:match[1]+points+match[2],group,count=1)
    if count!=1:
        raise ValueError('Missing emitter motion track')
    return updated


def long_blade_effect(asset):
    # Retain the original sprite, thickness and color curves. The whole emitter
    # moves from the hilt to the tip and repeats at its original cycle length.
    native=re.search(r'(?ms)^Group Particle[ \t]*\n\{\n.*?^\}',asset)
    if not native:
        raise ValueError('Missing original blade emitter')
    group=emitter_path(native[0],[(0.0,9.0),(0.44,69.0),(0.93,121.0),(0.99,125.0)])
    group=re.sub(r'(?m)^(\s*EmitterShape\s*)\d+',r'\g<1>0',group,count=1)
    group=re.sub(r'(?m)^(\s*AttachEnable\s*)0',r'\g<1>1',group,count=1)
    group=re.sub(r'(?m)^(\s*MaxEmissionCount\s*)\d+',r'\g<1>20',group,count=1)
    group=re.sub(r'(?ms)(List TimeEventEmissionCountPerSecond\s*\{\s*0\.000000\s*)[\d.]+',r'\g<1>42.000000',group,count=1)
    group=re.sub(r'(?ms)(List TimeEventLifeTime\s*\{\s*0\.000000\s*)[\d.]+',r'\g<1>0.310000',group,count=1)
    return asset[:native.start()]+group+asset[native.end():]


def build(stage, current_pack, tool, config):
    target=stage/'origins_glow/ymir work/pc/common/effect/armor'
    target.mkdir(parents=True,exist_ok=True)
    blade=target.parent/'sword'
    blade.mkdir(exist_ok=True)
    armor=stage/'pc_1/pc_1/ymir work/pc/common/effect/armor'
    for grade in (7,8,9):
        text=foot_effect((armor/f'armor_{grade}.mse').read_text(encoding='ascii'))
        for texture in re.findall(r'(?ms)List TextureFiles\s*\{\s*"([^"]+)"',text):
            assert (armor/texture).exists(),texture
        (target/f'origins_foot_{grade}.mse').write_text(text,encoding='ascii',newline='\r\n')
        original=(armor.parent/'sword'/f'sword_{grade}.mse').read_text(encoding='ascii')
        long_effect=long_blade_effect(original)
        assert '125.000000' in long_effect and '91.000000' not in long_effect
        (blade/f'origins_long_blade_{grade}.mse').write_text(long_effect,encoding='ascii',newline='\r\n')
    shutil.copyfile(config,stage/'PackMakerLite.json')
    subprocess.run([str(tool),'--nolog','--parallel','-p','origins_glow'],cwd=stage,check=True)
    proof=Path(tempfile.mkdtemp(prefix='effect-pack-roundtrip-',dir=stage))
    for file in ('origins_glow.index','origins_glow.data','PackMakerLite.json'):
        shutil.copyfile(stage/file,proof/file)
    subprocess.run([str(tool),'--nolog','--parallel','-u','origins_glow'],cwd=proof,check=True)
    for file in target.parent.rglob('origins_*.mse'):
        assert (proof/file.relative_to(stage)).read_bytes()==file.read_bytes()
    raw=(current_pack/'Index').read_bytes()
    assert raw.startswith(b'PACK\r\n') and b'origins_glow' not in raw
    (stage/'Index').write_bytes(raw.rstrip(b'\r\n')+b'\r\n*\r\norigins_glow\r\n')
    print('Verified six equipment effects and the additive pack index.',flush=True)


if __name__=='__main__':
    if len(sys.argv)==5:
        build(*map(Path,sys.argv[1:]))
    else:
        root=Path(r'D:\CodexBuild\mt2009-aervyron')
        build(Path(__file__).resolve().parent/'mt2009-glow',root/'Aervyron-Mt2009/pack',Path(r'D:\CodexBuild\marty58-client\sources\source-client\Srcs\Tools\PackMakerLite\PackMakerLite.exe'),root/'localize/PackMakerLite.json')
