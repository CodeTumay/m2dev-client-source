from pathlib import Path
import re
import sys


def replace_once(contents, old, new):
    if contents.count(old) != 1:
        raise ValueError(f'Expected one matching source block. Found {contents.count(old)} for {old[:85]}')
    return contents.replace(old, new, 1)


def update(file, transform):
    raw = file.read_bytes()
    source = raw.decode('latin1').replace('\r\n','\n')
    result = transform(source)
    if b'\r\n' in raw:
        result = result.replace('\n','\r\n')
    file.write_bytes(result.encode('latin1'))


def actor_header(source):
    source = replace_once(source, '\t\t\tD3DXMATRIX matTranslation;', '\t\t\tD3DXMATRIX matTranslation;\n\t\t\tfloat fLocalZScale = 1.0f;')
    old='DWORD AttachEffectByID(DWORD dwParentPartIndex, const char * c_pszBoneName, DWORD dwEffectID, const D3DXVECTOR3 * c_pv3Position = NULL);'
    return replace_once(source,old,'DWORD AttachEffectByID(DWORD dwParentPartIndex, const char * c_pszBoneName, DWORD dwEffectID, const D3DXVECTOR3 * c_pv3Position = NULL, float fLocalZScale = 1.0f);\n\t\tfloat GetWeaponRefineReachScale() const;')


def actor_attachment(source):
    old='DWORD CActorInstance::AttachEffectByID(DWORD dwParentPartIndex, const char * c_pszBoneName, DWORD dwEffectID, const D3DXVECTOR3 * c_pv3Position)\n{\n\tTAttachingEffect ae;'
    source=replace_once(source,old,old.replace('c_pv3Position)','c_pv3Position, float fLocalZScale)').replace('TAttachingEffect ae;','TAttachingEffect ae;\n\tae.fLocalZScale = fLocalZScale;'))
    old='\t\t\t\t\t\tmatTransform = *pBoneMat;\n\t\t\t\t\t\tmatTransform *= it->matTranslation;'
    new='''\t\t\t\t\t\tmatTransform = *pBoneMat;
\t\t\t\t\t\tif (it->fLocalZScale != 1.0f)
\t\t\t\t\t\t{
\t\t\t\t\t\t\tD3DXMATRIX localScale;
\t\t\t\t\t\t\tD3DXMatrixScaling(&localScale, 1.0f, 1.0f, it->fLocalZScale);
\t\t\t\t\t\t\tmatTransform = localScale * matTransform;
\t\t\t\t\t\t}
\t\t\t\t\t\tmatTransform *= it->matTranslation;'''
    return replace_once(source,old,new)


def actor_trace(source):
    old='void CActorInstance::__DestroyWeaponTrace()'
    new='''float CActorInstance::GetWeaponRefineReachScale() const
{
\t// The regular sword particles were authored for roughly 120 model units.
\t// Reuse the same model-space reach that positions the weapon trail.
\tfloat reach = 120.0f;
\tfor (const auto* trace : m_WeaponTraceVector)
\t\tif (trace->GetLength() > reach)
\t\t\treach = trace->GetLength();
\treturn (std::min)(3.0f, reach / 120.0f);
}

'''
    return replace_once(source,old,new+old)


def read_trace(source):
    source=replace_once(source,'\n{\n\tpInstance->Update();\n\tpInstance->DeformNoSkin();','\n{\n\tm_fLength = 0.0f;\n\tpInstance->Update();\n\tpInstance->DeformNoSkin();')
    return replace_once(source,'\tpInstance->GetBoneMatrix(dwModelIndex, 0, &pmat);','\tif (!pInstance->GetBoneMatrix(dwModelIndex, 0, &pmat) || !pmat)\n\t\treturn false;')


def instance_header(source):
    source=re.sub(r'(^[ \t]*)EFFECT_NUM(,?[ \t]*$)',r'\1EFFECT_BODY_FOOT_REFINED7,\n\1EFFECT_BODY_FOOT_REFINED8,\n\1EFFECT_BODY_FOOT_REFINED9,\n\1EFFECT_LONG_BLADE_REFINED7,\n\1EFFECT_LONG_BLADE_REFINED8,\n\1EFFECT_LONG_BLADE_REFINED9,\n\1EFFECT_NUM\2',source,count=1,flags=re.M)
    if source.count('EFFECT_BODY_FOOT_REFINED7,') != 1:
        raise ValueError('Missing final effect enum')
    source=replace_once(source,'__AttachEffect(UINT eEftType);','__AttachEffect(UINT eEftType, float fLocalZScale = 1.0f);')
    source=replace_once(source,'void\t__ClearArmorRefineEffect();','void\t__ClearArmorRefineEffect();\n\t\tvoid\t__AttachArmorFootEffects(DWORD refine);')
    return re.sub(r'(^[ \t]*DWORD[ \t]+m_armorRefineEffect;$)',r'\1\n\t\tDWORD m_armorFootEffect[2] = {};\n\t\tDWORD m_specialArmorEffect[2] = {};',source,count=1,flags=re.M)


def instance_effect(source):
    start=source.index('DWORD CInstanceBase::__AttachEffect(UINT eEftType)')
    end=source.index('\n}',start)+2
    function=source[start:end].replace('__AttachEffect(UINT eEftType)','__AttachEffect(UINT eEftType, float fLocalZScale)')
    # All four attachment branches keep their original bone and transform.
    function=function.replace('ms_adwCRCAffectEffect[eEftType]);','ms_adwCRCAffectEffect[eEftType], NULL, fLocalZScale);')
    if function.count('NULL, fLocalZScale')!=4:
        raise ValueError('Unexpected effect attachment implementation')
    return source[:start]+function+source[end:]


def instance_usage(source):
    # Track instance handles so changing or removing armor clears both its old
    # sparkles and the new effects attached to the foot bones.
    start=source.index('void CInstanceBase::__ClearArmorRefineEffect()')
    end=source.index('// #define ENABLE_SIMPLE_REFINED_EFFECT_CHECK',start)
    source=source[:start]+'''void CInstanceBase::__ClearArmorRefineEffect()
{
\tif (m_armorRefineEffect)
\t\t__DetachEffect(m_armorRefineEffect);
\tm_armorRefineEffect = 0;
\tfor (auto& effect : m_armorFootEffect)
\t{
\t\tif (effect)
\t\t\t__DetachEffect(effect);
\t\teffect = 0;
\t}
\tfor (auto& effect : m_specialArmorEffect)
\t{
\t\tif (effect)
\t\t\t__DetachEffect(effect);
\t\teffect = 0;
\t}
}

void CInstanceBase::__AttachArmorFootEffects(DWORD refine)
{
\tif (IsInvisibility())
\t\treturn;
\tconst auto effect = EFFECT_BODY_FOOT_REFINED7 + (std::min)(refine, 9UL) - 7;
\tconst char* const bones[] = { "Bip01 L Foot", "Bip01 R Foot" };
\tfor (int i = 0; i < 2; ++i)
\t{
\t\tint bone;
\t\tif (ms_adwCRCAffectEffect[effect] && m_GraphicThingInstance.FindBoneIndex(0, bones[i], &bone))
\t\t\tm_armorFootEffect[i] = m_GraphicThingInstance.AttachEffectByID(0, bones[i], ms_adwCRCAffectEffect[effect]);
\t}
}

'''+source[end:]
    anchor='\t\tif (m_swordRefineEffectRight)\n\t\t\tm_swordRefineEffectRight = __AttachEffect(m_swordRefineEffectRight);'
    source=replace_once(source,anchor,'''\t\tif (m_swordRefineEffectRight)
\t\t{
\t\t\tconst bool isBladeEffect = m_swordRefineEffectRight >= EFFECT_REFINED + EFFECT_SWORD_REFINED7
\t\t\t\t&& m_swordRefineEffectRight <= EFFECT_REFINED + EFFECT_SWORD_REFINED9;
\t\t\tfloat reachScale = isBladeEffect ? m_GraphicThingInstance.GetWeaponRefineReachScale() : 1.0f;
\t\t\tif (isBladeEffect && pItem->GetSubType() == WEAPON_TWO_HANDED)
\t\t\t\treachScale = (std::max)(reachScale, 1.25f);
\t\t\tif (isBladeEffect && reachScale >= 1.15f)
\t\t\t\tm_swordRefineEffectRight = EFFECT_LONG_BLADE_REFINED7 + (std::min)(refine, 9UL) - 7;
\t\t\tm_swordRefineEffectRight = __AttachEffect(m_swordRefineEffectRight, reachScale);
\t\t}''')
    source=replace_once(source,'\t\t\t\t__AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_SPECIAL);\n\t\t\t\t__AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_SPECIAL2);','\t\t\t\tm_specialArmorEffect[0] = __AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_SPECIAL);\n\t\t\t\tm_specialArmorEffect[1] = __AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_SPECIAL2);')
    source=replace_once(source,'\t\t\t\t__AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_SPECIAL3);','\t\t\t\tm_specialArmorEffect[0] = __AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_SPECIAL3);')
    old='''\t\tif (refine < 7)
\t\t\treturn 0;

\t\tif (pItem->GetSubType() == ARMOR_BODY)
\t\t{
\t\t\tm_armorRefineEffect = EFFECT_REFINED+EFFECT_BODYARMOR_REFINED7+refine-7;
\t\t\t__AttachEffect(m_armorRefineEffect);
\t\t}'''
    new='''\t\tif (pItem->GetSubType() == ARMOR_BODY)
\t\t{
\t\t\tif (refine >= 7)
\t\t\t\tm_armorRefineEffect = __AttachEffect(EFFECT_REFINED + EFFECT_BODYARMOR_REFINED7 + (std::min)(refine, 9UL) - 7);
\t\t\tif (m_armorRefineEffect || m_specialArmorEffect[0])
\t\t\t\t__AttachArmorFootEffects(refine >= 7 ? refine : 9);
\t\t}'''
    source=replace_once(source,old,new)
    old='\t\t\tm_armorRefineEffect = EFFECT_REFINED+EFFECT_BODYARMOR_REFINED9;\n\t\t\t__AttachEffect(m_armorRefineEffect);'
    return replace_once(source,old,'\t\t\tm_armorRefineEffect = __AttachEffect(EFFECT_REFINED+EFFECT_BODYARMOR_REFINED9);\n\t\t\tif (m_armorRefineEffect)\n\t\t\t\t__AttachArmorFootEffects(9);')


def registrations(source):
    assets=''.join(f'        {{pkBase.EFFECT_BODY_FOOT_REFINED{grade}, "", "d:/ymir work/pc/common/effect/armor/origins_foot_{grade}.mse"}},\n' for grade in (7,8,9))
    assets+=''.join(f'        {{pkBase.EFFECT_LONG_BLADE_REFINED{grade}, "PART_WEAPON", "d:/ymir work/pc/common/effect/sword/origins_long_blade_{grade}.mse"}},\n' for grade in (7,8,9))
    anchor='        {pkBase.EFFECT_REFINED + pkBase.EFFECT_BODYARMOR_SPECIAL, "Bip01", "D:/ymir work/pc/common/effect/armor/armor-4-2-1.mse"},'
    return replace_once(source,anchor,assets+'\n'+anchor)


CHANGES = {
    'GameLib/ActorInstance.h': actor_header,
    'GameLib/ActorInstanceAttach.cpp': actor_attachment,
    'GameLib/ActorInstanceWeaponTrace.cpp': actor_trace,
    'GameLib/WeaponTrace.cpp': read_trace,
    'GameLib/WeaponTrace.h': lambda text: replace_once(text,'SetLifeTime(float fLifeTime);','SetLifeTime(float fLifeTime);\n\t\tfloat GetLength() const { return m_fLength; }'),
    'UserInterface/InstanceBase.h': instance_header,
    'UserInterface/InstanceBase.cpp': instance_usage,
    'UserInterface/InstanceBaseEffect.cpp': instance_effect,
    'UserInterface/PythonPlayerSettingsModule.cpp': registrations,
}


def apply(source):
    for name,transform in CHANGES.items():
        update(source/name,transform)


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
