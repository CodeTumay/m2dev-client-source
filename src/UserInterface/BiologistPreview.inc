#include "EterLib/Camera.h"
#include "EterLib/StateManager.h"
#include "EterPythonLib/PythonGraphic.h"
#include <memory>

namespace
{
constexpr const char* PreviewCapsule = "m2dev.BiologistPreview";

class PreviewDevice : public CGraphicBase
{
public:
    static LPDIRECT3DDEVICE9EX Get() { return ms_lpd3dDevice; }
    static void ReadPerspective(float& fov, float& aspect, float& nearPlane, float& farPlane)
    {
        fov=ms_fFieldOfView;
        aspect=ms_fAspect;
        nearPlane=ms_fNearY;
        farPlane=ms_fFarY;
    }
};

void DeleteBiologistPreview(PyObject* capsule)
{
    delete static_cast<CInstanceBase*>(PyCapsule_GetPointer(capsule, PreviewCapsule));
}

PyObject* CreateBiologistPreview(PyObject*, PyObject*)
{
    CInstanceBase::SCreateData data{};
    data.m_bType = CActorInstance::TYPE_NPC;
    data.m_dwRace = 20084;
    auto model = std::make_unique<CInstanceBase>();
    if (!model->Create(data))
        Py_RETURN_NONE;
    model->NEW_SetPixelPosition(TPixelPosition(0, 0, 0));
    model->SetMotionMode(CRaceMotionData::MODE_GENERAL);
    model->SetLoopMotion(CRaceMotionData::NAME_WAIT);
    PyObject* capsule = PyCapsule_New(model.get(), PreviewCapsule, DeleteBiologistPreview);
    if (capsule)
        model.release();
    return capsule;
}

PyObject* DrawBiologistPreview(PyObject*, PyObject* args)
{
    PyObject* capsule;
    int x, y, width, height;
    float rotation;
    if (!PyArg_ParseTuple(args, "Oiiiif", &capsule, &x, &y, &width, &height, &rotation))
        return nullptr;
    auto* model = static_cast<CInstanceBase*>(PyCapsule_GetPointer(capsule, PreviewCapsule));
    if (!model)
        return nullptr;

    auto* device = PreviewDevice::Get();
    D3DVIEWPORT9 original{};
    if (!device || FAILED(device->GetViewport(&original)) || x < 0 || y < 0 || width <= 0 || height <= 0 ||
        static_cast<unsigned>(x + width) > original.X + original.Width ||
        static_cast<unsigned>(y + height) > original.Y + original.Height)
        Py_RETURN_FALSE;

    auto& graphic = CPythonGraphic::Instance();
    auto& cameras = CCameraManager::Instance();
    auto& actor = model->GetGraphicThingInstanceRef();
    model->SetRotation(rotation);
    actor.MotionProcess(FALSE);
    actor.RotationProcess();
    model->Transform();
    const float modelHeight = std::max(100.0f,actor.GetHeight());
    const D3DRECT area{ x, y, x + width, y + height };
    if (FAILED(device->Clear(1, &area, D3DCLEAR_ZBUFFER, 0, 1.0f, 0)))
        Py_RETURN_FALSE;

    D3DLIGHT9 lights[2]{};
    BOOL lighting[2]{};
    for (DWORD index = 0; index != 2; ++index)
    {
        device->GetLight(index, &lights[index]);
        device->GetLightEnable(index, &lighting[index]);
    }
    float fov, aspect, nearPlane, farPlane;
    PreviewDevice::ReadPerspective(fov,aspect,nearPlane,farPlane);
    graphic.PushState();
    graphic.SetGameRenderState();
    graphic.SetOmniLight();
    graphic.SetViewport(static_cast<float>(x), static_cast<float>(y), static_cast<float>(width), static_cast<float>(height));
    STATEMANAGER.SaveRenderState(D3DRS_FOGENABLE, FALSE);
    STATEMANAGER.SaveRenderState(D3DRS_ZENABLE, TRUE);
    STATEMANAGER.SaveRenderState(D3DRS_ZWRITEENABLE, TRUE);
    cameras.SetCurrentCamera(CCameraManager::DEFAULT_ORTHO_CAMERA);
    const D3DXVECTOR3 eye(0.0f, -modelHeight * 8.9f, modelHeight * 0.5f);
    const D3DXVECTOR3 target(0.0f, 0.0f, modelHeight * 0.5f);
    const D3DXVECTOR3 up(0.0f, 0.0f, 1.0f);
    cameras.GetCurrentCamera()->SetViewParams(eye, target, up);
    graphic.UpdateViewMatrix();
    graphic.SetPerspective(10.0f, static_cast<float>(width) / height, 10.0f, 15000.0f);
    actor.INSTANCEBASE_Deform();
    const DWORD faces = graphic.GetFaceCount();
    actor.Render();
    const DWORD drawn = graphic.GetFaceCount()-faces;
    cameras.ResetToPreviousCamera();
    STATEMANAGER.RestoreRenderState(D3DRS_ZWRITEENABLE);
    STATEMANAGER.RestoreRenderState(D3DRS_ZENABLE);
    STATEMANAGER.RestoreRenderState(D3DRS_FOGENABLE);
    graphic.RestoreViewport();
    if (fov>0.0f && aspect>0.0f && farPlane>nearPlane)
        graphic.SetPerspective(fov,aspect,nearPlane,farPlane);
    graphic.PopState();
    graphic.SetInterfaceRenderState();
    for (DWORD index = 0; index != 2; ++index)
    {
        device->SetLight(index, &lights[index]);
        device->LightEnable(index, lighting[index]);
    }
    return PyLong_FromUnsignedLong(drawn);
}
}
