#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Comprobacion de versiones de las herramientas USB / microSD.

Fuentes consultadas (las dos indicadas por el usuario):

    usbdev.ru     -> indice https://usbdev.ru/files/  y  https://usbdev.ru/news/
    flashboot.ru  -> https://flashboot.ru/files/ , /files/page<N>/ y
                     https://flashboot.ru/files/utility/

Reglas que se cumplen sin excepcion (nada de versiones inventadas):

  * Solo se afirma una version si aparece literalmente en una pagina que se
    ha descargado en este momento o desde la cache de 24 horas.
  * Las paginas internas nunca se adivinan: se descubren a partir de los
    enlaces que el propio indice devuelve.
  * La pagina no carga            -> estado "sin internet".
  * Carga pero no aparece nada    -> estado "no encontrada".
  * Aparece sin version legible   -> estado "por verificar" (▼ revisar).
"""

import hashlib
import html as _html
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from html.parser import HTMLParser

TIMEOUT = 10
VIDA_CACHE = 24 * 3600
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# Indices conocidos. Solo se piden paginas cuya existencia esta comprobada.
FUENTES = (
    ("usbdev.ru", ("https://usbdev.ru/files/", "https://usbdev.ru/news/")),
    ("flashboot.ru", ("https://flashboot.ru/files/",
                      "https://flashboot.ru/files/page2/",
                      "https://flashboot.ru/files/page3/",
                      "https://flashboot.ru/files/utility/")),
)

ESTADOS = ("actualizada", "desactualizada", "version distinta",
           "no encontrada", "por verificar", "sin internet")

ETIQUETA = {
    "actualizada": "\u2713 actualizada",
    "desactualizada": "\u25b2 desactualizada",
    "version distinta": "\u2260 versi\u00f3n distinta",
    "no encontrada": "\u2014 no encontrada",
    "por verificar": "\u25bc revisar",
    "sin internet": "\u2715 sin internet",
}

COLOR = {
    "actualizada": "#16a34a",
    "desactualizada": "#ea580c",
    "version distinta": "#2563eb",
    "no encontrada": "#64748b",
    "por verificar": "#9333ea",
    "sin internet": "#dc2626",
}

_DIRECCIONES = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{2}/\d{2}/\d{4}\b")


class ErrorWeb(Exception):
    """Fallo de red o de servidor. `estado` indica como reportarlo."""

    def __init__(self, estado, detalle):
        super().__init__(detalle)
        self.estado = estado
        self.detalle = detalle


# ------------------------------------------------------------- red y cache

def _dir_cache():
    base = os.environ.get("LOCALAPPDATA") or os.path.dirname(
        os.path.abspath(__file__))
    nueva = os.path.join(base, "BDSolutionsUSB", "cache_web")
    vieja = os.path.join(base, "BDRepairUSB", "cache_web")  # compatibilidad legado
    if os.path.isdir(os.path.dirname(nueva)) or not os.path.isdir(os.path.dirname(vieja)):
        return nueva
    return vieja


def _ruta_cache(url):
    return os.path.join(_dir_cache(),
                        hashlib.sha1(url.encode("utf-8")).hexdigest() + ".html")


def limpiar_cache():
    """Borra la cache de paginas. Devuelve el numero de ficheros borrados."""
    n = 0
    carpeta = _dir_cache()
    try:
        for nombre in os.listdir(carpeta):
            ruta = os.path.join(carpeta, nombre)
            try:
                os.remove(ruta)
                n += 1
            except OSError:
                pass
    except OSError:
        pass
    return n


def _de_cache(url):
    ruta = _ruta_cache(url)
    try:
        if time.time() - os.path.getmtime(ruta) > VIDA_CACHE:
            return None
        with open(ruta, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def _a_cache(url, datos):
    try:
        os.makedirs(_dir_cache(), exist_ok=True)
        ruta = _ruta_cache(url)
        with open(ruta, "wb") as fh:
            fh.write(datos)
    except OSError:
        pass


def pedir(url, forzar=False):
    """Devuelve el HTML de `url` (cache de 24 h). Lanza ErrorWeb si falla."""
    if not forzar:
        cache = _de_cache(url)
        if cache is not None:
            return _decodificar(cache, url)
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es;q=0.9,ru;q=0.8,en;q=0.6",
        "Connection": "close",
    })
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            datos = resp.read()
            codigo = getattr(resp, "status", 200) or 200
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ErrorWeb("no encontrada", "el sitio respondio HTTP 404 en %s"
                           % url) from None
        raise ErrorWeb("por verificar",
                       "el sitio respondio HTTP %d en %s" % (exc.code, url)
                       ) from None
    except (urllib.error.URLError, socket.gaierror, ssl.SSLError,
            ConnectionError, TimeoutError, OSError) as exc:
        raise ErrorWeb("sin internet",
                       "no se pudo contactar con %s (%s)"
                       % (_host(url), exc)) from None
    if codigo >= 400:
        raise ErrorWeb("por verificar",
                       "el sitio respondio HTTP %d en %s" % (codigo, url))
    _a_cache(url, datos)
    return _decodificar(datos, url)


def _decodificar(datos, url):
    if datos[:2] == b"\x1f\x8b":
        try:
            import gzip
            datos = gzip.decompress(datos)
        except Exception:
            pass
    return datos.decode("utf-8", "replace")


def _host(url):
    return urllib.parse.urlparse(url).netloc or url


# ------------------------------------------------------ extraccion de datos

class _Enlaces(HTMLParser):
    """Recoge (href, texto) de todos los enlaces de una pagina."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pares = []
        self._href = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._buf = []

    def handle_data(self, dato):
        if self._href is not None:
            self._buf.append(dato)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            texto = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if texto:
                self.pares.append((self._href, texto))
            self._href = None
            self._buf = []


def texto_plano(pagina):
    """HTML sin etiquetas (los enlaces conservan su texto)."""
    marca = _html.unescape(pagina)
    marca = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", marca)
    marca = re.sub(r"<[^>]+>", " ", marca)
    return re.sub(r"[ \t\r\f\v]+", " ", marca)


def extraer_version(texto):
    """Primera version que aparece en `texto` o None. Nunca inventa."""
    limpio = _DIRECCIONES.sub(" ", texto)
    # v5.13.0C / V1.0.5.2 / ver 2.1
    m = re.search(r"(?i)(?:^|[\s(\[|/_-])(?:v|ver\.?|ver)\s*(\d[\w.]*)", limpio)
    if m:
        return _limpia_version(m.group(1))
    # 18.03.16.00  (varios puntos)
    m = re.search(r"(?<![A-Za-z\d.])(\d+(?:\.\d+){1,4})(?![\d.])", limpio)
    if m:
        return _limpia_version(m.group(1))
    # 7200 / 200325B (numero de compilacion a secas; nunca la parte
    # numerica de algo como «IS918»)
    m = re.search(r"(?<![A-Za-z\d./-])(\d{3,}[A-Za-z]?[0-9A-Za-z]*)"
                  r"(?![\d./-])", limpio)
    if m:
        return _limpia_version(m.group(1))
    return None


def _limpia_version(bruto):
    v = bruto.strip().strip(".,;:)]}|")
    v = v.lstrip("vV")
    if not re.search(r"\d", v):
        return None
    return v or None


def compara_versiones(a, b):
    """-1 si a<b, 0 si iguales, 1 si a>b, None si no se pueden comparar."""
    na = [int(x) for x in re.findall(r"\d+", a or "")]
    nb = [int(x) for x in re.findall(r"\d+", b or "")]
    if not na or not nb:
        return None
    largo = max(len(na), len(nb))
    na += [0] * (largo - len(na))
    nb += [0] * (largo - len(nb))
    return (na > nb) - (na < nb)


def tokens(nombre):
    """Palabras del nombre con al menos 3 letras o numeros."""
    return [t for t in re.split(r"[^A-Za-z0-9]+", nombre or "")
            if len(t) >= 3]


def _partes_camel(nombre):
    """«AlcorMP» -> ['Alcor', 'MP']; «ChipGenius» -> ['Chip', 'Genius']."""
    return [p for p in re.split(r"(?<=[a-z0-9])(?=[A-Z])|[\s_\-]+",
                                nombre or "") if p]


def patron(nombre):
    """Expresion regular que localiza el nombre dentro de una pagina."""
    ts = tokens(nombre)
    if not ts:
        return None
    return re.compile(r"\b%s\b" % r"\b.{0,40}?\b".join(re.escape(t)
                                                       for t in ts),
                      re.IGNORECASE | re.DOTALL)


def patrones(nombre):
    """El nombre tal cual y, ademas, con el CamelCase separado.

    «AlcorMP» no aparece escrito asi en las paginas (alli es «ALCOR U2
    MP»), de ahi el segundo patron.  Se usa cualquiera de los dos.
    """
    lista = []
    p1 = patron(nombre)
    if p1:
        lista.append(p1)
    partes = _partes_camel(nombre)
    if len(partes) > 1:
        p2 = patron(" ".join(partes))
        if p2 is not None and all(p2.pattern != x.pattern for x in lista):
            lista.append(p2)
    return lista


def primera_coincidencia(texto, lista):
    """Primer patron de `lista` que casa en `texto` (o None)."""
    for p in lista:
        m = p.search(texto)
        if m:
            return m
    return None


def _solo_alnum(texto):
    return re.sub(r"[^a-z0-9]+", "", (texto or "").lower())


# ------------------------------------------------------------- comprobacion

def _enlaces(pagina):
    try:
        parser = _Enlaces()
        parser.feed(pagina)
        return parser.pares
    except Exception:
        return []


def _buscar_en_fuente(fuente, urls, nombre, ver_bd):
    """Busca `nombre` en una fuente. Devuelve dict o None si no aparece.

    Prioridad: enlace del indice con version -> texto de la pagina con
    version -> enlace del indice sin version (entra a esa pagina, que es
    la unica que se descubre, nunca se inventa).
    """
    pats = patrones(nombre)
    if not pats:
        return None
    mejor = None            # primer candidato, aun sin version
    paginas = 0
    ya_vistas = set()
    for url in urls:
        if paginas >= 4:
            break
        try:
            pagina = pedir(url)
        except ErrorWeb as exc:
            if exc.estado == "sin internet":
                raise
            continue
        paginas += 1
        ya_vistas.add(_ruta_cache(url))
        base = _url_base(url)
        pliego = texto_plano(pagina)

        # a) enlaces del indice: descubren las paginas internas
        for href, texto in _enlaces(pagina):
            if not primera_coincidencia(texto, pats):
                continue
            destino = urllib.parse.urljoin(base, href)
            if not destino.startswith("http"):
                destino = base
            version = extraer_version(texto)
            hallado = dict(fuente=fuente, url=destino, titulo=_corta(texto),
                           version_web=version, origen="enlace")
            if version:
                return hallado
            if mejor is None:
                mejor = hallado

        # b) el texto de la propia pagina
        m = primera_coincidencia(pliego, pats)
        if m:
            ventana = pliego[m.start():m.start() + 220]
            version = extraer_version(ventana)
            hallado = dict(fuente=fuente, url=base, titulo=_corta(ventana),
                           version_web=version, origen="texto")
            if version:
                return hallado
            if mejor is None:
                mejor = hallado

        # c) el candidato sale de un enlace: entra en esa pagina
        if (mejor and mejor["version_web"] is None
                and mejor.get("origen") == "enlace"
                and _host(mejor["url"]) == _host(url)
                and _ruta_cache(mejor["url"]) not in ya_vistas):
            ya_vistas.add(_ruta_cache(mejor["url"]))
            try:
                sub = pedir(mejor["url"])
            except ErrorWeb as exc:
                if exc.estado == "sin internet":
                    raise
                continue
            pliego2 = texto_plano(sub)
            m2 = primera_coincidencia(pliego2, pats)
            if m2:
                ventana = pliego2[m2.start():m2.start() + 220]
                version = extraer_version(ventana)
                if version:
                    return dict(fuente=fuente, url=mejor["url"],
                                titulo=_corta(ventana), version_web=version,
                                origen="pagina")
                mejor["titulo"] = _corta(ventana)
            else:
                mejor["titulo"] = _corta(pliego2[:200])
    return mejor


def _url_base(url):
    partes = urllib.parse.urlparse(url)
    return "%s://%s/" % (partes.scheme, partes.netloc)


def _corta(texto):
    texto = re.sub(r"\s+", " ", texto or "").strip()
    return texto[:160]


def comprobar(nombre, version_bd, url_bd=None):
    """Resultado para una herramienta. No toca la base de datos."""
    nombre = (nombre or "").strip()
    version_bd = (version_bd or "").strip() or None
    resultado = dict(nombre=nombre, version_bd=version_bd, estado=None,
                     version_web=None, fuente=None, url=None, titulo=None,
                     detalle="")
    if not nombre:
        resultado.update(estado="por verificar", detalle="sin nombre")
        return resultado

    hallados = []
    fallos = []
    for fuente, urls in FUENTES:
        try:
            hallado = _buscar_en_fuente(fuente, urls, nombre, version_bd)
        except ErrorWeb as exc:
            fallos.append(exc)
            continue
        if hallado:
            hallados.append(hallado)

    # con una sola fuente se queda esa; con dos, la que trae version
    elegido = None
    for h in hallados:
        if h["version_web"]:
            elegido = h
            break
    if elegido is None and hallados:
        elegido = hallados[0]

    if elegido is None:
        if fallos:
            resultado.update(estado=fallos[0].estado,
                             detalle=fallos[0].detalle)
        else:
            resultado.update(estado="no encontrada",
                             detalle="no aparece en usbdev.ru ni en "
                                     "flashboot.ru")
        return resultado

    resultado.update(fuente=elegido["fuente"], url=elegido["url"],
                     titulo=elegido["titulo"], version_web=elegido["version_web"])
    if url_bd and not resultado["url"]:
        resultado["url"] = url_bd

    if not elegido["version_web"]:
        resultado.update(estado="por verificar",
                         detalle="aparece en %s pero sin version legible"
                                 % elegido["fuente"])
        return resultado

    cmp_ = compara_versiones(version_bd, elegido["version_web"])
    if cmp_ == 0:
        resultado.update(estado="actualizada",
                         detalle="coincide con la pagina")
    elif cmp_ == 1:
        # la version de la BD es mayor que la publicada: no se afirma nada
        resultado.update(estado="version distinta",
                         detalle="tu BD tiene %s y %s publica %s"
                                 % (version_bd, elegido["fuente"],
                                    elegido["version_web"]))
    elif cmp_ is None:
        resultado.update(estado="por verificar",
                         detalle="no se pudo comparar con la BD")
    else:
        resultado.update(estado="desactualizada",
                         detalle="%s publica %s y tu BD tiene %s"
                                 % (elegido["fuente"], elegido["version_web"],
                                    version_bd))
    return resultado


def comprobar_todo(db, progreso=None, guardar=True):
    """Comprueba todas las herramientas. Devuelve la lista de resultados."""
    filas = db.list_herramientas()
    total = len(filas)
    resultados = []
    for i, fila in enumerate(filas):
        if progreso:
            try:
                progreso(i + 1, total, fila.get("nombre") or "")
            except Exception:
                pass
        res = comprobar(fila.get("nombre"), fila.get("version"),
                        fila.get("url"))
        res["id"] = fila.get("id")
        resultados.append(res)
        # rellena la web si la herramienta no tenia ninguna
        if guardar and res.get("url") and not fila.get("url"):
            try:
                db.upd_herramienta(fila["id"], {"url": res["url"]})
            except Exception:
                pass
    return resultados


def cambios_pendientes(resultados):
    """Cambios aplicables a la tabla: desactualizadas con version web.

    Devuelve una lista de dicts (id, nombre, vieja, nueva, url). Nunca
    incluye actualizadas, «version distinta» (la base va por delante),
    «por verificar», «no encontrada» ni «sin internet».
    """
    cambios = []
    for r in resultados or []:
        if r.get("estado") == "desactualizada" and r.get("version_web") \
                and r.get("id"):
            cambios.append({
                "id": r["id"],
                "nombre": r.get("nombre") or "",
                "vieja": r.get("version_bd") or "",
                "nueva": r.get("version_web"),
                "url": r.get("url") or "",
            })
    return cambios


def aplicar_actualizaciones(db, resultados):
    """Guarda en la tabla las versiones nuevas. Devuelve las aplicadas."""
    aplicados = []
    for c in cambios_pendientes(resultados):
        try:
            n = db.upd_herramienta(c["id"], {"version": c["nueva"]})
        except Exception:
            continue
        if n:
            aplicados.append(c)
    return aplicados


def resumen(resultados):
    """Contadores por estado."""
    cuenta = dict.fromkeys(ESTADOS, 0)
    for r in resultados:
        cuenta[r["estado"]] = cuenta.get(r["estado"], 0) + 1
    return cuenta


# ------------------------------------------------------- herramientas nuevas

# Solo se miran los indices de ficheros (nunca /news/, que no es catalogo).
_URLS_DESCUBRIR = (
    ("usbdev.ru", ("https://usbdev.ru/files/",)),
    ("flashboot.ru", ("https://flashboot.ru/files/",
                      "https://flashboot.ru/files/page2/",
                      "https://flashboot.ru/files/utility/")),
)

_TOPE_ENLACES = 120   # seguridad por si una pagina trae miles de enlaces


def _nombre_de(titulo):
    """Nombre de la herramienta a partir del texto de un enlace.

    «Phison MPALL v5.13.0C (PS2251)» -> «Phison MPALL». Solo se corta en la
    version que aparece literal; no se inventa nada.
    """
    t = _corta(titulo)
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)       # (PS2251), (2019-11-27)
    t = _DIRECCIONES.sub(" ", t)
    version = extraer_version(t)
    if version:
        patron = re.compile(
            r"(?:[\s/|_-]|^)(?:v|ver\.?)?\s*" + re.escape(version) + r"(?![\w.])",
            re.I)
        t = patron.sub(" ", t, count=1)
    return re.sub(r"\s{2,}", " ", t).strip(" -–—|.,;:")


def _parecidos(clave, existentes):
    """¿Ya tenemos esa herramienta (con otro formato de nombre)?"""
    if not clave:
        return True
    for otro in existentes:
        if clave == otro:
            return True
        largo = min(len(clave), len(otro))
        if largo >= 6 and (clave in otro or otro in clave):
            return True
    return False


def descubrir(db, progreso=None):
    """Herramientas que aparecen en los indices y no estan en la base.

    Devuelve una lista de dicts (nombre, version, url, fuente, categoria).
    Reglas: solo enlaces del mismo sitio con nombre y version legibles; la
    version es la que trae el texto del enlace; lo que ya esta en la base se
    descarta comparando nombres normalizados. Las paginas nuevas no se
    adivinan: solo se piden las de `_URLS_DESCUBRIR`.
    """
    from nucleo import categoria_por_nombre
    existentes = set()
    for fila in (db.list_herramientas() if db else []) or []:
        clave = _solo_alnum(fila.get("nombre") or "")
        if clave:
            existentes.add(clave)
    candidatos = {}
    totales = sum(len(urls) for _f, urls in _URLS_DESCUBRIR)
    pagina_n = 0
    for fuente, urls in _URLS_DESCUBRIR:
        for url in urls:
            pagina_n += 1
            if progreso:
                try:
                    progreso(pagina_n, totales, url)
                except Exception:
                    pass
            try:
                pagina = pedir(url)
            except ErrorWeb as exc:
                if exc.estado == "sin internet":
                    raise
                continue
            base = _url_base(url)
            for href, texto in _enlaces(pagina)[:_TOPE_ENLACES]:
                destino = urllib.parse.urljoin(base, href)
                if not destino.startswith("http") \
                        or _host(destino) != _host(url):
                    continue
                nombre = _nombre_de(texto)
                if len(nombre) < 4 or not re.search(r"[A-Za-z]{4}", nombre):
                    continue
                version = extraer_version(texto)
                if not version:
                    continue
                clave = _solo_alnum(nombre)
                if _parecidos(clave, existentes) or clave in candidatos:
                    continue
                candidatos[clave] = {
                    "nombre": nombre,
                    "version": version,
                    "url": destino,
                    "fuente": fuente,
                    "categoria": categoria_por_nombre(nombre) or "Otro",
                }
    return sorted(candidatos.values(), key=lambda x: x["nombre"].lower())


def agregar_nuevas(db, candidatos):
    """Da de alta las herramientas elegidas. Devuelve las agregadas."""
    agregadas = []
    for c in candidatos or []:
        try:
            rid = db.add_herramienta({
                "nombre": c["nombre"],
                "version": c["version"],
                "descripcion": "Detectada en %s durante la comprobacion de "
                               "versiones." % c.get("fuente", "la web"),
                "sistema_operativo": "",
                "categoria": c.get("categoria") or "Otro",
                "url": c.get("url") or "",
            })
        except Exception:
            continue
        if rid:
            agregadas.append(c)
    return agregadas


def abrir(url):
    """Abre una pagina en el navegador (para revision manual)."""
    if not url:
        return False
    try:
        webbrowser.open(url)
        return True
    except Exception:
        return False


# --------------------------------------------------------------- informes

def _pie():
    return ("Fuentes: usbdev.ru/files/ y flashboot.ru/files/. "
            "La version solo se afirma si aparece literalmente en la pagina "
            "descargada; lo demas queda como «por verificar».")


def informe_html(resultados, t=None):
    from nucleo import doc_html
    t = t or {}
    e = _html.escape
    fondo = t.get("card", "#ffffff")
    borde = t.get("line", "#dbe3ef")
    texto = t.get("fg", "#1b2430")
    suave = t.get("muted", "#64748b")
    cuenta = resumen(resultados)

    banda = " ".join(
        '<span style="display:inline-block; margin:0 8px 6px 0; padding:3px '
        '9px; border-radius:12px; background:%s; color:#ffffff; '
        'font-size:12px;">%s: %d</span>'
        % (COLOR[est], e(ETIQUETA[est]), cuenta.get(est, 0))
        for est in ESTADOS if cuenta.get(est, 0))

    filas = []
    for r in resultados:
        est = r["estado"]
        if r.get("url"):
            web = '<a href="%s" style="color:#2563eb;">%s</a>' % (
                e(r["url"]), e(r["fuente"] or r["url"]))
        else:
            web = '<span style="color:%s;">sin pagina</span>' % suave
        filas.append(
            '<tr>'
            '<td style="padding:7px 9px; border-bottom:1px solid %s;">%s'
            '<div style="color:%s; font-size:11px;">%s</div></td>'
            '<td style="padding:7px 9px; border-bottom:1px solid %s; '
            'color:%s;">%s</td>'
            '<td style="padding:7px 9px; border-bottom:1px solid %s; '
            'color:%s;">%s</td>'
            '<td style="padding:7px 9px; border-bottom:1px solid %s;">'
            '<b style="color:%s;">%s</b><div style="color:%s; font-size:11px;">'
            '%s</div></td>'
            '<td style="padding:7px 9px; border-bottom:1px solid %s;">%s</td>'
            '</tr>'
            % (borde, e(r["nombre"]), suave, e(r.get("fuente") or ""),
               borde, texto, e(r.get("version_bd") or "—"),
               borde, texto, e(r.get("version_web") or "—"),
               borde, COLOR[est], e(ETIQUETA[est]), suave,
               e(r.get("detalle") or ""),
               borde, web))

    cuerpo = (
        '<div style="padding:14px 16px;">'
        '<div style="font-size:17px; font-weight:bold; color:%s;">'
        '&#128269; Actualizaciones de herramientas</div>'
        '<div style="color:%s; margin:4px 0 12px 0;">Comprobacion de las '
        'versiones guardadas contra las paginas oficiales. Se consultaron '
        'usbdev.ru y flashboot.ru.</div>'
        '%s'
        '<table cellspacing="0" cellpadding="0" width="100%%" '
        'style="border-collapse:collapse; background:%s; border:1px solid '
        '%s; border-radius:8px;">'
        '<tr style="background:%s; color:%s; font-size:12px;">'
        '<th style="padding:8px 9px; text-align:left;">Herramienta</th>'
        '<th style="padding:8px 9px; text-align:left;">Tu version</th>'
        '<th style="padding:8px 9px; text-align:left;">En la web</th>'
        '<th style="padding:8px 9px; text-align:left;">Estado</th>'
        '<th style="padding:8px 9px; text-align:left;">Fuente</th>'
        '</tr>%s</table>'
        '<div style="margin-top:12px; color:%s; font-size:11px;">%s</div>'
        '</div>'
        % (texto, suave, banda, fondo, borde,
           t.get("head", "#14335c"), t.get("bg", "#ffffff"),
           "".join(filas), suave, _pie()))
    return doc_html(t or {}, cuerpo)


def informe_texto(resultados):
    """Mismo informe en texto llano para tkinter."""
    cuenta = resumen(resultados)
    lineas = ["ACTUALIZACIONES DE HERRAMIENTAS", ""]
    lineas.append(" ".join("%s: %d" % (ETIQUETA[k], cuenta.get(k, 0))
                           for k in ESTADOS if cuenta.get(k, 0)))
    lineas.append("")
    for r in resultados:
        lineas.append("- %s" % (r["nombre"] or ""))
        lineas.append("    tu version : %s" % (r.get("version_bd") or "—"))
        lineas.append("    web        : %s" % (r.get("version_web") or "—"))
        lineas.append("    estado     : %s" % ETIQUETA[r["estado"]])
        if r.get("detalle"):
            lineas.append("    detalle    : %s" % r["detalle"])
        if r.get("url"):
            lineas.append("    pagina     : %s" % r["url"])
    lineas.append("")
    lineas.append(_pie())
    return "\n".join(lineas)
