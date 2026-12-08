from pathlib import Path
import runpy
import re

CHANGES = ('UserInterface/PythonTextTail.h','UserInterface/PythonTextTail.cpp','UserInterface/PythonTextTailModule.cpp',
           'UserInterface/PythonCharacterManagerModule.cpp','EterPack/EterPack.cpp')
work=Path(__file__).resolve().parent


def change(root,name,old,new):
    path=root/name
    raw=path.read_bytes()
    eol=b'\r\n' if b'\r\n' in raw else b'\n'
    raw=raw.replace(b'\r\n',b'\n')
    assert raw.count(old)==1,(name,old,raw.count(old))
    path.write_bytes(raw.replace(old,new).replace(b'\n',eol))


def apply(root):
    previously=work/'mt2009-security-client-native.py'
    if not previously.is_file():
        previously=work.parent/'ikarus-search/patch-native.py'
    runpy.run_path(str(previously))['apply'](root)
    name='UserInterface/PythonTextTail.h'
    change(root,name,b'#include "../eterBase/Singleton.h"',b'#include "../eterBase/Singleton.h"\n#include "../EterLib/GrpImageInstance.h"\n#include <memory>')
    change(root,name,b'\t\tvoid ArrangeTextTail();',b'\t\tvoid ArrangeTextTail();\n\t\tvoid SetOriginsCountry(DWORD vid, const char* code);\n\t\tstd::pair<std::string, int> GetOriginsCountry(DWORD vid) const;')
    change(root,name,b'\t\tCDynamicPool<STextTail>\t\tm_TextTailPool;',br'''		struct CountryFlag { std::string code; int rendered = 0; };
		std::map<DWORD, CountryFlag> m_originsFlags;
		std::map<std::string, std::unique_ptr<CGraphicImageInstance>> m_originsFlagImages;
		void RenderOriginsCountry(TTextTail* tail);
		CDynamicPool<STextTail>		m_TextTailPool;''')
    name='UserInterface/PythonTextTail.cpp'
    change(root,name,b'void CPythonTextTail::Render()\n{',br'''void CPythonTextTail::SetOriginsCountry(DWORD vid, const char* code)
{
    if (!vid || !code || !code[0] || !code[1] || code[2] || code[0] < 'a' || code[0] > 'z' || code[1] < 'a' || code[1] > 'z')
        return;
    if (m_originsFlags.size() >= 32768 && !m_originsFlags.count(vid))
        return;
    auto& flag = m_originsFlags[vid];
    if (flag.code != code)
    {
        flag.code = code;
        flag.rendered = 0;
    }
}

std::pair<std::string, int> CPythonTextTail::GetOriginsCountry(DWORD vid) const
{
    const auto flag = m_originsFlags.find(vid);
    if (flag == m_originsFlags.end()) return {};
    return {flag->second.code, flag->second.rendered};
}

void CPythonTextTail::RenderOriginsCountry(TTextTail* tail)
{
    const auto flag = m_originsFlags.find(tail->dwVirtualID);
    if (flag == m_originsFlags.end()) return;
    auto [image, added] = m_originsFlagImages.try_emplace(flag->second.code);
    if (added)
    {
        const auto path = "icon/originsflags/" + flag->second.code + ".png";
        if (CResourceManager::Instance().IsFileExist(path.c_str()))
        {
            auto* asset = static_cast<CGraphicImage*>(CResourceManager::Instance().GetResourcePointer(path.c_str()));
            if (asset)
            {
                image->second = std::make_unique<CGraphicImageInstance>();
                image->second->SetImagePointer(asset);
            }
        }
    }
    if (!image->second || image->second->IsEmpty()) return;
    auto& badge = *image->second;
    int width = 0, height = 0;
    tail->pTextInstance->GetTextSize(&width, &height);
    float left = tail->x - width / 2.0f;
    for (auto* label : {tail->pLevelTextInstance, tail->pTitleTextInstance})
        if (label)
        {
            label->GetTextSize(&width, &height);
            left -= width;
        }
    badge.SetPosition(left - badge.GetWidth() - 6, tail->y - badge.GetHeight());
    badge.Render();
    flag->second.rendered |= 1;
    if (tail->pMarkInstance && tail->pGuildNameTextInstance)
    {
        tail->pGuildNameTextInstance->GetTextSize(&width, &height);
        const auto markWidth = tail->pMarkInstance->GetWidth();
        const auto markX = tail->x - width / 2.0f - markWidth / 2.0f - c_fxMarkPosition;
        badge.SetPosition(markX - badge.GetWidth() - 3, tail->y - c_fyMarkPosition);
        badge.Render();
        flag->second.rendered |= 2;
    }
}

void CPythonTextTail::Render()
{''')
    change(root,name,br'''		pTextTail->pTextInstance->Render();
		if (pTextTail->pMarkInstance''',br'''		pTextTail->pTextInstance->Render();
		RenderOriginsCountry(pTextTail);
		if (pTextTail->pMarkInstance''')
    change(root,name,b'void CPythonTextTail::Clear()\n{',b'void CPythonTextTail::Clear()\n{\n\tm_originsFlags.clear();\n\tm_originsFlagImages.clear();')
    name='UserInterface/PythonTextTailModule.cpp'
    change(root,name,b'void initTextTail()\n{',br'''PyObject* textTailSetOriginsCountry(PyObject*, PyObject* args)
{
    int vid;
    char* code;
    if (!PyTuple_GetInteger(args, 0, &vid) || !PyTuple_GetString(args, 1, &code))
        return Py_BuildException();
    CPythonTextTail::Instance().SetOriginsCountry(vid, code);
    return Py_BuildNone();
}

PyObject* textTailGetOriginsCountry(PyObject*, PyObject* args)
{
    int vid;
    if (!PyTuple_GetInteger(args, 0, &vid)) return Py_BuildException();
    const auto [code, drawn] = CPythonTextTail::Instance().GetOriginsCountry(vid);
    return Py_BuildValue("(si)", code.c_str(), drawn);
}

void initTextTail()
{''')
    change(root,name,b'{ "Clear",',b'{ "SetOriginsCountry", textTailSetOriginsCountry, METH_VARARGS },\n\t\t{ "GetOriginsCountry", textTailGetOriginsCountry, METH_VARARGS },\n\t\t{ "Clear",')

    preview=work/'origins-preview.cpp'
    if not preview.is_file():
        preview=work/'mt2009-49-preview.cpp'
    name='UserInterface/PythonCharacterManagerModule.cpp'
    path=root/name
    raw=path.read_bytes().replace(b'\r\n',b'\n')
    for entry in (b'void initchrmgr()',b'void initCharacterManager()',b'void initChrMgr()'):
        if entry in raw:
            break
    else:
        raise AssertionError('No client character module entry point')
    change(root,name,entry,preview.read_bytes().replace(b'\r\n',b'\n')+b'\n'+entry)
    raw=path.read_bytes().replace(b'\r\n',b'\n')
    anchor=re.search(rb'(?m)^\t\t\{ NULL,\s+NULL,\s+NULL \},$',raw)
    assert anchor
    change(root,name,anchor[0],b'\t\t{ "SetOriginsPreview", chrmgrSetOriginsPreview, METH_VARARGS },\n'
           b'\t\t{ "RenderOriginsPreview", chrmgrRenderOriginsPreview, METH_VARARGS },\n'+anchor[0])
