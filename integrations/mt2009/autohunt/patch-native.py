from pathlib import Path
import sys


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected one source anchor: {old[:100]}')
    return text.replace(old,new,1)


def header(source):
    source=replace(source,'\t\tvoid\tClear();','''\t\tvoid\tClear();
\t\tbool StartAutoHunt(unsigned int targets, unsigned int radius);
\t\tvoid StopAutoHunt();
\t\tbool IsAutoHuntRunning() const { return m_autoHuntTargets != 0; }
\t\tbool HasAutoHuntTarget() const { return m_autoHuntTarget != 0; }''')
    source=replace(source,'void\t\t\t\t__Update_AutoAttack();','void\t\t\t\t__Update_AutoAttack();\n\t\tvoid UpdateAutoHunt();')
    return replace(source,'DWORD\t\t\t\t\tm_dwAutoAttackTargetVID;','''DWORD\t\t\t\t\tm_dwAutoAttackTargetVID;
\t\tunsigned int m_autoHuntTargets = 0;
\t\tfloat m_autoHuntRadius = 0.0f;
\t\tTPixelPosition m_autoHuntOrigin = {};
\t\tDWORD m_autoHuntTarget = 0;
\t\tDWORD m_autoHuntActor = 0;
\t\tDWORD m_autoHuntProbeAt = 0;
\t\tDWORD m_autoHuntStuckAt = 0;
\t\tDWORD m_autoHuntSkipped = 0;
\t\tDWORD m_autoHuntSkipUntil = 0;
\t\tfloat m_autoHuntLastDistance = 0.0f;''')


def player(source):
    source=replace(source,'\t__Update_AutoAttack();','\tUpdateAutoHunt();\n\t__Update_AutoAttack();')
    source=replace(source,'void CPythonPlayer::Clear()\n{','void CPythonPlayer::Clear()\n{\n\tStopAutoHunt();')
    original='void CPythonPlayer::__Update_AutoAttack()'
    code='''bool CPythonPlayer::StartAutoHunt(unsigned int targets, unsigned int radius)
{
\tCInstanceBase* actor = NEW_GetMainActorPtr();
\tif (!actor || actor->IsDead() || actor->IsInSafe() || !targets || targets > 3
\t\t|| radius < 500 || radius > 3000 || (actor->IsMountingHorse() && !actor->CanAttackHorseLevel()))
\t\treturn false;
\tStopAutoHunt();
\t__ClearAutoAttackTargetActorID();
\tif (m_eReservedMode == MODE_CLICK_ACTOR)
\t\t__ClearReservedAction();
\tactor->NEW_GetPixelPosition(&m_autoHuntOrigin);
\tm_autoHuntActor = actor->GetVirtualID();
\tm_autoHuntRadius = static_cast<float>(radius);
\tm_autoHuntTargets = targets;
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
\t\treturn target && target != actor && !target->IsPC() && !target->IsDead() && !target->IsInSafe()
\t\t\t&& (target->IsStone() ? (m_autoHuntTargets & 2) : (target->IsEnemy() && (m_autoHuntTargets & 1)))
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
\tint targets, radius;
\tif (!PyTuple_GetInteger(args, 0, &targets) || !PyTuple_GetInteger(args, 1, &radius))
\t\treturn Py_BuildException();
\treturn PyBool_FromLong(CPythonPlayer::Instance().StartAutoHunt(targets, radius));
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
\t\t{ "HasAutoHuntTarget", playerAutoHuntHasTarget, METH_VARARGS },''')


CHANGES={'UserInterface/PythonPlayer.h':header,'UserInterface/PythonPlayer.cpp':player,'UserInterface/PythonPlayerModule.cpp':binding}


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
