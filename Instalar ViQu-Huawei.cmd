@echo off
rem ============================================================================================================
rem  INSTALADOR de ViQu-Huawei (Vigia de Quebrada, Huawei ICT Competition) para Windows 10/11.
rem  Detalle: ViQu-Huawei\INSTALACION.md
rem  Doble clic la primera vez, en un equipo sin nada instalado (despues de descargar el .zip de GitHub).
rem  Luego, para el uso diario: "Abrir ViQu-Huawei.exe".
rem  Instala la carpeta ViQu-Huawei (o la de VIQU_APP, si se define):
rem  entorno de Python propio (%LOCALAPPDATA%\ViQu-Huawei\venv) y, ademas, requirements-huawei.txt.
rem
rem  1. Revision previa: Windows de 64 bits, Internet, winget. Si falta algo, deja el enlace de descarga.
rem  2. Python 3.12+ (Python 3.13 con winget si falta), entorno en %LOCALAPPDATA%\ViQu-Huawei\venv (ViQu-Huawei\.venv es un
rem     enlace a esa carpeta) y TODAS las librerias de ViQu-Huawei\requirements.txt, descargadas de Internet.
rem  3. Revision completa (ViQu-Huawei\lanzador\verificar.py): librerias, espacio, puertos, paquete de datos, PostgreSQL.
rem  4. ViQu-Huawei\lanzador\instalar.py: credenciales al azar, PostgreSQL 17 (winget, si falta), usuario y bases
rem     viqu y viqu_prueba, historia procesada y modelo YA ENTRENADO. No entrena nada.
rem  Se puede repetir sin riesgo: lo que ya esta hecho no se repite. Con --sin-abrir no abre ViQu al terminar.
rem ============================================================================================================
setlocal
if not defined VIQU_APP set "VIQU_APP=ViQu-Huawei"
title %VIQU_APP% - instalacion
cd /d "%~dp0%VIQU_APP%" || (echo No se encuentra la carpeta %VIQU_APP% junto a este archivo. & pause & exit /b 1)
chcp 65001 >nul
set "LIBS=import psycopg, pandas, numpy, scipy, sklearn, xgboost, shap, fastapi, uvicorn, pyarrow, webview, RNS, cryptography, openpyxl"
if exist requirements-huawei.txt set "LIBS=%LIBS%, paho.mqtt, redis"
set "CORTO=%LOCALAPPDATA%\%VIQU_APP%\venv"
echo.
echo ==============================================================================
echo  Instalacion de %VIQU_APP% - Vigia de Quebrada  (detalle: %VIQU_APP%\INSTALACION.md)
echo ==============================================================================

echo.
echo Paso 1 de 4: revision previa
set "FALTA="
set "ES64="
if /i "%PROCESSOR_ARCHITECTURE%"=="AMD64" set "ES64=1"
if /i "%PROCESSOR_ARCHITEW6432%"=="AMD64" set "ES64=1"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "ES64=1"
if defined ES64 (
  echo       v Windows de 64 bits
) else (
  echo       x Windows de 64 bits: este equipo es de 32 bits y ViQu necesita 64 bits.
  set "FALTA=1"
)
powershell -NoProfile -Command "try { Invoke-WebRequest https://pypi.org/simple/pip/ -UseBasicParsing -TimeoutSec 20 -Method Head | Out-Null; exit 0 } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 goto :hay_red
if exist "%CORTO%\Scripts\python.exe" (
  echo       ! Internet: no responde pypi.org. Se sigue con lo ya instalado.
) else (
  echo       x Internet: no responde pypi.org y hay que descargar Python y las librerias.
  echo         Revisa la conexion o el proxy. Prueba abrir https://pypi.org en el navegador.
  set "FALTA=1"
)
goto :red_lista
:hay_red
echo       v Internet ^(pypi.org responde^)
:red_lista
where winget >nul 2>nul
if errorlevel 1 (
  echo       ! winget no esta: no se podra instalar Python ni PostgreSQL solo.
  echo         Instalalo ^(App Installer^): https://apps.microsoft.com/detail/9NBLGGH4NNS1
  echo         o instala a mano Python 3.13: https://www.python.org/downloads/windows/
  echo         y PostgreSQL 17: https://www.enterprisedb.com/downloads/postgres-postgresql-downloads
) else (
  echo       v winget
)
if defined FALTA goto :falta

rem Los archivos bajados de Internet quedan marcados y Windows puede bloquear los lanzadores: se quita esa marca.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Item -Path '%~dp0*.exe', '%~dp0*.cmd', '%~dp0%VIQU_APP%\*.exe' -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue" >nul 2>nul

echo.
echo Paso 2 de 4: Python y librerias (descargadas de Internet; unos minutos la primera vez)
rem Python por su ruta REAL: por la ruta larga del enlace .venv Windows no carga algunas DLL de las librerias.
set "PY="
if exist "%CORTO%\Scripts\python.exe" set "PY=%CORTO%\Scripts\python.exe"
if not defined PY if exist ".venv\Scripts\python.exe" set "PY=%CD%\.venv\Scripts\python.exe"
if defined PY "%PY%" -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul || set "PY="
if defined PY goto :enlace

call :buscar_python
if not defined BASE (
  echo       No se encontro Python 3.12 o superior: se instala Python 3.13 con winget.
  where winget >nul 2>nul || goto :sin_python
  winget install --id Python.Python.3.13 -e --scope user --accept-source-agreements --accept-package-agreements || goto :sin_python
  call :buscar_python
)
if not defined BASE (
  echo       Python quedo instalado, pero esta ventana aun no lo ve: cierrala y vuelve a ejecutar Instalar ViQu-Huawei.cmd.
  goto :falta
)
echo       Se crea el entorno de Python en %CORTO% ^(una sola vez^).
%BASE% -m venv "%CORTO%" || goto :falta
set "PY=%CORTO%\Scripts\python.exe"

:enlace
rem %VIQU_APP%\.venv apunta al entorno (lo usa "Abrir %VIQU_APP%.exe"). Si ya es una carpeta real con Python, se respeta.
if exist ".venv\Scripts\python.exe" goto :librerias
if exist ".venv" rmdir ".venv" 2>nul
if exist ".venv" (
  echo       x Hay una carpeta %VIQU_APP%\.venv incompleta: borrala y vuelve a ejecutar Instalar ViQu-Huawei.cmd.
  goto :falta
)
mklink /J ".venv" "%CORTO%" >nul || goto :falta

:librerias
"%PY%" -c "%LIBS%" >nul 2>nul && goto :py_listo
echo       Instalando las librerias de %VIQU_APP%\requirements.txt ...
"%PY%" -m pip install --upgrade pip -q
"%PY%" -m pip install -r requirements.txt || goto :pip_fallo
if exist requirements-huawei.txt "%PY%" -m pip install -r requirements-huawei.txt || goto :pip_fallo
"%PY%" -c "%LIBS%" || goto :pip_fallo
:py_listo
echo       v Python y librerias: %PY%

echo.
echo Paso 3 de 4: revision completa
"%PY%" -m lanzador.verificar
if errorlevel 1 goto :falta

echo.
echo Paso 4 de 4: credenciales, PostgreSQL, bases de datos, datos y modelo entrenado
"%PY%" -m lanzador.instalar
if errorlevel 1 goto :falta

echo.
echo Usuarios del visualizador ^(uno por rol, con clave al azar; si ya existen no se tocan^)
"%PY%" -m comun.usuarios crear-todos --archivo "datos\claves_iniciales.txt"
if errorlevel 1 echo       ! No se pudieron crear los usuarios: crealos en el iniciador ^(tarjeta Usuarios^).

echo.
if /i "%~1"=="--sin-abrir" (
  endlocal
  exit /b 0
)
echo Se abre %VIQU_APP%. Desde ahora usa "Abrir %VIQU_APP%.exe".
start "" "%CORTO%\Scripts\pythonw.exe" -m lanzador.iniciador
if not exist "%CORTO%\Scripts\pythonw.exe" start "" "%~dp0%VIQU_APP%\.venv\Scripts\pythonw.exe" -m lanzador.iniciador
timeout /t 5 >nul
endlocal
exit /b 0

:buscar_python
set "BASE="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "BASE=py -3"
if not defined BASE python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "BASE=python"
rem recien instalado con winget, el PATH de esta ventana aun no lo ve: se busca en la carpeta de instalacion
if not defined BASE if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set BASE="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
exit /b 0

:sin_python
echo       x No se pudo instalar Python. Instala Python 3.12 o superior desde https://www.python.org/downloads/windows/
echo         marcando "Add python.exe to PATH", y vuelve a ejecutar Instalar ViQu-Huawei.cmd.
goto :falta

:pip_fallo
echo       x pip no pudo instalar %VIQU_APP%\requirements.txt ^(mensaje arriba^). Revisa Internet y vuelve a intentarlo.
echo         Si Windows bloqueo una DLL ^(Smart App Control^), vuelve a ejecutar Instalar ViQu-Huawei.cmd.

:falta
echo.
echo La instalacion no termino. Resuelve lo marcado con x usando los enlaces de arriba y vuelve a ejecutar
echo Instalar ViQu-Huawei.cmd: lo que ya quedo hecho no se repite. ^(Ayuda: %VIQU_APP%\INSTALACION.md, "Si algo falla"^)
pause
endlocal
exit /b 1
