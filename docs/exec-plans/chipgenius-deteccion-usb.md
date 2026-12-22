---
status: completed
created: 2026-12-22
updated: 2026-12-22
---

## Goal
Que al crear un caso nuevo, el botón de detección lea la memoria conectada desde **ChipGenius** (no solo desde las API de Windows) y rellene el caso con todo lo que ChipGenius muestre del medio extraíble —marca, capacidad, controlador, controller part-number, Flash ID, nombre del NAND, herramienta sugerida y VID/PID— sin inventar datos.

## Contexto actual (punto de partida)
- `app.py` → `AddDialog` (~590-697): formulario de «Nuevo caso» con marca, capacidad, controlador, controller_number, flash_id_code, flash_ide_name, herramienta, observaciones y estado. El botón «Detectar USB» llama a `detector_usb.listar_usb_extraibles()` (API de Windows, solo lectura). `datos_para_formulario()` nunca trae Flash ID real (Windows no lo expone) y `_aplicar_usb()` solo rellena campos vacíos.
- `detector_usb.py`: lee letra, etiqueta, capacidad y VID/PID por SetupAPI y deduce la familia de controlador; admite un `chips.json` opcional en `%LOCALAPPDATA%\BDSolutionsUSB\`.
- `nucleo.py` ya tiene el parser de informes ChipGenius (`_leer_chipgenius`, `extraer_vid_pid`, `partir_flash_id`, `_FIRMA_CHIPGENIUS`), usado hoy por la importación TXT.
- `AddDialog.data()` devuelve solo `CAMPOS` + estado; `vid`/`pid` existen en la tabla `soluciones` y en `COLUMNAS_TXT`, pero el diálogo no los captura.
- No hay `ChipGenius.exe` en el repo. El catálogo de herramientas lo lista (v4.21, categoría Diagnóstico) sin ruta de ejecutable.
- `_devtest/test_gui.py` (~1347-1455) prueba el botón actual simulando `detector_usb.listar_usb_extraibles`.
- `_devtest/test_i18n_keys.py` exige que toda clave `idioma.t("...")` exista en `idiomas/es.json`.

## Scope
### In scope
- Localizar/registrar la ruta de ChipGenius de forma configurable, sin recompilar y sin elevar privilegios.
- Obtener de ChipGenius la lectura del medio extraíble conectado (solo lectura, sin escribir en la unidad, sin lanzar MPTools ni simular clics sobre herramientas de flasheo).
- Interpretar el informe de ChipGenius y rellenar los campos del caso nuevo (marca, capacidad, controlador, controller_number, flash_id_code, flash_ide_name, herramienta sugerida, vid/pid).
- Mostrar en el diálogo el resultado: qué se rellenó, qué quedó «por verificar», ChipGenius ausente, sin memoria, varias memorias.
- Conservar el informe completo de ChipGenius en el caso según la decisión de Q4.
- Textos nuevos en `idiomas/es.json` (tema oscuro existente) y pruebas actualizadas.

### Out of scope
- Flashear, formatear o escribir en la memoria; ejecutar o automatizar MPTools.
- Elevar privilegios, instalar drivers o instalar ChipGenius por el usuario.
- Empaquetar `ChipGenius.exe` en el instalador/portable (Q1: SÍ se empaqueta; ver Bloque 1 y build_portable.py).
- Cambiar el flujo de importación TXT (que ya usa el parser ChipGenius) más allá de no romperlo.
- `app_tk.py` (interfaz tkinter) (Q8: solo `app.py`).
- Detección USB en otras pantallas (pestaña Firmware, wizard) y migración de casos existentes.

## Building blocks
- [x] Bloque 1: ChipGenius localizable y configurable
  - La app resuelve la ruta de `ChipGenius.exe`: búsqueda automática en rutas habituales y ruta configurable guardada en la carpeta de datos del usuario (patrón de `chips.json`); si no aparece, pide elegir el `.exe` y recuerda la ruta.
  - Done when: con un `ChipGenius.exe` en ruta conocida la app lo resuelve sin preguntar; sin él, el botón pide la ruta una vez y la guarda; prueba con ruta simulada cubre ambos casos.
- [x] Bloque 2: Captura de la lectura de ChipGenius del medio extraíble
  - Obtiene el texto íntegro del informe que ChipGenius muestra para la memoria conectada, con el método que se decida en Q2. La UI no se congela mientras ChipGenius escanea (patrón de worker en segundo plano ya usado en `app.py`).
  - Done when: con una memoria conectada el botón obtiene todas las líneas del informe (no solo los campos conocidos); con varias memorias se puede elegir cuál; sin memorias hay aviso claro; si ChipGenius falta o falla hay aviso claro sin caída.
  - Depends on: Bloque 1, Q2.
- [x] Bloque 3: Interpretación del informe → campos del caso
  - Reutilizar/ampliar el parser ChipGenius de `nucleo.py` para extraer: marca (Device Vendor / etiqueta), capacidad, controlador (Controller Vendor), controller_number (Controller Part-Number), flash_id_code, flash_ide_name (nombre del NAND), herramienta sugerida derivada del controlador (marcada «por verificar»), vid y pid. Lo que ChipGenius no muestre queda vacío; nunca se inventa.
  - Done when: con un informe real de ChipGenius (de ejemplo, guardado en `_devtest`) el mapeo produce exactamente los campos esperados y deja vacíos los ausentes; hay pruebas con un informe con Flash ID + capacidad y otro sin Flash ID.
- [x] Bloque 4: Diálogo «Nuevo caso» con ChipGenius como fuente
  - El botón del diálogo usa la lectura de ChipGenius como fuente de detección; el aviso muestra lo detectado y lo «por verificar»; se aplica la política de sobrescritura de Q3; si Q7 lo confirma, el diálogo muestra y guarda vid/pid.
  - Done when: en el smoke test GUI (`test_gui.py` actualizado) un ChipGenius simulado rellena los campos esperados al pulsar el botón y el caso guardado los contiene; sin ChipGenius aparece el error correspondiente; `test_gui.py` en verde.
  - Depends on: Bloque 2, Bloque 3.
- [x] Bloque 5: Conservar el informe completo en el caso
  - «Todo lo que muestre ChipGenius» queda recuperable desde el caso creado, según Q4 (observaciones o campo/columna nueva con su impacto en esquema, exportaciones, ficha y tests).
  - Done when: tras guardar un caso creado con ChipGenius el informe íntegro se puede recuperar; si se elige columna nueva, migración y exportaciones actualizadas y probadas.
  - Depends on: Bloque 4, Q4.
- [x] Bloque 6: Textos, pruebas y regresión
  - Claves nuevas en `idiomas/es.json`, pruebas de parser/captura simulada, y `py_compile` + `test_gui.py` + `test_i18n_keys.py` + `test_detector_usb.py` en verde; el flujo de importación TXT que usa el parser ChipGenius sigue pasando.
  - Done when: `test_i18n_keys.py` pasa sin claves huérfanas; la suite listada pasa en verde; no hay regresión en importación TXT.
  - Depends on: Bloque 4 (y Bloque 5 si aplica).

## Open questions
- **Q1 — Ubicación y empaquetado de ChipGenius.exe.** ¿Dónde está instalado en los equipos donde se usará (y en el tuyo)? ¿Se empaqueta en instalador/portable o se instala aparte y la app solo guarda la ruta? *Responde: usuario (o team-lead revisando el disco).* Propuesta por defecto: no empaquetar; ruta configurable con selección la primera vez.
- **Q2 — Cómo se captura la salida de ChipGenius.** Es una herramienta GUI sin CLI documentada; hay que verificar en la versión concreta si tiene «guardar/copiar informe» o alguna opción de línea de comandos. Caminos: (a) lanzarla y leer el texto de sus controles con API de Windows (automático, frágil entre versiones); (b) lanzarla y que el usuario guarde/copie el informe y la app lo lea de archivo/portapapeles (robusto, un paso manual); (c) híbrido. *Responde: team-lead (spike sobre el ejecutable real) + usuario elige.* Condiciona B2 y B4.
- **Q3 — Política de sobrescritura.** Hoy solo se rellenan campos vacíos. ¿ChipGenius debe sobrescribir siempre los campos técnicos (controlador, controller_number, flash_id_code, flash_ide_name) o seguir respetando lo ya escrito? *Responde: usuario.* Propuesta por defecto: sobrescribir técnicos con lo leído; respetar marca y observaciones escritas a mano.
- **Q4 — Dónde guardar el informe completo.** ¿En `observaciones` (ya viaja en exportaciones/importación) o en columna/campo nuevo (p. ej. `informe_chipgenius`), que obliga a tocar esquema, exportaciones, ficha y tests? *Responde: usuario + team-lead (impacto).* Propuesta por defecto: `observaciones` si no se quiere tocar esquema.
- **Q5 — Respaldo sin ChipGenius.** Si ChipGenius no está o falla, ¿el botón sigue usando la detección actual por API de Windows (Flash ID «por verificar») o muestra solo el error? *Responde: usuario.* Propuesta por defecto: mantener la detección Windows como respaldo, avisándolo.
- **Q6 — Varias memorias y mapeo con la letra de unidad.** ChipGenius puede listar varios dispositivos USB; hay que definir cómo se identifica el que corresponde al medio extraíble elegido (letra, etiqueta, capacidad, número de serie) y qué hacer con varios conectados. *Responde: team-lead (spike) + usuario.*
- **Q7 — VID/PID en el formulario.** La tabla tiene `vid` y `pid` y el parser las extrae, pero «Nuevo caso» no las muestra ni guarda hoy. ¿Se añaden al formulario para que se guarden con el caso? *Responde: usuario.* Propuesta por defecto: mostrarlas editables y guardarlas.
- **Q8 — Alcance de UI.** ¿Solo `app.py` (PyQt5, la del ejecutable) o también `app_tk.py`? *Responde: usuario.* Propuesta por defecto: solo `app.py`; `app_tk.py` fuera de alcance.

## Respuestas del usuario (2026-12-22)
- **Q1**: «Empaquetarlo en el instalador». Se incluye `ChipGenius.exe` + `Chips.wdb` en portable/instalador (carpeta fuente `herramientas\ChipGenius\`).
- **Q2**: «Híbrido: lanzar + leer portapapeles/archivo». El botón lanza ChipGenius; el usuario copia o guarda el informe y la app lo lee del portapapeles o de un `.txt`.
- **Q3**: «Sobrescribir los técnicos». Controlador, `controller_number`, `flash_id_code` y `flash_ide_name` se pisan con lo leído; marca y observaciones escritas a mano se respetan.
- **Q4 (default)**: guardar el informe completo en `observaciones` (sin tocar esquema).
- **Q5 (default)**: si ChipGenius no está/falla, mantener la detección Windows actual como respaldo, avisándolo.
- **Q6 (default)**: si el informe trae varios bloques, elegir por VID/PID o capacidad del medio detectado; con empate, preguntar al usuario.
- **Q7 (default)**: añadir `vid` y `pid` editables al formulario y guardarlos con el caso.
- **Q8 (default)**: solo `app.py`; `app_tk.py` fuera de alcance.

## Binario de ChipGenius
- Copiado desde `H:\FIXUSB\Tools para leer Chip y Controlador\ChipGenius_v4_20_1107_fix\` a `H:\FIXUSB\BDSolutionsUSB\herramientas\ChipGenius\`: `ChipGenius.exe` (v4.20.1107, 322560 bytes) y `Chips.wdb` (89168 bytes). `build_portable.py` copia esa carpeta a `dist\BDSolutionsUSB\herramientas\ChipGenius\`.

## Decision log
- 2026-12-22 (planificación): reutilizar el parser ChipGenius de `nucleo.py` en lugar de escribir otro — una sola interpretación para importación TXT y detección.
- 2026-12-22 (planificación): la detección corre en segundo plano para no congelar la UI mientras ChipGenius escanea (patrón de worker ya usado en `app.py`).
- 2026-12-22 (planificación): no empaquetar ChipGenius ni elevar privilegios; la ruta del ejecutable se configura en la carpeta de datos del usuario (patrón de `chips.json`).
- 2026-12-22 (planificación): `idiomas/es.json` es el único catálogo a mantener; `en.json`/`pt.json` no se usan y quedan fuera.
- 2026-12-22 (planificación): las pruebas de `test_gui.py` que simulan `detector_usb.listar_usb_extraibles` se actualizarán para simular la fuente ChipGenius; `test_detector_usb.py` debe seguir en verde.
- 2026-12-22 (usuario): Q1 empaquetar en instalador; Q2 híbrido lanzar + portapapeles/archivo; Q3 sobrescribir campos técnicos. El paso de copia se añade a `build_portable.py`; `installer.iss` ya arrastra `dist\BDSolutionsUSB\*` recursivo.
- 2026-12-22 (team-lead): Q4–Q8 fijadas con la propuesta por defecto (informe en `observaciones`; respaldo Windows; elegir bloque por VID/PID/capacidad; vid/pid en el formulario; solo `app.py`).
- 2026-12-22 (team-lead): binario y base de datos copiados a `herramientas\ChipGenius\` (v4.20.1107 + Chips.wdb).
- 2026-12-22 (implementación): creado `chipgenius.py` (búsqueda/config de ruta, `lanzar` con ShellExecuteW, `parece_informe`, `bloques`, `interpretar`, `elegir_bloque`); `AddDialog` usa ChipGenius como fuente principal, sondea el portapapeles con `QTimer`, botón «Leer informe» (portapapeles o .txt), sobrescribe técnicos, añade VID/PID y anexa el informe a observaciones; `build_portable.py` copia `herramientas\` al paquete. Pruebas nuevas `_devtest/test_chipgenius.py` y bloque ChipGenius en `_devtest/test_gui.py`: en verde junto a `test_i18n_keys.py`, `test_detector_usb.py` y `test_import_txt.py`; `py_compile` sin avisos. Fallos ajenos preexistentes en `test_logica`, `test_tips`, `test_herr`, `test_ids`, `test_fuentes`, `test_bd_oculta`, `test_asistente`, `test_tk` (rutas `G:\FIXUSB\BDRepairUSB`, conteos de BD y NameError en `app_tk.py`).
