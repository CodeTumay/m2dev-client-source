from pathlib import Path
import re
import sys


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one source block for {old[:65]}')
    return text.replace(old,new,1)


def effect_ids(text):
    marker=re.search(r'^([ \t]*)EFFECT_NUM(,?[ \t]*$)',text,re.M)
    if not marker:
        raise ValueError('Final effect ID is missing')
    new_ids=''.join(f'{marker[1]}EFFECT_YARI_INSAN_REFINED{grade},\n' for grade in (7,8,9))
    return text[:marker.start()]+new_ids+text[marker.start():]


def choose_effect(text):
    start=text.index('UINT CInstanceBase::__GetRefinedEffect(CItemData* pItem)')
    end=text.index('\tcase ITEM_ARMOR:',start)
    block=text[start:end]
    old='\t\t__ClearWeaponRefineEffect();\n\t\tif (refine < 7)'
    new='''\t\t__ClearWeaponRefineEffect();
\t\tif (m_awPart[CRaceData::EQUIP_PART_WEAPON] >= 3157 && m_awPart[CRaceData::EQUIP_PART_WEAPON] <= 3159)
\t\t{
\t\t\tconst DWORD weapon = m_awPart[CRaceData::EQUIP_PART_WEAPON];
\t\t\tm_swordRefineEffectRight = __AttachEffect(EFFECT_YARI_INSAN_REFINED7 + (weapon - 3157));
\t\t\treturn 0;
\t\t}
\t\tif (refine < 7)'''
    return text[:start]+once(block,old,new)+text[end:]


def effect_resources(text):
    anchor='        {pkBase.EFFECT_REFINED + pkBase.EFFECT_SWORD_REFINED7, "PART_WEAPON", "D:/ymir work/pc/common/effect/sword/sword_7.mse"},'
    new=''.join(f'        {{pkBase.EFFECT_YARI_INSAN_REFINED{grade}, "PART_WEAPON", "d:/ymir work/pc/common/effect/sword/origins_yari_insan_{grade}.mse"}},\n' for grade in (7,8,9))
    return once(text,anchor,new+'\n'+anchor)


CHANGES={
    'UserInterface/InstanceBase.h':effect_ids,
    'UserInterface/InstanceBase.cpp':choose_effect,
    'UserInterface/PythonPlayerSettingsModule.cpp':effect_resources,
}


def apply(source):
    patched={}
    for relative,transform in CHANGES.items():
        path=source/relative
        raw=path.read_bytes()
        text=transform(raw.decode('latin1').replace('\r\n','\n'))
        if b'\r\n' in raw:
            text=text.replace('\n','\r\n')
        patched[path]=text.encode('latin1')
    for path,content in patched.items():
        path.write_bytes(content)


if __name__=='__main__':
    apply(Path(sys.argv[1]))
