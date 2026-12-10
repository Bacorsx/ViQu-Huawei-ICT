# Instalación de ViQu-Huawei

ViQu-Huawei (la versión para Huawei ICT Competition) se instala en un equipo **sin nada instalado**: el instalador descarga Python, las librerías y PostgreSQL, crea
la base y carga la historia procesada y el modelo **ya entrenado**. No hace falta Node: el visualizador compilado
(`frontend/dist`) viene en el repositorio. Además del modelo principal trae el **modelo de borde** ya entrenado
(`paquete/datos/modelos/borde`: `borde.npz`, `borde.mindir` y sus métricas) y sus datos de entrenamiento
(`paquete/datos/borde_export/borde_entrenamiento.parquet`), para repetir la validación sin la base de datos.

Puede convivir con ViQu en el mismo equipo: usa su propio entorno de Python (`%LOCALAPPDATA%\ViQu-Huawei\venv`),
su propio usuario de PostgreSQL (`vigia_huawei`) y sus propias bases (`viqu_huawei`, `viqu_huawei_prueba`).
Guía corta en inglés para el jurado: [REPRODUCE_EN.md](REPRODUCE_EN.md).

## Requisitos del equipo

| | Windows | Linux |
|---|---|---|
| Sistema | Windows 10 u 11 de 64 bits | x86_64 o aarch64 (Ubuntu, Debian, Fedora, openSUSE, Arch…) |
| Internet | Solo la primera vez (Python, librerías y PostgreSQL) | Igual |
| Permisos | Administrador una vez (instalar PostgreSQL) | `sudo` (paquetes del sistema y usuario de la base) |
| Espacio | 2 GB libres | 2 GB libres |
| Otros | `winget` (viene con Windows 11; en Windows 10, «App Installer») | — |

## Pasos

1. Descargar la rama `ViQu-Huawei-competencia` de GitHub (botón **Code → Download ZIP**, o
   `git clone --branch ViQu-Huawei-competencia …`) y descomprimir en
   una carpeta propia, por ejemplo `Documentos`.
2. **Windows:** doble clic en `Instalar ViQu-Huawei.cmd` (en la raíz).
   **Linux:** `./instalar_huawei.sh`.
3. Uso diario: **Windows:** `Abrir ViQu-Huawei.exe`. **Linux:** `./abrir_huawei.sh`.

El instalador se puede repetir sin riesgo: lo que ya quedó hecho no se repite.

## Qué hace el instalador

| Paso | Windows (`Instalar ViQu-Huawei.cmd`) | Linux (`instalar_huawei.sh`) |
|---|---|---|
| 1. Revisión previa | 64 bits, Internet, `winget` | Arquitectura, Internet, `sudo`, gestor de paquetes |
| 2. Python y librerías | Python ≥ 3.12 (si falta, Python 3.13 con `winget`); entorno en `%LOCALAPPDATA%\ViQu-Huawei\venv` y `ViQu-Huawei\.venv` como enlace; `pip install -r requirements.txt` y `requirements-huawei.txt` | Python ≥ 3.12 del sistema (si falta, 3.13 con `uv`); entorno en `ViQu-Huawei/.venv` (`lanzador/preparar_python.sh`) |
| 3. Revisión completa | `python -m lanzador.verificar`: librerías, espacio, permisos, puertos solo en 127.0.0.1, paquete de datos, PostgreSQL | Igual |
| 4. Instalación | `python -m lanzador.instalar`: `credenciales.json` con claves al azar; PostgreSQL 17 con `winget`; usuario `vigia_huawei` y bases `viqu_huawei` y `viqu_huawei_prueba`; historia procesada (`paquete/base`), modelo entrenado (`paquete/modelos`) y modelo de borde con sus datos (`paquete/datos` → `datos/`); migraciones | Igual, con el PostgreSQL de la distribución |

El entorno de Python va en una ruta corta en Windows porque algunas librerías superan el límite de 260 caracteres
si la carpeta se descomprimió en una ruta larga.

`credenciales.json` se crea en el equipo y **no se sube a git** (guía: [docs/CREDENCIALES.md](docs/CREDENCIALES.md)).

## Si algo falla

El instalador se detiene antes de instalar si falta algo: lo marca con **✗**, dice cómo resolverlo y deja el enlace de
descarga. Se resuelve y se vuelve a ejecutar el instalador; lo que ya quedó hecho no se repite. Para revisar el equipo
en cualquier momento, dentro de `ViQu-Huawei/`: `.venv\Scripts\python -m lanzador.verificar` (Linux:
`.venv/bin/python -m lanzador.verificar`).

### Al descargar

| Qué pasa | Qué hacer |
|---|---|
| Windows avisa «Windows protegió su PC» al abrir `Instalar ViQu-Huawei.cmd` | **Más información → Ejecutar de todas formas**. Después, el instalador quita la marca de «descargado de Internet» a los demás archivos |
| `Permission denied` al ejecutar `./instalar_huawei.sh` o `./abrir_huawei.sh` (Linux) | El .zip no guarda el permiso de ejecución: `bash instalar_huawei.sh` y `bash abrir_huawei.sh` |
| `No se encuentra la carpeta ViQu-Huawei junto a este archivo` | `Instalar ViQu-Huawei.cmd` debe estar al lado de la carpeta `ViQu-Huawei`: descomprimir el .zip completo sin mover nada |
| El proyecto quedó dentro de OneDrive o en una ruta muy larga | Funciona, pero conviene una carpeta local corta, como `C:\ViQu` o `Documentos` |

### Paso 1 · Revisión previa

| Mensaje | Qué hacer |
|---|---|
| `x Windows de 64 bits` | ViQu no funciona en Windows de 32 bits |
| `x Internet: no responde pypi.org` | Revisar la conexión o el proxy (abrir https://pypi.org en el navegador). Internet solo hace falta la primera vez |
| `! winget no esta` | Instalar «App Installer» (https://apps.microsoft.com/detail/9NBLGGH4NNS1), o instalar a mano Python 3.13 (https://www.python.org/downloads/windows/) y PostgreSQL 17 (https://www.enterprisedb.com/downloads/postgres-postgresql-downloads) |
| `no hay sudo` (Linux) | Pedir permiso de administrador a quien administra el equipo, o instalar PostgreSQL por cuenta propia antes |

### Paso 2 · Python y librerías

| Mensaje | Qué hacer |
|---|---|
| `Python quedo instalado, pero esta ventana aun no lo ve` | Cerrar la ventana y volver a ejecutar `Instalar ViQu-Huawei.cmd` |
| `x No se pudo instalar Python` | Instalar Python 3.12 o superior desde https://www.python.org/downloads/windows/ marcando **«Add python.exe to PATH»** y volver a ejecutar |
| `x Hay una carpeta ViQu\.venv incompleta` | Borrar la carpeta `ViQu\.venv` (es solo un enlace al entorno) y volver a ejecutar |
| `x pip no pudo instalar ViQu\requirements.txt` | Leer el mensaje de arriba: casi siempre es la conexión o un proxy. Volver a ejecutar continúa donde quedó. Si Windows bloqueó una DLL (Smart App Control), volver a ejecutar |
| `WinError 206` o «el nombre del archivo es demasiado largo» | No debería pasar (el entorno va en `%LOCALAPPDATA%\ViQu-Huawei\venv`). Si aparece, borrar `ViQu-Huawei\.venv` y `%LOCALAPPDATA%\ViQu-Huawei\venv` y volver a ejecutar |
| Linux: no hay Python 3.12 o superior | El instalador descarga Python 3.13 con `uv`, sin tocar el del sistema. Si eso falla: https://docs.astral.sh/uv/getting-started/installation/ |

### Paso 3 · Revisión completa (`lanzador.verificar`)

| Mensaje | Qué hacer |
|---|---|
| `✗ Librerías de Python: faltan o no cargan` | Volver a ejecutar el instalador |
| `✗ Espacio en disco` | Liberar espacio: se necesitan 2 GB |
| `✗ Permiso de escritura` | Descomprimir en una carpeta propia (por ejemplo `Documentos`), no en «Archivos de programa» |
| `✗ Datos y modelo entrenado: faltan …` o `el paquete está dañado` | Volver a descargar la rama `ViQu-Huawei-competencia` completa |
| `✗ Visualizador compilado: falta frontend/dist` | Volver a descargar la rama completa: el visualizador compilado viene en el repositorio |
| `✗ Puertos de ViQu solo en este equipo: escuchan hacia la red` | PostgreSQL está abierto a la red: en `postgresql.conf`, `listen_addresses = 'localhost'`, y reiniciar el servicio |
| `⚠ Puerto del servidor ViQu (8000): ocupado` | Quizás ViQu ya está abierto. Si no, ViQu usa el siguiente puerto libre |
| `⚠ CEAZA-Met: el servicio no responde` | No impide instalar: solo el modo 1:1 con CEAZA queda con la última lectura |

### Paso 4 · Credenciales, PostgreSQL y bases

| Mensaje | Qué hacer |
|---|---|
| `winget terminó … pero no aparece el servicio de PostgreSQL` | Probablemente se rechazó el permiso de administrador: volver a ejecutar y aceptar |
| `No está winget para instalar PostgreSQL` | Instalar PostgreSQL 17 a mano (enlace del mensaje), con el servicio `postgresql-17`, y poner su clave en `credenciales.json → postgres.superusuario_clave` |
| `Falta la clave del superusuario` o `No se pudo entrar como superusuario «postgres»` | PostgreSQL ya estaba instalado: poner la clave de `postgres` (la que se eligió al instalarlo) en `ViQu\credenciales.json → postgres.superusuario_clave` y volver a ejecutar |
| `PostgreSQL está instalado pero no responde` (Linux) | `sudo systemctl start postgresql` (o `sudo service postgresql start`) y volver a ejecutar |
| `postgres.url_prueba apunta a la misma base que postgres.url` | Corregir `credenciales.json`: la base de prueba debe ser otra (por ejemplo `viqu_huawei_prueba`) |
| `La base no tiene la historia procesada pero sí datos históricos cargados a mano` | El instalador no pisa esos datos: borrar la base `viqu_huawei` y volver a ejecutar, o generar la historia con `python -m central.pipeline historia` (~25 min) |
| `El paquete de datos está dañado` o `Faltan partes del paquete` | Volver a descargar el repositorio |
|`Error de direccionamiento de PostgreSQL`|Modificar en ...PostgreSQL\17\data: el archivo postgresql.conf y remplazar en # - Connection Settings -
` listen_addresses = 'localhost'# (antes '*')` y despues reiniciar el servicio de PostgreSQL|

### Al abrir ViQu

| Qué pasa | Qué hacer |
|---|---|
| `Abrir ViQu-Huawei.exe` no abre o avisa que no encuentra Python | ViQu-Huawei aún no está instalado en ese equipo: ejecutar `Instalar ViQu-Huawei.cmd` |
| Windows bloquea `Abrir ViQu-Huawei.exe` (SmartScreen o Smart App Control) | Abrir ViQu-Huawei desde una terminal en `ViQu-Huawei\`: `.venv\Scripts\python -m lanzador.iniciador` |
| La ventana del iniciador no aparece (Windows 10 sin WebView2) | Instalar «WebView2 Runtime» (https://developer.microsoft.com/microsoft-edge/webview2/) o abrir en el navegador: `.venv\Scripts\python -m lanzador.iniciador --navegador` |
| «ViQu no pudo iniciar el servidor» | PostgreSQL está detenido. Windows: iniciar el servicio `postgresql-17` en «Servicios». Linux: `sudo systemctl start postgresql` |
| Linux: se abre en el navegador y no en una ventana | Es lo esperado sin GTK ni Qt para Python. Para la ventana propia (opcional): `ViQu/.venv/bin/pip install "pywebview[qt]"` |
| La página dice «Falta compilar el visualizador» | Falta `frontend/dist`: volver a descargar la rama completa |
| «DATO VIEJO» o estaciones grises recién instalado | Es lo normal: la historia cargada es de fechas antiguas. Pulsar **Iniciar corrida** en el iniciador |

Problemas mientras se usa la aplicación (sesión, roles, mapa): [manual de usuario §7](docs/ingenieria/05_MANUAL_USUARIO.md).

## Desinstalar

**Windows**

1. Apagar ViQu con el botón **Apagar ViQu** del iniciador.
2. Borrar la carpeta del proyecto y `%LOCALAPPDATA%\ViQu-Huawei`.
3. Si PostgreSQL se instaló solo para ViQu, desinstalarlo desde «Aplicaciones instaladas» («PostgreSQL 17»). Si no,
   borrar solo las bases: `DROP DATABASE viqu_huawei; DROP DATABASE viqu_huawei_prueba; DROP ROLE vigia_huawei;`
4. Python 3.13 se desinstala desde «Aplicaciones instaladas», si no lo usa otro programa.

**Linux**

1. Apagar ViQu desde `ViQu/`: `.venv/bin/python -m lanzador.servicio detener`.
2. Borrar la carpeta del proyecto.
3. Bases y usuario: `sudo -u postgres psql -c "DROP DATABASE viqu_huawei" -c "DROP DATABASE viqu_huawei_prueba" -c "DROP ROLE vigia_huawei"`.
4. Si PostgreSQL se instaló solo para ViQu: `sudo apt remove postgresql` (o `dnf`, `zypper`, `pacman`).
5. Si se usó uv: `rm -rf ~/.local/bin/uv ~/.local/bin/uvx ~/.local/share/uv`.

## Desarrollo

Para cambiar el visualizador hace falta Node: `cd frontend && npm install && npm run build`. El resultado
(`frontend/dist`) se sube al repositorio para que instalar siga sin exigir Node.
