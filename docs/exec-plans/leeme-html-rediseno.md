---
status: completed
created: 2026-12-22
updated: 2026-12-22
---

## Goal
Convertir LEEME.html en una guía autocontenida que un técnico entienda en menos de tres minutos: jerarquía clara, flujo de uso evidente y detalles que despierten curiosidad, sin perder ningún dato técnico de la versión 2.2 ni la estética oscura de la app. Debe funcionar offline con file:// y sin recursos externos (viaja en el portable y en el instalador).

## Scope
### In scope
- Reescritura completa de LEEME.html como archivo único (CSS y JS vanilla embebidos, sin CDN ni fuentes externas).
- Arquitectura: portada con propuesta de valor, inicio rápido visual, ChipGenius en 4 pasos, flujo seguro, módulos, repositorio de firmware, datos, instalación y licencia.
- Sistema visual moderno: paleta oscura actual, tarjetas, iconos SVG inline, diagrama de flujo, badges y bloques de código con botón de copiar.
- Explicaciones llanas de términos técnicos (controlador, Flash ID, staging, SHA-256, Volume GUID, UAC) con formato «qué es / por qué te importa».
- Interacciones ligeras con degradación: índice con scrollspy, barra de progreso, secciones plegables, botón de copiar, teclado.
- Accesibilidad y offline: contraste AA, HTML semántico, foco visible, prefers-reduced-motion, responsive de 360 a 1440 px.
- Prueba estática (_devtest/test_leeme.py) y recompilación de portable e instalador.

### Out of scope
- Cambios en la app, en la lógica o en README.md.
- Capturas raster o vídeo (solo SVG inline).
- Otros idiomas ni cambios de versión.

## Respuestas del usuario (2026-12-22)
- Q1 interactividad: (b) JS vanilla mínimo con degradación.
- Q2 tema: (a) solo oscuro como la app.
- Q3 contenido: (a) reescribir textos para claridad conservando todos los datos.
- Q4 ilustraciones: (a) solo SVG inline sin imágenes raster.

## Bloques
- [x] B1: Mapa de contenido verificado — inventario de cada sección y dato actual y comprobación de que todos aparecen en el nuevo HTML.
- [x] B2: Sistema visual y maquetación responsive — 360/768/1280 px sin scroll horizontal; paleta oscura; portada con título, subtítulo, badges y dos accesos; índice navegable; CSS embebido.
- [x] B3: Contenido reescrito para claridad y curiosidad — frase de resultado por sección; inicio rápido en 5 pasos con iconos; ChipGenius en diagrama de 4 pasos; aviso de modo seguro visible sin scroll.
- [x] B4: Interacciones ligeras con degradación — scrollspy, barra de progreso, copiar en bloques de código, plegables accesibles; sin JS todo legible; prefers-reduced-motion.
- [x] B5: Validación offline, accesibilidad y pruebas — sin URLs http(s) en recursos ni @import; abre con file:// sin errores; foco visible y contraste AA; _devtest/test_leeme.py en verde.
- [x] B6: Empaquetado y cierre — python build_portable.py exit 0; nuevo Léeme en dist\BDSolutionsUSB\LEEME.html, ZIP portable y setup 2.2; test_i18n_keys.py y test_gui.py verdes.

## Decision log
- Implementación (2026-12-22): LEEME.html reescrito (archivo único, CSS+JS embebido, sin recursos externos, 13 secciones, glosario de 8 términos, copiar con respaldo execCommand, scrollspy, barra de progreso, prefers-reduced-motion, print); _devtest/test_leeme.py creado y en verde; build_portable.py exit 0 con nuevo LEEME.html (50,326 B) dentro de dist\BDSolutionsUSB y del ZIP portable; Setup 2.2 regenerado.
- Planificación: archivo único sin recursos externos; solo tema oscuro; contenido reescrito conservando todos los datos; ilustraciones SVG inline; JS mínimo con degradación.
