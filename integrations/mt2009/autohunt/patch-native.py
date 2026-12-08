from pathlib import Path
import sys


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one source anchor: {old[:100]}')
    return text.replace(old,new,1)


def header(source):
    source=replace(source,'\t\tvoid\tClear();','''\t\tvoid\tClear();
\t\tbool StartAutoHunt(unsigned int targets, unsigned int radius, unsigned int below, unsigned int above);
\t\tvoid ShowAutoHuntRange(unsigned int radius);
\t\tvoid RenderAutoHuntRange();
\t\tbool PickAutoHuntLoot(unsigned int mask);
\t\tvoid StopAutoHunt();
\t\tbool IsAutoHuntRunning() const { return m_autoHuntTargets != 0; }
\t\tbool HasAutoHuntTarget() const { return m_autoHuntTarget != 0; }''')
    source=replace(source,'void\t\t\t\t__Update_AutoAttack();','void\t\t\t\t__Update_AutoAttack();\n\t\tvoid UpdateAutoHunt();')
    return replace(source,'DWORD\t\t\t\t\tm_dwAutoAttackTargetVID;','''DWORD\t\t\t\t\tm_dwAutoAttackTargetVID;
\t\tunsigned int m_autoHuntTargets = 0;
\t\tfloat m_autoHuntRadius = 0.0f;
\t\tunsigned int m_autoHuntBelow = 999;
\t\tunsigned int m_autoHuntAbove = 999;
\t\tunsigned int m_autoHuntPreviewRadius = 0;
\t\tTPixelPosition m_autoHuntOrigin = {};
\t\tDWORD m_autoHuntTarget = 0;
\t\tDWORD m_autoHuntActor = 0;
\t\tDWORD m_autoHuntProbeAt = 0;
\t\tDWORD m_autoHuntStuckAt = 0;
\t\tDWORD m_autoHuntSkipped = 0;
\t\tDWORD m_autoHuntSkipUntil = 0;
\t\tfloat m_autoHuntLastDistance = 0.0f;''')


def player(source):
    anchor='#include "StdAfx.h"'
    if anchor not in source:
        anchor='#include "stdafx.h"'
    source=replace(source,anchor,anchor+'\n#include <cmath>\n#include "../EterLib/StateManager.h"\n#include "../EterPythonLib/PythonGraphic.h"\n#include "PythonBackground.h"\n#include "PythonNonPlayer.h"')
    source=replace(source,'\t__Update_AutoAttack();','\tUpdateAutoHunt();\n\t__Update_AutoAttack();')
    source=replace(source,'void CPythonPlayer::Clear()\n{','void CPythonPlayer::Clear()\n{\n\tStopAutoHunt();')
    original='void CPythonPlayer::__Update_AutoAttack()'
    code='''bool CPythonPlayer::StartAutoHunt(unsigned int targets, unsigned int radius, unsigned int below, unsigned int above)
{
\tCInstanceBase* actor = NEW_GetMainActorPtr();
\tif (!actor || actor->IsDead() || actor->IsInSafe() || !targets || targets > 7
\t\t|| radius < 500 || radius > 5000 || below > 999 || above > 999
\t\t|| (actor->IsMountingHorse() && !actor->CanAttackHorseLevel()))
\t\treturn false;
\tStopAutoHunt();
\t__ClearAutoAttackTargetActorID();
\tif (m_eReservedMode == MODE_CLICK_ACTOR)
\t\t__ClearReservedAction();
\tactor->NEW_GetPixelPosition(&m_autoHuntOrigin);
\tm_autoHuntActor = actor->GetVirtualID();
\tm_autoHuntRadius = static_cast<float>(radius);
\tm_autoHuntTargets = targets;
\tm_autoHuntBelow = below;
\tm_autoHuntAbove = above;
\treturn true;
}

void CPythonPlayer::StopAutoHunt()
{
\tif (m_autoHuntTarget && m_dwAutoAttackTargetVID == m_autoHuntTarget)
\t\t__ClearAutoAttackTargetActorID();
\tif (m_autoHuntTarget && m_eReservedMode == MODE_CLICK_ACTOR && m_dwVIDReserved == m_autoHuntTarget)
\t\t__ClearReservedAction();
\tm_autoHuntTargets = 0;
\tm_autoHuntTarget = 0;
\tm_autoHuntActor = 0;
\tm_autoHuntProbeAt = 0;
\tm_autoHuntSkipped = 0;
\tm_autoHuntSkipUntil = 0;
}

void CPythonPlayer::ShowAutoHuntRange(unsigned int radius)
{
\tm_autoHuntPreviewRadius = radius <= 5000 ? radius : 0;
}

bool CPythonPlayer::PickAutoHuntLoot(unsigned int mask)
{
\tCInstanceBase* actor = NEW_GetMainActorPtr();
\tif (!IsAutoHuntRunning() || !actor || actor->IsDead() || !mask || mask > 3)
\t\treturn false;
\tTPixelPosition origin;
\tactor->NEW_GetPixelPosition(&origin);
\tconst DWORD id = CPythonItem::Instance().FindAutoHuntLoot(origin, GetName(), mask);
\tif (!id)
\t\treturn false;
\tSendClickItemPacket(id);
\treturn true;
}

void CPythonPlayer::RenderAutoHuntRange()
{
\tauto& background = CPythonBackground::Instance();
\tCInstanceBase* actor = NEW_GetMainActorPtr();
\tif (!m_autoHuntPreviewRadius || !actor || !background.IsMapReady())
\t\treturn;
\tTPixelPosition origin = m_autoHuntOrigin;
\tif (!IsAutoHuntRunning())
\t\tactor->NEW_GetPixelPosition(&origin);
\tconstexpr int segments = 96;
\tconst float radius = IsAutoHuntRunning() ? m_autoHuntRadius : m_autoHuntPreviewRadius;
\tTPixelPosition points[segments + 1];
\tfor (int i = 0; i <= segments; ++i)
\t{
\t\tconst float angle = 6.28318530718f * i / segments;
\t\tconst float x = origin.x + radius * std::cos(angle);
\t\tconst float y = origin.y + radius * std::sin(angle);
\t\tpoints[i] = TPixelPosition(x, -y, background.GetHeight(x, y) + 18.0f);
\t}
\tauto& gfx = CPythonGraphic::Instance();
\tconst DWORD lighting = STATEMANAGER.GetRenderState(D3DRS_LIGHTING);
\tconst DWORD fog = STATEMANAGER.GetRenderState(D3DRS_FOGENABLE);
\tDWORD colorOp, colorArg, fvf;
\tLPDIRECT3DBASETEXTURE9 texture0, texture1;
\tSTATEMANAGER.GetTextureStageState(0, D3DTSS_COLOROP, &colorOp);
\tSTATEMANAGER.GetTextureStageState(0, D3DTSS_COLORARG1, &colorArg);
\tSTATEMANAGER.GetTexture(0, &texture0);
\tSTATEMANAGER.GetTexture(1, &texture1);
\tSTATEMANAGER.GetFVF(&fvf);
\tSTATEMANAGER.SetRenderState(D3DRS_LIGHTING, FALSE);
\tSTATEMANAGER.SetRenderState(D3DRS_FOGENABLE, FALSE);
\tSTATEMANAGER.SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_SELECTARG1);
\tSTATEMANAGER.SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_DIFFUSE);
\tgfx.SetDiffuseColor(0.28f, 0.82f, 1.0f, 1.0f);
\tfor (int i = 0; i < segments; ++i)
\t\tgfx.RenderLine3d(points[i].x, points[i].y, points[i].z, points[i+1].x, points[i+1].y, points[i+1].z);
\tgfx.SetDiffuseColor(1.0f, 1.0f, 1.0f, 1.0f);
\tSTATEMANAGER.SetTexture(0, texture0);
\tSTATEMANAGER.SetTexture(1, texture1);
\tSTATEMANAGER.SetFVF(fvf);
\tSTATEMANAGER.SetTextureStageState(0, D3DTSS_COLORARG1, colorArg);
\tSTATEMANAGER.SetTextureStageState(0, D3DTSS_COLOROP, colorOp);
\tSTATEMANAGER.SetRenderState(D3DRS_FOGENABLE, fog);
\tSTATEMANAGER.SetRenderState(D3DRS_LIGHTING, lighting);
}

void CPythonPlayer::UpdateAutoHunt()
{
\tif (!m_autoHuntTargets)
\t\treturn;
\tCInstanceBase* actor = NEW_GetMainActorPtr();
\tif (!actor || actor->GetVirtualID() != m_autoHuntActor || actor->IsDead() || actor->IsInSafe()
\t\t|| actor->NEW_GetDistanceFromDestPixelPosition(m_autoHuntOrigin) > m_autoHuntRadius
\t\t|| (actor->IsMountingHorse() && !actor->CanAttackHorseLevel()))
\t{
\t\tStopAutoHunt();
\t\treturn;
\t}
\tif (__IsUsingChargeSkill() || actor->IsSleep())
\t\treturn;
\tconst DWORD now = CTimer::Instance().GetCurrentMillisecond();
\tconst auto validTarget = [this, actor](CInstanceBase* target) {
\t\tif (!target || target == actor || target->IsPC() || target->IsDead() || target->IsInSafe())
\t\t\treturn false;
\t\tauto& mobs = CPythonNonPlayer::Instance();
\t\tconst DWORD race = target->GetRace();
\t\tconst auto* mob = mobs.GetTable(race);
\t\tconst int level = mob ? mob->bLevel : 0;
\t\tconst int playerLevel = GetStatus(POINT_LEVEL);
\t\tconst int difference = level - playerLevel;
\t\tif (level && (difference < -static_cast<int>(m_autoHuntBelow) || difference > static_cast<int>(m_autoHuntAbove)))
\t\t\treturn false;
\t\tconst unsigned int type = target->IsStone() ? 2 : (mobs.GetMonsterRank(race) >= 4 ? 4 : 1);
\t\treturn (target->IsStone() || target->IsEnemy()) && (m_autoHuntTargets & type)
\t\t\t&& target->NEW_GetDistanceFromDestPixelPosition(m_autoHuntOrigin) <= m_autoHuntRadius
\t\t\t&& actor->IsAttackableInstance(*target);
\t};
\tif (m_autoHuntTarget)
\t{
\t\tauto* target = NEW_FindActorPtr(m_autoHuntTarget);
\t\tif (validTarget(target))
\t\t{
\t\t\tconst float distance = actor->NEW_GetDistanceFromDestInstance(*target);
\t\t\tif (actor->IsBowMode() && !__CanShot(*actor, *target))
\t\t\t{
\t\t\t\tStopAutoHunt();
\t\t\t\treturn;
\t\t\t}
\t\t\tif (actor->NEW_IsClickableDistanceDestInstance(*target) || distance < m_autoHuntLastDistance - 20.0f)
\t\t\t{
\t\t\t\tm_autoHuntStuckAt = now;
\t\t\t\tm_autoHuntLastDistance = distance;
\t\t\t}
\t\t\tif (now - m_autoHuntStuckAt < 2500)
\t\t\t\treturn;
\t\t\tm_autoHuntSkipped = m_autoHuntTarget;
\t\t\tm_autoHuntSkipUntil = now + 3500;
\t\t}
\t\tif (m_dwAutoAttackTargetVID == m_autoHuntTarget)
\t\t\t__ClearAutoAttackTargetActorID();
\t\tif (m_eReservedMode == MODE_CLICK_ACTOR && m_dwVIDReserved == m_autoHuntTarget)
\t\t\t__ClearReservedAction();
\t\tm_autoHuntTarget = 0;
\t}
\tif (m_autoHuntProbeAt && static_cast<LONG>(now - m_autoHuntProbeAt) < 0)
\t\treturn;
\tm_autoHuntProbeAt = now + 350;
\tCInstanceBase* best = nullptr;
\tfloat distance = m_autoHuntRadius;
\tauto& manager = CPythonCharacterManager::Instance();
\tfor (auto it = manager.CharacterInstanceBegin(); it != manager.CharacterInstanceEnd(); ++it)
\t{
\t\tauto* target = *it;
\t\tif (!validTarget(target) || (target->GetVirtualID() == m_autoHuntSkipped && static_cast<LONG>(now - m_autoHuntSkipUntil) < 0))
\t\t\tcontinue;
\t\tconst float candidateDistance = actor->NEW_GetDistanceFromDestInstance(*target);
\t\tif (candidateDistance < distance)
\t\t{
\t\t\tbest = target;
\t\t\tdistance = candidateDistance;
\t\t}
\t}
\tif (!best)
\t\treturn;
\tif (actor->IsBowMode() && !__CanShot(*actor, *best))
\t{
\t\tStopAutoHunt();
\t\treturn;
\t}
\tm_autoHuntTarget = best->GetVirtualID();
\tm_autoHuntLastDistance = distance;
\tm_autoHuntStuckAt = now;
\tSetTarget(m_autoHuntTarget);
\t__SetAutoAttackTargetActorID(m_autoHuntTarget);
}

'''
    source=replace(source,original,code+original)
    anchor=original+'\n{\n\tif (0 == m_dwAutoAttackTargetVID)\n\t\treturn;'
    return replace(source,anchor,anchor+'\n\n\tif (m_autoHuntTarget == m_dwAutoAttackTargetVID && m_eReservedMode == MODE_USE_SKILL)\n\t\treturn;')


def binding(source):
    anchor='PyObject * playerSetTarget(PyObject* poSelf, PyObject* poArgs)'
    code='''PyObject* playerStartAutoHunt(PyObject*, PyObject* args)
{
\tint targets, radius, below = 999, above = 999;
\tif (!PyTuple_GetInteger(args, 0, &targets) || !PyTuple_GetInteger(args, 1, &radius))
\t\treturn Py_BuildException();
\tif (PyTuple_Size(args) == 4 &&
\t\t(!PyTuple_GetInteger(args, 2, &below) || !PyTuple_GetInteger(args, 3, &above)))
\t\treturn Py_BuildException();
\treturn PyBool_FromLong(CPythonPlayer::Instance().StartAutoHunt(targets, radius, below, above));
}

PyObject* playerShowAutoHuntRange(PyObject*, PyObject* args)
{
\tint radius;
\tif (!PyTuple_GetInteger(args, 0, &radius))
\t\treturn Py_BuildException();
\tCPythonPlayer::Instance().ShowAutoHuntRange(radius);
\treturn Py_BuildNone();
}

PyObject* playerReplaceAutoHuntProfile(PyObject*, PyObject* args)
{
\tchar* staged;
\tchar* target;
\tif (!PyTuple_GetString(args, 0, &staged) || !PyTuple_GetString(args, 1, &target))
\t\treturn Py_BuildException();
\treturn PyBool_FromLong(MoveFileExA(staged, target, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH));
}

PyObject* playerPickAutoHuntLoot(PyObject*, PyObject* args)
{
\tint mask;
\tif (!PyTuple_GetInteger(args, 0, &mask))
\t\treturn Py_BuildException();
\treturn PyBool_FromLong(CPythonPlayer::Instance().PickAutoHuntLoot(mask));
}

PyObject* playerStopAutoHunt(PyObject*, PyObject*)
{
\tCPythonPlayer::Instance().StopAutoHunt();
\treturn Py_BuildNone();
}

PyObject* playerAutoHuntRunning(PyObject*, PyObject*)
{
\treturn PyBool_FromLong(CPythonPlayer::Instance().IsAutoHuntRunning());
}

PyObject* playerAutoHuntHasTarget(PyObject*, PyObject*)
{
\treturn PyBool_FromLong(CPythonPlayer::Instance().HasAutoHuntTarget());
}

'''
    source=replace(source,anchor,code+anchor)
    old='{ "SetTarget",\t\t\t\t\tplayerSetTarget,\t\t\t\t\tMETH_VARARGS },'
    return replace(source,old,old+'''
\t\t{ "StartAutoHunt", playerStartAutoHunt, METH_VARARGS },
\t\t{ "StopAutoHunt", playerStopAutoHunt, METH_VARARGS },
\t\t{ "IsAutoHuntRunning", playerAutoHuntRunning, METH_VARARGS },
\t\t{ "HasAutoHuntTarget", playerAutoHuntHasTarget, METH_VARARGS },
\t\t{ "ShowAutoHuntRange", playerShowAutoHuntRange, METH_VARARGS },
\t\t{ "ReplaceAutoHuntProfile", playerReplaceAutoHuntProfile, METH_VARARGS },
\t\t{ "PickAutoHuntLoot", playerPickAutoHuntLoot, METH_VARARGS },''')


def renderer(source):
    anchor='m_kChrMgr.Render();'
    if source.count(anchor) != 2:
        raise ValueError('Expected both game rendering paths')
    return source.replace(anchor,'m_pyPlayer.RenderAutoHuntRange();\n\tm_kChrMgr.Render();')


def item_header(source):
    anchor='\t\tDWORD\tGetVirtualNumberOfGroundItem(DWORD dwVID);'
    return replace(source, anchor, anchor + '\n\t\tDWORD FindAutoHuntLoot(const TPixelPosition& position, const char* character, unsigned int mask) const;')


def item_source(source):
    anchor='bool CPythonItem::GetCloseItem('
    method='''DWORD CPythonItem::FindAutoHuntLoot(const TPixelPosition& position, const char* character, unsigned int mask) const
{
\tDWORD nearest = 0;
\tfloat best = 285.0f * 285.0f;
\tfor (const auto& entry : m_GroundItemInstanceMap)
\t{
\t\tconst auto* drop = entry.second;
\t\tconst bool money = drop->dwVirtualNumber == VNUM_MONEY;
\t\tif (!(mask & (money ? 2 : 1)) || (!drop->stOwnership.empty() && drop->stOwnership != character))
\t\t\tcontinue;
\t\tconst float dx = position.x - drop->v3EndPosition.x;
\t\tconst float dy = position.y + drop->v3EndPosition.y;
\t\tconst float squared = dx * dx + dy * dy;
\t\tif (squared < best)
\t\t{
\t\t\tbest = squared;
\t\t\tnearest = entry.first;
\t\t}
\t}
\treturn nearest;
}

'''
    return replace(source, anchor, method + anchor)


def chat_source(source):
    anchor='\t\t\tm_strLastCommand = c_szChat;'
    return replace(source, anchor, '\t\t\tif (strncmp(c_szChat, "/origins_hunt ", sizeof("/origins_hunt ") - 1) != 0)\n\t' + anchor)


CHANGES={
    'UserInterface/PythonPlayer.h':header,
    'UserInterface/PythonPlayer.cpp':player,
    'UserInterface/PythonPlayerModule.cpp':binding,
    'UserInterface/PythonApplication.cpp':renderer,
    'UserInterface/PythonItem.h':item_header,
    'UserInterface/PythonItem.cpp':item_source,
    'UserInterface/PythonNetworkStreamPhaseGame.cpp':chat_source,
}


def apply(root):
    patches={}
    for name,transform in CHANGES.items():
        path=root/name
        raw=path.read_bytes()
        patch=transform(raw.decode('latin1').replace('\r\n','\n'))
        if b'\r\n' in raw:
            patch=patch.replace('\n','\r\n')
        patches[path]=patch.encode('latin1')
    for path,patch in patches.items():
        path.write_bytes(patch)


if __name__=='__main__':
    apply(Path(sys.argv[1]))
