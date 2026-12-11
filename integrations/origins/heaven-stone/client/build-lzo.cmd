@echo off
setlocal
call "D:\CodexBuild\VS2022BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "PROTOLIB=D:\CodexBuild\mt2009-aervyron\mt2009 - FULL SOURCE\Source\Extern"
pushd "%~dp0"
cl /nologo /std:c++17 /EHsc /O2 /I"%PROTOLIB%\include" lzo-file.cpp /link "%PROTOLIB%\lib\lzo2.lib"
exit /b %errorlevel%
