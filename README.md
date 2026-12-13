# BDSolutionsUSB

**BDSolutionsUSB** — App de escritorio para diagnóstico y reparación de memorias USB y microSD con protección contra escritura.
Desarrollado por **Yasoft Soluciones Seguras**.

Versión **2.0** — Cambio de marca (BDRepairUSB → BDSolutionsUSB).

<p align="center">
  <img src="./full.png" alt="Interfaz principal de BDSolutionsUSB" width="100%">
</p>

## ¿Qué hace?

- Registra casos de memorias USB/microSD con marca, capacidad, controlador, Flash ID, herramienta usada y estado.
- Busca y filtra casos por marca, controlador, Flash ID, herramienta, estado o texto libre.
- Exporta resultados a CSV y genera copias de seguridad de la base de datos.
- Importa soluciones desde archivos TXT.
- Asistente de IA local para sugerencias de reparación (requiere licencia).
- Gestión de clientes que traen memorias a reparar.
- Catálogo de herramientas con detección automática de nuevas versiones desde índices públicos.

## Requisitos

- Python 3.8+
- PyQt5 (para la app principal `app.py`)
- tkinter (para la app alternativa `app_tk.py`, no requiere instalación extra)
- sqlite3 (incluido en Python estándar)

## Ejecución

### Modo desarrollo

```bash
# App Qt (recomendada)
python app.py

# App tkinter (sin dependencias externas)
python app_tk.py
```

### Ejecutable empaquetado

En la carpeta `dist/` encontrarás:

- `BDSolutionsUSB.exe` — ejecutable autónomo (PyInstaller, versión portable)
- `BDSolutionsUSB.zip` — paquete para distribución
- `datos.bin` — base de datos cifrada (se regenera automáticamente si falta)

### Instalación con el instalador (Inno Setup)

El instalador se genera compilando `installer.iss` con Inno Setup Compiler (`iscc`):

```powershell
iscc installer.iss
```

Esto crea `installer_output\BDSolutionsUSB_Setup_2.0.exe`. El instalador:

- Instala en `%LOCALAPPDATA%\Programs\BDSolutionsUSB` (no requiere permisos de administrador)
- Crea carpeta de datos en `%LOCALAPPDATA%\BDSolutionsUSB\`
- Migrará automáticamente `datos.bin` viejo si existe junto al `.exe`
- Crea acceso directo en el menú Inicio (y opcionalmente en el escritorio)
- El desinstalador elimina los respaldos `.bak` antiguos

### Ejecutable portable (sin instalación)

Si no instalas Inno Setup, puedes usar directamente `dist\BDSolutionsUSB.exe` como aplicación portable: copia la carpeta `dist/` completa a cualquier ubicación y ejecuta el `.exe`. La base de datos cifrada se guardará en `%LOCALAPPDATA%\BDSolutionsUSB\datos.bin`.

### Dependencia opcional para exportación a Excel

La exportación a Excel (`.xlsx`) requiere **openpyxl**. Si usas el ejecutable empaquetado, ya está incluido. En modo desarrollo, instálalo con:

```bash
pip install openpyxl
```

## ⚠️ IMPORTANTE: Respaldo de la base de datos cifrada

**Antes de hacer cualquier cambio en la base de datos (agregar, editar o eliminar casos, herramientas, clientes, importar TXT, aplicar tips), guarda una copia de seguridad del archivo cifrado `datos.bin`.**

La aplicación te lo recordará automáticamente:

1. Al iniciar, si existe `datos.bin`, verás un aviso en la barra de estado: **"AVISO: copia datos.bin antes de hacer cambios en la base."**
2. Antes de cualquier operación de escritura, la aplicación te pedirá crear una copia de seguridad automática (`datos.bin.bak.YYYYMMDD_HHMMSS`) junto al ejecutable.
3. Si cancelas el respaldo, la operación se bloquea y no se guarda nada.

Si algo sale mal, puedes restaurar tu copia `.bak` copiándola sobre `datos.bin`.

## Licencia de pago

La consulta de la base de datos es **gratuita**. Las siguientes funciones requieren licencia de pago (500 CUP):

| Función | Descripción |
|---------|-------------|
| txt | Importar soluciones desde TXT |
| csv | Exportar resultados a CSV |
| xlsx | Exportar a Excel |
| pdf | Informe PDF de un caso |
| bd | Copia completa de la base de datos |
| chat | Asistente con inteligencia artificial |

### Cómo comprar

1. Realiza una transferencia de **500 CUP** a la tarjeta **9238-1299-7843-7335**
2. Confirma el pago al celular **52980404** con tu nombre, carnet y fecha
3. Recibirás un archivo de licencia (texto que empieza por `BDSolutionsUSB-2-`)
4. En la aplicación, ve a **Sistema → Licencia...**, pega la licencia o selecciona el fichero `.lic` y guárdala

La licencia se emite por 30, 90 o 365 días y queda ligada a tu equipo.

## Estructura del proyecto

```
BDSolutionsUSB/
├── app.py              # App principal (PyQt5)
├── app_tk.py           # App alternativa (tkinter)
├── nucleo.py           # Lógica de datos compartida (DB, tips, familias)
├── fuentes.py          # Descubrimiento de herramientas nuevas
├── asistente.py        # Asistente de IA local
├── licencia.py         # Control de licencia de pago
├── preferencias.py     # Preferencias de usuario
├── detector_usb.py     # Detector de unidades USB
├── dbusb.db            # Base de datos de desarrollo (500 casos)
├── dbusb.py            # Script de consola original (referencia)
├── generar_licencia.py # Generador interno de licencias (no se reparte)
├── BDSolutionsUSB.spec    # Especificación de PyInstaller
├── requirements.txt    # Dependencias de Python
├── dist/               # Build empaquetado (.exe, .zip, datos.bin)├── iconos/             # Iconos de la aplicación
└── _devtest/           # Tests de desarrollo (14 suites)
```

## Base de datos

La base de datos (`dbusb.db` en desarrollo, `datos.bin` cifrado en el ejecutable) contiene:

- **soluciones**: casos de reparación (marca, capacidad, controlador, Flash ID, herramienta, estado, observaciones)
- **herramientas**: catálogo de herramientas de reparación
- **marcas**: marcas de memorias con país de origen y confiabilidad
- **cliente**: clientes que traen memorias a reparar

**Cifrado:** `datos.bin` usa ofuscación XOR + zlib con cabecera `BDRUSB\x1a\x00`. Es ofuscación para evitar copia trivial, **no es cifrado criptográfico fuerte**. No confíes en él como única medida de seguridad: los respaldos automáticos `.bak` que crea la aplicación son tu verdadera garantía de recuperación.

## Nota de seguridad del cifrado

La base de datos cifrada (`datos.bin`) se protege con ofuscación XOR+zlib usando una clave fija incluida en el código. Esto impide que un usuario casual abra el archivo como una base SQLite normal, pero **no resiste un análisis criptográfico determinado**. Por eso:

1. La aplicación crea automáticamente respaldos `.bak.YYYYMMDD_HHMMSS` antes de cada cambio.
2. Si algo sale mal, restaura manualmente el `.bak` más reciente sobre `datos.bin`.
3. No almacenes datos sensibles de terceros sin evaluar este límite de seguridad.


## Tests

Los tests de desarrollo están en `_devtest/`. Se ejecutan con:

```powershell
$env:PYTHONIOENCODING="utf-8"
$env:QT_QPA_PLATFORM="offscreen"
python _devtest/test_gui.py   # (y los demás test_*.py)
```

O todos juntos:

```powershell
powershell -ExecutionPolicy Bypass -File _devtest/run_tests.ps1
```

## Soporte

Desarrollado por Yasoft Soluciones Seguras. Para soporte técnico o compras de licencia, contacta mediante los canales indicados en la aplicación.
