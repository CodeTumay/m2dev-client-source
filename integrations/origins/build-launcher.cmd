@echo off
setlocal
set "ORIGINS_SOURCE=%~dp0"
"%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe" /nologo /codepage:65001 /target:winexe /optimize+ /win32icon:"%ORIGINS_SOURCE%Launcher.ico" /resource:"%ORIGINS_SOURCE%patcher-hero.png",Aervyron.PatcherHero /resource:"%ORIGINS_SOURCE%origins-wordmark.png",Origins.Wordmark /resource:"%ORIGINS_SOURCE%client-release-notes-origins.json",Origins.ReleaseNotes /reference:System.Net.Http.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /reference:System.Web.Extensions.dll /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /out:"%ORIGINS_SOURCE%Launcher.exe" "%ORIGINS_SOURCE%Launcher.cs" "%ORIGINS_SOURCE%ClientUpdater.cs" "%ORIGINS_SOURCE%LauncherSettings.cs" "%ORIGINS_SOURCE%LauncherDisplaySettings.cs"
exit /b %errorlevel%
