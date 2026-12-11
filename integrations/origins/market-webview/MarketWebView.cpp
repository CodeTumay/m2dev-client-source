#include "CWebBrowser.h"

#include <unknwn.h>
#include <WebView2.h>
#include <wrl.h>
#include <shlobj.h>
#include <string>
#include <cwchar>

#pragma comment(lib, "ole32.lib")
#pragma comment(lib, "shell32.lib")

namespace
{
using Microsoft::WRL::Callback;
using Microsoft::WRL::ComPtr;

HWND host = nullptr;
HWND owner = nullptr;
bool restoreClipChildren = false;
bool apartmentInitialized = false;
unsigned generation = 0;
ComPtr<ICoreWebView2Controller> controller;
constexpr wchar_t origin[] = L"https://panel.droopshipping.com.tr/";
constexpr wchar_t portal[] = L"https://metin2origins.online/";
constexpr wchar_t startMessage[] = L"Nesne Market y\u00fckleniyor...";
constexpr wchar_t errorMessage[] = L"Nesne Market a\u00e7\u0131lamad\u0131. Pencereyi kapat\u0131p yeniden deneyin.";

bool StartsWith(const wchar_t* text, const wchar_t* prefix)
{
    return text && std::wcsncmp(text, prefix, std::wcslen(prefix)) == 0;
}

bool Permitted(const wchar_t* url)
{
    return StartsWith(url, origin) || StartsWith(url, portal);
}

bool StillOpen(unsigned request)
{
    return request == generation && host && IsWindow(host);
}

void ShowError(unsigned request)
{
    if (!StillOpen(request))
        return;
    if (controller)
        controller->put_IsVisible(FALSE);
    SetWindowTextW(host, errorMessage);
    InvalidateRect(host, nullptr, TRUE);
}

void Resize()
{
    RECT bounds{};
    if (controller && GetClientRect(host, &bounds))
        controller->put_Bounds(bounds);
}

HRESULT Configure(ICoreWebView2* view, unsigned request)
{
    ComPtr<ICoreWebView2Settings> settings;
    if (SUCCEEDED(view->get_Settings(&settings)) && settings)
    {
        settings->put_IsWebMessageEnabled(FALSE);
        settings->put_AreHostObjectsAllowed(FALSE);
        settings->put_AreDevToolsEnabled(FALSE);
        settings->put_AreDefaultContextMenusEnabled(FALSE);
    }

    EventRegistrationToken token{};
    HRESULT hr = view->add_NavigationStarting(
        Callback<ICoreWebView2NavigationStartingEventHandler>(
            [](ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs* args) -> HRESULT {
                PWSTR uri = nullptr;
                const bool allowed = SUCCEEDED(args->get_Uri(&uri)) && Permitted(uri);
                CoTaskMemFree(uri);
                if (!allowed)
                    args->put_Cancel(TRUE);
                return S_OK;
            }).Get(), &token);
    if (FAILED(hr))
        return hr;

    hr = view->add_NewWindowRequested(
        Callback<ICoreWebView2NewWindowRequestedEventHandler>(
            [](ICoreWebView2*, ICoreWebView2NewWindowRequestedEventArgs* args) -> HRESULT {
                return args->put_Handled(TRUE);
            }).Get(), &token);
    if (FAILED(hr))
        return hr;

    hr = view->add_NavigationCompleted(
        Callback<ICoreWebView2NavigationCompletedEventHandler>(
            [request](ICoreWebView2*, ICoreWebView2NavigationCompletedEventArgs* args) -> HRESULT {
                BOOL ok = FALSE;
                COREWEBVIEW2_WEB_ERROR_STATUS status{};
                if (FAILED(args->get_IsSuccess(&ok)) ||
                    (!ok && SUCCEEDED(args->get_WebErrorStatus(&status)) &&
                        status != COREWEBVIEW2_WEB_ERROR_STATUS_OPERATION_CANCELED))
                    ShowError(request);
                return S_OK;
            }).Get(), &token);
    if (FAILED(hr))
        return hr;

    return view->add_ProcessFailed(
        Callback<ICoreWebView2ProcessFailedEventHandler>(
            [request](ICoreWebView2*, ICoreWebView2ProcessFailedEventArgs*) -> HRESULT {
                ShowError(request);
                return S_OK;
            }).Get(), &token);
}

std::wstring Profile()
{
    PWSTR directory = nullptr;
    if (FAILED(SHGetKnownFolderPath(FOLDERID_LocalAppData, 0, nullptr, &directory)))
        return {};
    std::wstring result(directory);
    CoTaskMemFree(directory);
    return result + L"\\Metin2OriginsMarket";
}
}

int WebBrowser_Startup(HINSTANCE)
{
    if (!apartmentInitialized)
        apartmentInitialized = SUCCEEDED(CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED));
    return apartmentInitialized;
}

int WebBrowser_Show(HWND parent, const char* address, const RECT* bounds)
{
    if (host || !IsWindow(parent) || !address || !bounds ||
        bounds->right <= bounds->left || bounds->bottom <= bounds->top)
    {
        SetLastError(ERROR_INVALID_PARAMETER);
        return 0;
    }

    const int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, address, -1, nullptr, 0);
    if (!size)
        return 0;
    std::wstring url(size, L'\0');
    MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, address, -1, &url[0], size);
    url.resize(size - 1);
    if (!Permitted(url.c_str()) || !WebBrowser_Startup(nullptr))
    {
        SetLastError(ERROR_ACCESS_DENIED);
        return 0;
    }

    owner = parent;
    const LONG_PTR style = GetWindowLongPtrW(owner, GWL_STYLE);
    restoreClipChildren = !(style & WS_CLIPCHILDREN);
    if (restoreClipChildren)
        SetWindowLongPtrW(owner, GWL_STYLE, style | WS_CLIPCHILDREN);

    host = CreateWindowExW(0, L"STATIC", startMessage, WS_CHILD | WS_VISIBLE | WS_CLIPCHILDREN | SS_CENTER,
        bounds->left, bounds->top, bounds->right - bounds->left, bounds->bottom - bounds->top,
        owner, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!host)
    {
        const DWORD error = GetLastError();
        WebBrowser_Hide();
        SetLastError(error);
        return 0;
    }

    const unsigned request = ++generation;
    const std::wstring profile = Profile();
    if (profile.empty())
    {
        ShowError(request);
        return 1;
    }

    const HRESULT hr = CreateCoreWebView2EnvironmentWithOptions(nullptr, profile.c_str(), nullptr,
        Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler>(
            [request, url](HRESULT result, ICoreWebView2Environment* environment) -> HRESULT {
                if (!StillOpen(request))
                    return S_OK;
                if (FAILED(result) || !environment)
                {
                    ShowError(request);
                    return S_OK;
                }
                const HRESULT created = environment->CreateCoreWebView2Controller(host,
                    Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>(
                        [request, url](HRESULT status, ICoreWebView2Controller* opened) -> HRESULT {
                            if (!StillOpen(request))
                            {
                                if (opened)
                                    opened->Close();
                                return S_OK;
                            }
                            if (FAILED(status) || !opened)
                            {
                                ShowError(request);
                                return S_OK;
                            }
                            controller = opened;
                            Resize();
                            ComPtr<ICoreWebView2> view;
                            if (FAILED(controller->get_CoreWebView2(&view)) || !view ||
                                FAILED(Configure(view.Get(), request)) || FAILED(view->Navigate(url.c_str())))
                                ShowError(request);
                            return S_OK;
                        }).Get());
                if (FAILED(created))
                    ShowError(request);
                return S_OK;
            }).Get());
    if (FAILED(hr))
        ShowError(request);
    return 1;
}

void WebBrowser_Move(const RECT* bounds)
{
    if (!host || !bounds || bounds->right <= bounds->left || bounds->bottom <= bounds->top)
        return;
    MoveWindow(host, bounds->left, bounds->top, bounds->right - bounds->left, bounds->bottom - bounds->top, TRUE);
    Resize();
}

void WebBrowser_Hide()
{
    ++generation;
    if (controller)
    {
        controller->Close();
        controller.Reset();
    }
    if (host)
        DestroyWindow(host);
    host = nullptr;
    if (IsWindow(owner))
    {
        if (restoreClipChildren)
            SetWindowLongPtrW(owner, GWL_STYLE, GetWindowLongPtrW(owner, GWL_STYLE) & ~WS_CLIPCHILDREN);
        if (GetForegroundWindow() == owner)
            SetFocus(owner);
    }
    owner = nullptr;
    restoreClipChildren = false;
}

int WebBrowser_IsVisible()
{
    return host && IsWindow(host);
}

void WebBrowser_Destroy()
{
    WebBrowser_Hide();
}

void WebBrowser_Cleanup()
{
    WebBrowser_Destroy();
    if (apartmentInitialized)
    {
        CoUninitialize();
        apartmentInitialized = false;
    }
}
