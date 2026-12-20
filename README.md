# BDSolutionsUSB

**BDSolutionsUSB** es una aplicación de escritorio para diagnóstico y reparación de memorias USB y microSD, con enfoque en casos de protección contra escritura y recuperación guiada.
Desarrollada por **Yasoft Soluciones Seguras**.

**Versión 2.1**

## Vista previa

<p align="center">
  <img src="./assets-bdsolutionsusb.png" alt="Interfaz de BDSolutionsUSB para soluciones por controlador" width="900">
</p>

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
python -B _devtest\test_gui.py
```

## Empaquetado

- Ejecutable PyInstaller: `BDSolutionsUSB.spec` (salida `BDSolutionsUSB.exe`)
- Instalador Inno Setup: `installer.iss`

## Soporte

Desarrollado por **Yasoft Soluciones Seguras**. Para soporte o activación de licencia, utiliza los canales indicados dentro de la aplicación.
