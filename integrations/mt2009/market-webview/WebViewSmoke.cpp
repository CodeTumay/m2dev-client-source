#include "MarketWebView.cpp"
#include <cstdio>

bool PumpUntil(bool& flag, DWORD timeout)
{
    const ULONGLONG deadline = GetTickCount64() + timeout;
    while (!flag && GetTickCount64() < deadline)
    {
        MSG message;
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE))
        {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        Sleep(10);
    }
    return flag;
}

int main()
{
    HWND parent = CreateWindowExW(0, L"STATIC", L"Origins market integration test",
        WS_OVERLAPPEDWINDOW, 40, 40, 840, 720, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    const auto market = "https://metin2origins.online/nesne-market";
    RECT rect{20, 40, 780, 660};
    if (!parent || WebBrowser_Show(parent, "https://example.com/", &rect) || WebBrowser_IsVisible())
        return 1;

    if (!WebBrowser_Show(parent, market, &rect))
        return 2;
    WebBrowser_Hide(); // Cancel before the asynchronous controller can arrive.
    if (WebBrowser_IsVisible() || !WebBrowser_Show(parent, market, &rect))
        return 3;

    bool ready = false;
    const auto deadline = GetTickCount64() + 25000;
    do
    {
        PumpUntil(ready, 25);
        ready = !!controller;
    } while (!ready && GetTickCount64() < deadline);
    if (!ready || GetParent(host) != parent)
        return 4;

    ComPtr<ICoreWebView2> view;
    if (FAILED(controller->get_CoreWebView2(&view)) || !view)
        return 5;
    bool found = false;
    bool done = false;
    const auto domDeadline = GetTickCount64() + 35000;
    do
    {
        done = false;
        HRESULT hr = view->ExecuteScript(L"Boolean(document.querySelector('.market-catalog'))",
            Callback<ICoreWebView2ExecuteScriptCompletedHandler>(
                [&found, &done](HRESULT result, LPCWSTR value) -> HRESULT {
                    found = SUCCEEDED(result) && value && std::wcscmp(value, L"true") == 0;
                    done = true;
                    return S_OK;
                }).Get());
        if (FAILED(hr) || !PumpUntil(done, 3000))
            return 6;
        bool delay = false;
        if (!found)
            PumpUntil(delay, 150);
    } while (!found && GetTickCount64() < domDeadline);
    if (!found)
        return 7;

    RECT moved{28, 48, 728, 608};
    WebBrowser_Move(&moved);
    RECT actual{};
    if (FAILED(controller->get_Bounds(&actual)) || actual.right != 700 || actual.bottom != 560)
        return 8;
    WebBrowser_Hide();
    if (WebBrowser_IsVisible() || controller || (GetWindowLongPtrW(parent, GWL_STYLE) & WS_CLIPCHILDREN))
        return 9;
    WebBrowser_Cleanup();
    DestroyWindow(parent);
    std::puts("PASS: live catalogue DOM inside the parent window, cancel/reopen, resize, blocked foreign URL and clean close");
    return 0;
}
