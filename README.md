# BDSolutionsUSB

**BDSolutionsUSB** es una **base de datos de casos resueltos de memorias USB y microSD** pensada para el **diagnóstico rápido** de fallas comunes —sobre todo la **protección contra escritura**— y para llegar a la **reparación con las herramientas de firmware de los controladores**.

En la práctica responde tres preguntas: qué le pasa a la memoria, qué caso real se parece al que tienes delante y qué herramienta de firmware funcionó para repararlo. No es un flasheador automático: es la fuente de conocimiento y el flujo seguro que te lleva a la herramienta correcta.
Desarrollada por **Yasoft Soluciones Seguras**.

**Versión 2.2**

## ¿Qué aporta al técnico?

- **Diagnóstico rápido:** localiza en segundos casos iguales o parecidos por marca, controlador, Flash ID, capacidad o herramienta.
- **Fuente de casos resueltos:** cada ficha conserva la marca, el controlador, el Flash ID, la herramienta que funcionó y el resultado real.
- **Reparación con firmware:** identifica el controlador y te lleva a la herramienta de firmware del fabricante (MPTool y utilidades equivalentes) adecuada para esa memoria.
- **Criterio, no improvisación:** tips por familia de controlador, ranking de efectividad y checklist de seguridad antes de tocar el dispositivo.
- **Aprende de cada reparación:** los casos que registras alimentan las estadísticas y ayudan al siguiente técnico.

## Vista previa

<p align="center">
  <img src="./assets-bdsolutionsusb.png" alt="Interfaz de BDSolutionsUSB para soluciones por controlador" width="900">
</p>

## Novedades principales (v2.2)

- **Detección USB con ChipGenius en «Nuevo caso»:** el botón **Detectar USB con ChipGenius** lanza ChipGenius sobre la memoria conectada; cuando copias el informe (Ctrl+C) o lo guardas como `.txt` y pulsas **Leer informe**, la app lo interpreta y rellena el caso.
- **Relleno automático del caso:** marca, capacidad, controlador, controller number, Flash ID, nombre del NAND, herramienta sugerida y VID/PID, sin inventar datos. Los campos técnicos (controlador, controller number, Flash ID, nombre NAND, VID/PID) se actualizan con lo leído; marca, observaciones y herramienta escritas a mano se respetan.
- **Informe completo conservado:** el texto íntegro de ChipGenius se anexa a las Observaciones del caso con el rótulo `--- Informe ChipGenius ---`.
- **ChipGenius incluido en el paquete:** `herramientas\ChipGenius\ChipGenius.exe` (v4.20.1107) y `Chips.wdb` viajan en el portable y en el instalador. La app no eleva privilegios: ChipGenius solicita su propio UAC al abrirse.
- **Ruta configurable y respaldo:** si ChipGenius no está en la copia empaquetada se pide una vez el `.exe` y se guarda en `%LOCALAPPDATA%\BDSolutionsUSB\chipgenius.json`; si falta o falla, se usa la detección USB de Windows como respaldo.
- **Campos VID y PID editables** en el formulario de nuevo caso, guardados en la base de datos.
- Rendimiento del índice de herramientas (actualización incremental y escaneo de Firmware en segundo plano) y corrección del identificador de staging.

## Novedades principales (v2.1)

- Interfaz moderna en español, pensada para técnicos novatos y avanzados.
- Shell visual 2026: barra lateral, barra superior, paleta de comandos (Ctrl+K) y tema oscuro/claro.
- Asistente guiado de reparación (paso a paso) con checklist de seguridad y respaldo previo obligatorio de `datos.bin`.
- Repositorio local de firmware/herramientas anclado por Volume GUID (sin depender de la letra de unidad).
- Índice local de herramientas con búsqueda por nombre, familia/carpeta y SHA-256.
- Staging por caso y registro de reparaciones en `reparaciones.jsonl`.
- Ranking de efectividad por herramienta/controlador (Wilson 95%, mínimo 5 casos concluidos).
- Catálogo de marcas y pestaña de firmware integrados.
- Parser ChipGenius mejorado: captura VID/PID y normaliza Flash ID.
- Modo seguro: la app **prepara** herramientas (carpeta/staging/SHA-256/abrir carpeta) pero **no flashea ni ejecuta automáticamente** MPTools.

## Seguridad operativa

- Antes de cualquier escritura, la app exige respaldo de `datos.bin`.
- Los datos de trabajo se guardan en `%LOCALAPPDATA%\BDSolutionsUSB`.
- El flujo de reparación es asistido: preparar, revisar, ejecutar manualmente la herramienta del fabricante cuando corresponda.
- No se elevan privilegios ni se envían clics automáticos a herramientas externas.

## Requisitos (modo desarrollo)

- Windows
- Python 3.8+
- PyQt5

## Ejecución

```powershell
# App principal (recomendada)
python app.py

# App alternativa tkinter
python app_tk.py
```

## Estructura de datos (runtime)

En `%LOCALAPPDATA%\BDSolutionsUSB`:

- `datos.bin` (base de datos cifrada)
- `preferencias.json`
- `repositorio.json` (anclaje del repositorio)
- `indice_herramientas.json` / `mapeos.json`
- `reparaciones.jsonl`
- `chipgenius.json` (ruta de ChipGenius elegida por el usuario, si hace falta)
- `staging\<caso>\`

## Repositorio de firmware

La app puede indexar un repositorio local (por ejemplo `H:\FIXUSB\Firmware por Marcas\`) y preparar herramientas en modo seguro:

- anclaje por Volume GUID + ruta relativa + marcador `.bdsolutions_root`
- cálculo de SHA-256 al preparar
- apertura de carpeta / lanzamiento con directorio de trabajo correcto
- sin flasheo automático

## Licencia

- **Precio:** 500 CUP
- **Tarjeta:** 9238-1299-7843-7335
- **Confirmación:** 52980404
- **Marca:** Yasoft Soluciones Seguras

## Pruebas de desarrollo

```powershell
$env:PYTHONPATH="H:\FIXUSB\BDSolutionsUSB"
python -B _devtest\test_import_txt.py
python -B _devtest\test_chipgenius.py
python -B _devtest\test_gui.py
```

## Empaquetado

- Ejecutable PyInstaller: `BDSolutionsUSB.spec` (salida `dist\BDSolutionsUSB\BDSolutionsUSB.exe`)
- `python build_portable.py` copia `LEEME.html`, `LICENSE` y `herramientas\` (ChipGenius) dentro de `dist\BDSolutionsUSB\`, genera el ZIP portable y compila el instalador con Inno Setup (`installer.iss`, salida `installer_output\BDSolutionsUSB_Setup_2.2.exe`).
- El instalador empaqueta todo `dist\BDSolutionsUSB\`, incluida la carpeta `herramientas\ChipGenius\`.

## Soporte

Desarrollado por **Yasoft Soluciones Seguras**. Para soporte o activación de licencia, utiliza los canales indicados dentro de la aplicación.
