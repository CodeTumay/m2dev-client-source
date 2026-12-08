#include "../EterLib/StateManager.h"
#include "../EterPythonLib/PythonGraphic.h"
#include "../GameLib/ItemManager.h"
#include <memory>
#include <cmath>

namespace
{
struct OriginsPreviewDevice : CGraphicBase
{
    static LPDIRECT3DDEVICE9 Get() { return ms_lpd3dDevice; }
};
std::unique_ptr<CActorInstance> originsCreature;
std::unique_ptr<CGraphicThingInstance> originsItem;
DWORD originsPreviewVnum = 0;
int originsPreviewKind = 0;
}

PyObject* chrmgrSetOriginsPreview(PyObject*, PyObject* args)
{
    int kind, vnum;
    if (!PyTuple_GetInteger(args, 0, &kind) || !PyTuple_GetInteger(args, 1, &vnum))
        return Py_BuildException();
    if (kind == originsPreviewKind && vnum > 0 && static_cast<DWORD>(vnum) == originsPreviewVnum)
        return Py_BuildValue("i", 1);
    originsCreature.reset();
    originsItem.reset();
    originsPreviewVnum = 0;
    originsPreviewKind = 0;
    if (vnum <= 0) return Py_BuildValue("i", 0);
    if (kind == 1)
    {
        auto actor = std::make_unique<CActorInstance>();
        if (!actor->SetRace(vnum)) return Py_BuildValue("i", 0);
        actor->SetShape(0);
        actor->SetMotionMode(CRaceMotionData::MODE_GENERAL);
        actor->SetLoopMotion(CRaceMotionData::NAME_WAIT);
        originsCreature = std::move(actor);
    }
    else if (kind == 2)
    {
        CItemData* data = nullptr;
        if (!CItemManager::Instance().GetItemDataPointer(vnum, &data) || !data)
            return Py_BuildValue("i", 0);
        auto asset = data->GetDropModelThing();
        if (!asset) return Py_BuildValue("i", 0);
        auto model = std::make_unique<CGraphicThingInstance>();
        model->ReserveModelThing(1);
        model->ReserveModelInstance(1);
        model->RegisterModelThing(0, asset);
        if (!model->SetModelInstance(0, 0, 0)) return Py_BuildValue("i", 0);
        originsItem = std::move(model);
    }
    else return Py_BuildValue("i", 0);
    originsPreviewVnum = vnum;
    originsPreviewKind = kind;
    return Py_BuildValue("i", 1);
}

PyObject* chrmgrRenderOriginsPreview(PyObject*, PyObject* args)
{
    int x, y, width, height, rotation;
    if (!PyTuple_GetInteger(args, 0, &x) || !PyTuple_GetInteger(args, 1, &y) ||
        !PyTuple_GetInteger(args, 2, &width) || !PyTuple_GetInteger(args, 3, &height) ||
        !PyTuple_GetInteger(args, 4, &rotation))
        return Py_BuildException();
    auto* device = OriginsPreviewDevice::Get();
    auto* model = originsCreature ? static_cast<CGraphicThingInstance*>(originsCreature.get()) : originsItem.get();
    D3DVIEWPORT9 previous{};
    if (!device || !model || x < 0 || y < 0 || width < 20 || height < 20 ||
        FAILED(device->GetViewport(&previous)) || unsigned(x) + unsigned(width) > previous.Width ||
        unsigned(y) + unsigned(height) > previous.Height)
        return Py_BuildValue("i", 0);
    D3DVIEWPORT9 viewport{static_cast<DWORD>(x), static_cast<DWORD>(y), static_cast<DWORD>(width), static_cast<DWORD>(height), 0, 1};
    if (FAILED(device->SetViewport(&viewport))) return Py_BuildValue("i", 0);
    D3DRECT depth{x, y, x + width, y + height};
    device->Clear(1, &depth, D3DCLEAR_ZBUFFER, 0, 1.0f, 0);

    D3DXVECTOR3 minimum{}, maximum{};
    model->GetBoundBox(&minimum, &maximum);
    float extent = (std::max)({maximum.x - minimum.x, maximum.y - minimum.y, maximum.z - minimum.z, 25.0f});
    if (!std::isfinite(extent) || extent > 4000.0f) extent = 250.0f;
    D3DXVECTOR3 center((minimum + maximum) * 0.5f);
    const float angle = D3DXToRadian(static_cast<float>(rotation % 360));
    D3DXVECTOR3 eye(center.x + std::sin(angle) * extent * 2.4f, center.y - std::cos(angle) * extent * 2.4f, center.z + extent * 0.45f);
    const D3DXVECTOR3 up(0, 0, 1);
    D3DXMATRIX view, projection, world, oldView, oldProjection, oldWorld;
    D3DXMatrixLookAtRH(&view, &eye, &center, &up);
    D3DXMatrixPerspectiveFovRH(&projection, D3DXToRadian(36.0f), float(width) / height, 1.0f, extent * 12.0f);
    D3DXMatrixIdentity(&world);
    STATEMANAGER.GetTransform(D3DTS_VIEW, &oldView);
    STATEMANAGER.GetTransform(D3DTS_PROJECTION, &oldProjection);
    STATEMANAGER.GetTransform(D3DTS_WORLD, &oldWorld);
    const auto z = STATEMANAGER.GetRenderState(D3DRS_ZENABLE);
    const auto zWrite = STATEMANAGER.GetRenderState(D3DRS_ZWRITEENABLE);
    const auto fog = STATEMANAGER.GetRenderState(D3DRS_FOGENABLE);
    const auto light = STATEMANAGER.GetRenderState(D3DRS_LIGHTING);
    const auto cull = STATEMANAGER.GetRenderState(D3DRS_CULLMODE);
    STATEMANAGER.SetTransform(D3DTS_PROJECTION, &projection);
    STATEMANAGER.SetTransform(D3DTS_VIEW, &view);
    STATEMANAGER.SetTransform(D3DTS_WORLD, &world);
    STATEMANAGER.SetRenderState(D3DRS_ZENABLE, TRUE);
    STATEMANAGER.SetRenderState(D3DRS_ZWRITEENABLE, TRUE);
    STATEMANAGER.SetRenderState(D3DRS_FOGENABLE, FALSE);
    STATEMANAGER.SetRenderState(D3DRS_LIGHTING, FALSE);
    STATEMANAGER.SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    model->UpdateTime();
    model->Transform();
    model->DeformAll();
    model->RenderWithOneTexture();
    STATEMANAGER.SetRenderState(D3DRS_CULLMODE, cull);
    STATEMANAGER.SetRenderState(D3DRS_LIGHTING, light);
    STATEMANAGER.SetRenderState(D3DRS_FOGENABLE, fog);
    STATEMANAGER.SetRenderState(D3DRS_ZWRITEENABLE, zWrite);
    STATEMANAGER.SetRenderState(D3DRS_ZENABLE, z);
    STATEMANAGER.SetTransform(D3DTS_WORLD, &oldWorld);
    STATEMANAGER.SetTransform(D3DTS_VIEW, &oldView);
    STATEMANAGER.SetTransform(D3DTS_PROJECTION, &oldProjection);
    device->SetViewport(&previous);
    return Py_BuildValue("i", 1);
}
