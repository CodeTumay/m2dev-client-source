@echo off
setlocal
set "MT2009_SOURCE=%~dp0"
"%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe" /nologo /target:winexe /optimize+ /win32icon:"%MT2009_SOURCE%Launcher.ico" /resource:"%MT2009_SOURCE%patcher-hero.png",Aervyron.PatcherHero /resource:"%MT2009_SOURCE%client-release-notes-origins.json",Origins.ReleaseNotes /reference:System.Net.Http.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /reference:System.Web.Extensions.dll /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /out:"%MT2009_SOURCE%Launcher.exe" "%MT2009_SOURCE%Launcher.cs" "%MT2009_SOURCE%ClientUpdater.cs" "%MT2009_SOURCE%LauncherSettings.cs" "%MT2009_SOURCE%LauncherDisplaySettings.cs"
exit /b %errorlevel%
