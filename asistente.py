#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
asistente - chatbot con inteligencia artificial para BDSolutionsUSB.

Diseno (decidido con el usuario):

* **Clave propia del usuario (BYOK)**: cada usuario introduce su propia
  clave de API. Se guarda en el equipo, en
  ``%LOCALAPPDATA%\\BDRepairUSB\\asistente.json``.  Nunca se incluye en el
  repositorio ni dentro del ``.exe``.
* **Proveedor configurable**: por defecto *Gemini* (Google). Tambien se
  admite cualquier proveedor compatible con la API de OpenAI y un proveedor
  personalizado con URL propia. Ni el proveedor ni el modelo se codifican
  como versiones cerradas: la lista de modelos la pide la propia aplicacion
  a la API con la clave del usuario (asi no se afirman versiones que no se
  han podido verificar).
* **Contexto de la base de datos**: antes de cada pregunta se prepara un
  resumen real de ``dbusb.db`` (estadisticas por familia de controlador,
  efectividad de cada herramienta y catalogo de herramientas), de modo que
  el asistente responde con los datos del usuario y no con inventos.
* **Licencia**: el chat esta detras de la funcion ``chat`` de la licencia.

El modulo no hace ninguna peticion al importarse: solo cuando el usuario
pide modelos o envia un mensaje.
"""

import html
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request

try:
    from nucleo import FAMILIAS, GENERIC, _dir_datos, stats_familia
except ImportError:        # nucleo importa a este modulo en pruebas
    FAMILIAS, GENERIC = (), ()
    _dir_datos, stats_familia = (lambda: ""), (lambda *a: None)

TIMEOUT = 40

# Temperatura fija y baja: respuestas tecnicas estables (decidido con el
# usuario). El historial se acota para que las conversaciones largas no
# dispersen al modelo.
TEMPERATURA = 0.2
MAX_HISTORIAL = 12
MAX_HISTORIAL_CARACTERES = 6000

# Mensaje de cancelacion (estado "cancelado" en ErrorAsistente).
_CANCELA = "Peticion cancelada por el usuario."

# Tope de tokens que la app pide como respuesta al modelo. Medido con un
# modelo local con razonamiento: con 900 la respuesta se cortaba a medias
# (finish_reason "length") y no llegaba texto; con 3000 responde entera.
MAX_RESPUESTA = 3000
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36")

# ------------------------------------------------------------- proveedores

PROVEEDORES = {
    "gemini": {
        "etiqueta": "Gemini (Google)",
        "tipo": "gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta",
        "ayuda": "Clave de Google AI Studio (se crea en el navegador de Google).",
    },
    "lmstudio": {
        "etiqueta": "LM Studio (local)",
        "tipo": "openai",
        "url": "http://localhost:1234/v1",
        "ayuda": ("Modelos que corren en tu propio PC con LM Studio. Abre LM "
                  "Studio, carga un modelo y activa el servidor local. Si "
                  "usas otro puerto, escribe tu URL base (por ejemplo "
                  "http://localhost:1345/v1). La clave solo hace falta si tu "
                  "servidor exige API key."),
        "clave_opcional": True,
    },
    "openai": {
        "etiqueta": "OpenAI compatible",
        "tipo": "openai",
        "url": "https://api.openai.com/v1",
        "ayuda": "Cualquier proveedor que use la API de OpenAI (Bearer + /chat/completions).",
    },
    "openrouter": {
        "etiqueta": "OpenRouter",
        "tipo": "openai",
        "url": "https://openrouter.ai/api/v1",
        "ayuda": ("Agregador con cientos de modelos de muchos laboratorios "
                  "(cuenta propia de OpenRouter, se paga por uso)."),
    },
    "deepseek": {
        "etiqueta": "DeepSeek",
        "tipo": "openai",
        "url": "https://api.deepseek.com/v1",
        "ayuda": "Clave de la consola de DeepSeek (deepseek.com); API compatible con OpenAI.",
    },
    "groq": {
        "etiqueta": "Groq",
        "tipo": "openai",
        "url": "https://api.groq.com/openai/v1",
        "ayuda": ("Clave de la consola de Groq (groq.com); inferencia muy "
                  "rapida y API compatible con OpenAI."),
    },
    "personalizado": {
        "etiqueta": "Personalizado (URL propia)",
        "tipo": "openai",
        "url": "",
        "ayuda": "URL base de tu proveedor, con formato compatible con OpenAI.",
    },
}
ORDEN_PROVEEDORES = ("gemini", "lmstudio", "openai", "openrouter",
                     "deepseek", "groq", "personalizado")

_CONFIG_DEFECTO = {"proveedor": "gemini", "modelo": "", "clave": "", "url": ""}


class ErrorAsistente(Exception):
    """Falla entendible por el usuario final (mensaje en espanol).

    `estado` es opcional: "cancelado" cuando el usuario pulso Detener.
    """

    def __init__(self, mensaje, detalle="", estado=""):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalle = detalle
        self.estado = estado


class Cancelacion:
    """Corte de una peticion en marcha (boton «Detener» de las GUIs).

    `set()` cierra la respuesta HTTP abierta para despertar al hilo que
    esta esperando; `_pedir` lo traduce en ErrorAsistente(estado="cancelado").
    """

    def __init__(self):
        self._evento = threading.Event()
        self._respuesta = None

    def set(self):
        self._evento.set()
        resp = self._respuesta
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass

    def is_set(self):
        return self._evento.is_set()

    def marca(self, resp):
        """Guarda la respuesta abierta para poder cerrarla al cancelar."""
        self._respuesta = resp

    def limpia(self):
        self._respuesta = None


# ------------------------------------------------------------- configuracion

def ruta_config():
    try:
        carpeta = _dir_datos()
    except Exception:
        carpeta = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(carpeta, "asistente.json")


def cargar_config():
    """Configuracion guardada; cualquier error devuelve la de por defecto."""
    cfg = dict(_CONFIG_DEFECTO)
    try:
        with open(ruta_config(), "r", encoding="utf-8") as fh:
            datos = json.load(fh)
        if isinstance(datos, dict):
            for clave in _CONFIG_DEFECTO:
                valor = datos.get(clave)
                if isinstance(valor, str):
                    cfg[clave] = valor.strip()
    except (OSError, ValueError, TypeError):
        pass
    if cfg["proveedor"] not in PROVEEDORES:
        cfg["proveedor"] = "gemini"
    return cfg


def guardar_config(cfg):
    """Guarda la configuracion (incluida la clave) en el equipo del usuario."""
    actual = dict(_CONFIG_DEFECTO)
    if isinstance(cfg, dict):
        for clave in _CONFIG_DEFECTO:
            valor = cfg.get(clave)
            if isinstance(valor, str):
                actual[clave] = valor.strip()
    if actual["proveedor"] not in PROVEEDORES:
        actual["proveedor"] = "gemini"
    ruta = ruta_config()
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        temporal = ruta + ".tmp"
        with open(temporal, "w", encoding="utf-8") as fh:
            json.dump(actual, fh, ensure_ascii=False, indent=2)
        os.replace(temporal, ruta)
        return True
    except OSError:
        return False


def normaliza_url(url):
    """Limpia una URL base escrita a mano: quita espacios, barras finales y
    los sufijos que la app anade sola (/chat, /completions,
    /chat/completions, /models). Asi «.../v1/chat» queda en «.../v1»."""
    texto = (url or "").strip().rstrip("/")
    bajo = texto.lower()
    for sufijo in ("/api/chat/completions", "/chat/completions",
                   "/completions", "/models", "/chat"):
        if bajo.endswith(sufijo):
            texto = texto[:-len(sufijo)].rstrip("/")
            bajo = texto.lower()
            break
    if bajo.endswith("/v1/v1"):
        texto = texto[:-3]
    return texto


def url_base(cfg):
    """URL base del proveedor elegido (con '/' final). 'personalizado' y
    'lmstudio' usan cfg['url'] si el usuario escribio una; si no, el catalogo."""
    proveedor = cfg.get("proveedor") or "gemini"
    datos = PROVEEDORES.get(proveedor, PROVEEDORES["gemini"])
    if proveedor in ("personalizado", "lmstudio"):
        url = normaliza_url(cfg.get("url")) or datos["url"]
        if not url:
            raise ErrorAsistente("Falta la URL del proveedor personalizado.",
                                 "Escribe la URL base en el apartado de configuracion.")
    else:
        url = datos["url"]
    if not url.endswith("/"):
        url += "/"
    return url


def _tipo(cfg):
    return PROVEEDORES.get(cfg.get("proveedor") or "gemini",
                           PROVEEDORES["gemini"])["tipo"]


def requiere_clave(cfg):
    """True si el proveedor elegido necesita clave de API (LM Studio no)."""
    datos = PROVEEDORES.get(cfg.get("proveedor") or "gemini",
                            PROVEEDORES["gemini"])
    return not datos.get("clave_opcional")


def _autorizacion(cfg):
    """Cabecera Authorization solo si el usuario tiene una clave."""
    clave = (cfg.get("clave") or "").strip()
    return {"Authorization": "Bearer " + clave} if clave else {}


def comprobar_config(cfg):
    """Valida lo minimo antes de hacer una peticion real."""
    if requiere_clave(cfg) and not (cfg.get("clave") or "").strip():
        raise ErrorAsistente(
            "Falta la clave de API del asistente.",
            "Pulsa «Configurar asistente» y pega tu clave. La clave se guarda "
            "solo en este equipo; no se envia a nadie mas que al proveedor que "
            "elijas.")
    if not (cfg.get("modelo") or "").strip():
        if requiere_clave(cfg):
            msg = "Pulsa «Buscar modelos» para ver los que ofrece tu proveedor con esa clave y elige uno."
        else:
            msg = "Pulsa «Buscar modelos» para ver los modelos que corren en tu servidor local y elige uno."
        raise ErrorAsistente(
            "Falta elegir el modelo.",
            msg)


# ------------------------------------------------------------- red

def _pedir(url, metodo="GET", datos=None, cabeceras=None, proveedor="",
           cancelar=None, al_respuesta=None):
    """Peticion HTTP. Devuelve el cuerpo decodificado (JSON ya cargado).

    `cancelar` (asistente.Cancelacion o un threading.Event) permite cortar
    la espera: si esta activa se lanza ErrorAsistente con estado «cancelado».
    `al_respuesta` recibe la respuesta ya abierta, para avisar de la fase y
    poder cerrarla desde el hilo de la interfaz.
    """
    if cancelar is not None and cancelar.is_set():
        raise ErrorAsistente(_CANCELA, "", "cancelado")
    cab = {"User-Agent": USER_AGENT,
           "Accept": "application/json",
           "Accept-Language": "es-ES,es;q=0.9"}
    if datos is not None:
        cab["Content-Type"] = "application/json; charset=utf-8"
    if cabeceras:
        cab.update(cabeceras)
    cuerpo = None
    if datos is not None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=cuerpo, headers=cab, method=metodo)
    try:
        resp = urllib.request.urlopen(req, timeout=TIMEOUT)
    except urllib.error.HTTPError as exc:
        bruto = ""
        try:
            bruto = exc.read().decode("utf-8", "replace")
        except OSError:
            bruto = ""
        raise ErrorAsistente(*_mensaje_http(exc.code, bruto, proveedor, url))
    except urllib.error.URLError as exc:
        if cancelar is not None and cancelar.is_set():
            raise ErrorAsistente(_CANCELA, "", "cancelado")
        raise ErrorAsistente(*_fallo_red(_es_local(url),
                                         _detalle_red(exc.reason)))
    except (OSError, ValueError) as exc:
        if cancelar is not None and cancelar.is_set():
            raise ErrorAsistente(_CANCELA, "", "cancelado")
        raise ErrorAsistente(*_fallo_red(_es_local(url), str(exc)))
    try:
        if cancelar is not None:
            if hasattr(cancelar, "marca"):
                cancelar.marca(resp)
            if cancelar.is_set():
                resp.close()
                raise ErrorAsistente(_CANCELA, "", "cancelado")
        if al_respuesta is not None:
            try:
                al_respuesta(resp)
            except Exception:
                pass
        with resp:
            texto = resp.read().decode("utf-8", "replace")
    except (OSError, ValueError) as exc:
        if cancelar is not None and cancelar.is_set():
            raise ErrorAsistente(_CANCELA, "", "cancelado")
        raise ErrorAsistente(*_fallo_red(_es_local(url), str(exc)))
    finally:
        if cancelar is not None and hasattr(cancelar, "limpia"):
            cancelar.limpia()
    if cancelar is not None and cancelar.is_set():
        raise ErrorAsistente(_CANCELA, "", "cancelado")
    try:
        return json.loads(texto) if texto.strip() else {}
    except ValueError:
        return {"texto_plano": texto}


def _es_local(url):
    """True si la URL apunta al propio equipo (LM Studio y similares)."""
    bajo = str(url).lower()
    return ("localhost" in bajo or "127.0.0.1" in bajo
            or "[::1]" in bajo or "//0.0.0.0" in bajo)


def _fallo_red(local, detalle):
    """(mensaje, detalle) segun sea un servidor local o internet."""
    if local:
        return ("No responde el servidor local de LM Studio.",
                "Abre LM Studio, carga un modelo y activa el servidor local "
                "en tu equipo. Detalle: %s" % detalle)
    return ("Sin conexion a internet.",
            "No se pudo hablar con el servidor: %s" % detalle)


def _detalle_red(motivo):
    texto = str(motivo).lower()
    if "name or service" in texto or "getaddrinfo" in texto or "nodename" in texto:
        return "no se pudo resolver el nombre del servidor (sin DNS)."
    if "timed out" in texto or "timeout" in texto:
        return "se agoto el tiempo de espera del servidor."
    if "certificate" in texto or "ssl" in texto:
        return "fallo en el certificado seguro (SSL)."
    return str(motivo)


def _etiqueta(proveedor):
    """Nombre visible del proveedor para los mensajes de error."""
    datos = PROVEEDORES.get(proveedor or "", {})
    return datos.get("etiqueta") or "el proveedor"


def _texto_plano(bruto):
    """Quita las etiquetas HTML de una respuesta de error que no es JSON,
    para no soltar una pagina entera en el chat."""
    texto = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ",
                   str(bruto), flags=re.I | re.S)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = html.unescape(texto)
    return re.sub(r"\s+", " ", texto).strip()[:300]


def _mensaje_http(codigo, bruto, proveedor="", url=""):
    """Devuelve (mensaje_usuario, detalle) a partir de un error HTTP."""
    detalle = ""
    try:
        cuerpo = json.loads(bruto)
        if isinstance(cuerpo, dict):
            err = cuerpo.get("error")
            if isinstance(err, dict):
                detalle = (err.get("message") or "").strip()
            elif isinstance(err, str):
                detalle = err.strip()
            detalle = detalle or (cuerpo.get("message") or "").strip()
    except ValueError:
        detalle = _texto_plano(bruto)
    nombre = _etiqueta(proveedor)
    if codigo in (401, 403):
        if _es_local(url):
            ayuda = ("Si activaste «Require API key» en tu servidor local, "
                     "pega tu clave local en «Configurar asistente».")
        else:
            ayuda = "Revisa la clave en «Configurar asistente»."
        return ("La clave de API no es valida para %s." % nombre,
                detalle or ayuda)
    if codigo == 404:
        piezas = []
        if detalle:
            piezas.append(detalle)
        if _es_local(url):
            piezas.append("La URL base debe terminar en «/v1»: la app anade "
                          "sola «/chat/completions». Revisa tambien que el "
                          "modelo este cargado en LM Studio.")
        piezas.append("Revisa el modelo elegido y la URL base%s."
                      % (" (%s)" % url if url else ""))
        return ("La URL o el modelo no son correctos en %s." % nombre,
                " ".join(piezas))
    if codigo == 429:
        return ("Se agoto el limite de peticiones del proveedor.",
                detalle or "Espera unos minutos o revisa tu cuota.")
    if codigo in (400, 422):
        return ("El proveedor rechazo la peticion.", detalle)
    if codigo >= 500:
        return ("El proveedor esta con problemas (codigo %d)." % codigo, detalle)
    return ("Error HTTP %d al contactar el proveedor." % codigo, detalle)


# ------------------------------------------------------------- modelos

def listar_modelos(cfg):
    """Ids de modelos disponibles para la clave del usuario."""
    cfg = dict(cfg)
    comprobar_config({**cfg, "modelo": "relleno"})
    url = url_base(cfg)
    if _tipo(cfg) == "gemini":
        nombres = []
        pagina = ""
        for _intento in range(40):     # tope de seguridad de la paginacion
            url_pagina = "%smodels?key=%s" % (url, _codifica(cfg["clave"]))
            if pagina:
                url_pagina += "&pageToken=" + _codifica(pagina)
            datos = _pedir(url_pagina,
                           cabeceras={"x-goog-api-key": cfg["clave"].strip()},
                           proveedor=cfg.get("proveedor"))
            for item in (datos.get("models") or []):
                if not isinstance(item, dict):
                    continue
                nombre = (item.get("name") or "").strip()
                metodos = item.get("supportedGenerationMethods") or []
                if not nombre:
                    continue
                nombre = nombre.split("/")[-1]
                if metodos and "generateContent" not in metodos:
                    continue
                nombres.append(nombre)
            pagina = (datos.get("nextPageToken") or "").strip()
            if not pagina:
                break
    else:
        datos = _pedir("%smodels" % url,
                       cabeceras=_autorizacion(cfg),
                       proveedor=cfg.get("proveedor"))
        nombres = []
        for item in (datos.get("data") or []):
            if isinstance(item, dict) and item.get("id"):
                nombres.append(str(item["id"]).strip())
    # sin ordenar: cada proveedor ya devuelve su propio orden
    vistos = set()
    salida = []
    for nombre in nombres:
        if nombre and nombre not in vistos:
            vistos.add(nombre)
            salida.append(nombre)
    if not salida:
        raise ErrorAsistente(
            "El proveedor no devolvio ningun modelo.",
            "Revisa la clave o elige otro proveedor.")
    return salida


def _codifica(texto):
    import urllib.parse
    return urllib.parse.quote(str(texto).strip(), safe="")


def modelo_predeterminado(cfg):
    """Primer modelo que puede generar texto, si el usuario no eligio ninguno."""
    try:
        modelos = listar_modelos(cfg)
    except ErrorAsistente:
        return ""
    malos = ("embedding", "whisper", "tts", "dall-e", "moderation", "image",
             "audio", "video", "aqa", "imagen")
    for nombre in modelos:
        bajo = nombre.lower()
        if not any(m in bajo for m in malos):
            return nombre
    return modelos[0]


def modelos_sugeridos():
    """Lista fija para el cuadro editable, sin afirmar versiones."""
    return []


# ------------------------------------------------------------- contexto BD

_STOP = frozenset((
    "cual", "cuales", "como", "para", "porque", "que", "los", "las", "unos",
    "unas", "este", "esta", "esto", "esos", "esas", "mas", "muy", "hay",
    "son", "con", "sin", "desde", "cuando", "donde", "hola", "ayuda",
    "puedo", "quiero", "puede", "deben", "estan", "tengo", "favor",
    "gracias", "herramienta", "herramientas", "memoria", "memorias",
    "disco", "discos", "unidad", "unidades", "archivo", "archivos",
    "problema", "problemas", "reparar", "reparacion", "servicio",
))

_PROTECCION = ("protegida", "proteccion", "solo lectura", "solo-lectura",
               "write protect", "write-protect", "writeprotect",
               "read only", "readonly", "no me deja", "no puedo escribir",
               "no puedo copiar", "solo de lectura")


def _norm(texto):
    """Minusculas y sin acentos, para comparar con la BD."""
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _palabras(texto, minimo=4):
    """Palabras utiles para buscar en la BD (sin las de relleno)."""
    return [p for p in re.findall(r"[a-z0-9]{%d,}" % minimo, _norm(texto))
            if p not in _STOP]


def casos_parecidos(db, pregunta, n=5):
    """Casos reales de la BD que comparten palabras con la pregunta.

    Ordena por coincidencias y, a igualdad, prefiere los reparados.
    """
    if db is None:
        return []
    claves = _palabras(pregunta)
    if not claves:
        return []
    try:
        filas = db.connect().execute(
            "SELECT marca, capacidad, controlador, herramienta, "
            "fecha_agregado, observaciones, estado FROM soluciones"
        ).fetchall()
    except Exception:
        return []
    puntuados = []
    for f in filas:
        marca = "" if f[0] is None else str(f[0])
        capacidad = "" if f[1] is None else str(f[1])
        ctrl = "" if f[2] is None else str(f[2])
        herr = "" if f[3] is None else str(f[3])
        fecha = "" if f[4] is None else str(f[4])
        obs = "" if f[5] is None else str(f[5])
        estado = "" if f[6] is None else str(f[6])
        hay = _norm(" ".join((marca, capacidad, ctrl, herr, obs)))
        puntos = sum(1 for k in claves if k in hay)
        if not puntos:
            continue
        reparado = 1 if _norm(estado).strip() == "reparado" else 0
        puntuados.append((-puntos, -reparado, fecha, marca, capacidad, ctrl,
                          herr, obs, estado))
    puntuados.sort()
    salida = []
    for (_p, _r, fecha, marca, capacidad, ctrl, herr, obs,
         estado) in puntuados[:n]:
        salida.append({"fecha": fecha, "marca": marca, "capacidad": capacidad,
                       "controlador": ctrl, "herramienta": herr,
                       "observaciones": re.sub(r"\s+", " ", obs).strip()[:160],
                       "estado": estado})
    return salida


def _es_tema_proteccion(texto):
    """True si la pregunta va de escritura protegida o solo lectura."""
    t = _norm(texto)
    return any(k in t for k in _PROTECCION)


def _tips_para_pregunta(pregunta, casos):
    """Consejos de la familia que toca, solo si el tema es proteccion."""
    if not _es_tema_proteccion(pregunta):
        return []
    t = _norm(pregunta)
    ctrl_caso = _norm(" ".join(str(c.get("controlador") or "")
                               for c in casos))
    elegida = None
    for familia in FAMILIAS:
        if len(familia) < 4:
            continue
        key, nombre, _mptool, consejos = familia
        patron = r"\b%s\b" % re.escape(str(key))
        if re.search(patron, t) or re.search(patron, ctrl_caso):
            if consejos:
                elegida = (nombre, consejos)
            break
    if not elegida and GENERIC:
        elegida = (GENERIC[0], GENERIC[-1])
    if not elegida:
        return []
    nombre, consejos = elegida
    salida = []
    for consejo in list(consejos)[:2]:
        limpio = re.sub(r"</?b>", "", str(consejo))
        salida.append("Tip de proteccion (%s): %s" % (nombre, limpio))
    return salida


def preparar_contexto(db, extra=None, tope=6000, pregunta=None):
    """Resumen real de la base de datos para el system prompt.

    Con `pregunta` busca ademas casos parecidos y tips del tema, para que
    el modelo conteste con los casos reales del usuario.
    """
    if db is None:
        return ""
    lineas = ["BASE DE DATOS LOCAL (dbusb.db) - datos reales del usuario:"]
    try:
        filas = db.connect().execute(
            "SELECT estado, COUNT(*) FROM soluciones GROUP BY estado"
        ).fetchall()
        total = sum(int(f[1]) for f in filas)
        cuenta = ", ".join("%s: %d" % (f[0] or "sin estado", int(f[1]))
                           for f in filas)
        lineas.append("- %d soluciones registradas (%s)." % (total, cuenta))
    except Exception:
        total = 0

    try:
        familias = []
        for key, nombre, mptool, _consejos in FAMILIAS:
            s = stats_familia(db, key)
            if s and s.get("casos"):
                familias.append((nombre, mptool, s))
        if familias:
            lineas.append("- Reparto por familia de controlador:")
        for nombre, mptool, s in familias:
            lineas.append(
                "  * %s (%s): %d casos, %d reparados, %d no reparados, "
                "%d en proceso; efectividad %d%%."
                % (nombre, mptool, s["casos"], s["reparados"],
                   s["no_reparados"], s["en_proceso"], s["efectividad"]))
            if s.get("mejor"):
                m = s["mejor"]
                lineas.append("    Mejor resultado de este equipo con: %s "
                              "(%d de %d = %d%%)." % (m[0], m[2], m[1], m[3]))
            for n, tot, ok, pct in (s.get("herramientas") or [])[:3]:
                lineas.append("    - %s: %d casos, %d reparados (%d%%)."
                              % (n, tot, ok, pct))
    except Exception:
        pass

    casos = []
    if pregunta:
        casos = casos_parecidos(db, pregunta)
        if casos:
            lineas.append(
                "- Casos parecidos a lo que pregunta el usuario "
                "(resultados reales de esta base):")
            for c in casos:
                fila = "%s %s | controlador %s | herramienta %s | estado %s" % (
                    c["fecha"] or "sin fecha",
                    (c["marca"] or "") +
                    (" %s" % c["capacidad"] if c["capacidad"] else ""),
                    c["controlador"] or "sin dato",
                    c["herramienta"] or "sin herramienta",
                    c["estado"] or "sin estado")
                if c["observaciones"]:
                    fila += " | obs: " + c["observaciones"]
                lineas.append("  * " + fila)
        lineas.extend(_tips_para_pregunta(pregunta, casos))

    if extra:
        bloques = [b.strip() for b in str(extra).split("\n\n") if b.strip()]
        if bloques:
            if len(bloques) > 1:
                lineas.append(
                    "- %d casos que el usuario adjunto (datos reales de su "
                    "base de datos; comparalos entre si):" % len(bloques))
            else:
                lineas.append("- Caso que el usuario acaba de adjuntar:")
            usado = 0
            for i, bloque in enumerate(bloques, 1):
                if usado >= 7000:
                    lineas.append("  [...] mas casos omitidos por espacio ...]")
                    break
                bloque = bloque[:max(0, 7000 - usado)]
                usado += len(bloque)
                if len(bloques) > 1:
                    lineas.append("  * Bloque %d:" % i)
                lineas.append("    " + bloque.replace("\n", "\n    "))

    try:
        herramientas = db.list_herramientas()
        if herramientas:
            lineas.append("- Herramientas catalogadas:")
            for h in herramientas:
                version = (h.get("version") or "").strip()
                lineas.append("  * %s%s - categoria %s%s."
                              % (h.get("nombre") or "",
                                 " " + version if version else "",
                                 (h.get("categoria") or "sin categoria").lower(),
                                 " (version sin verificar)"
                                 if not version else ""))
    except Exception:
        pass

    texto = "\n".join(lineas)
    if len(texto) > tope:
        sufijo = "\n[... resumen recortado ...]"
        texto = texto[:max(0, tope - len(sufijo))] + sufijo
    return texto


def mensajes_sistema(db, extra=None, pregunta=None):
    contexto = preparar_contexto(db, extra, pregunta=pregunta)
    base = [
        "Eres el asistente tecnico de BDSolutionsUSB, una aplicacion cubana de "
        "reparacion de memorias USB, microSD, SSD, SSD M.2 y discos duros (HDD).",
        "Respondes SIEMPRE en espanol, con frases cortas y practicas.",
        "Reglas de honestidad (importantisimas):",
        "- No inventes versiones, fechas, URLs ni precios. Si algo no esta en "
        "el contexto que te doy, di literalmente «por verificar».",
        "- Usa los datos de la base de datos que te adjunto: si el usuario "
        "consulta un controlador, responde con los casos reales de su equipo.",
        "- Si tu base no tiene ese caso, admitelo y explica que haria primero "
        "(identificar el chip con ChipGenius o Flash Drive Information Extractor).",
        "- Nunca recomiendes flashear un firmware sin identificar el controlador; "
        "avisa del riesgo de dejar la memoria sin enumerar.",
        "- Para dudas de compra, facturacion o licencia, deriva al numero de "
        "soporte de la aplicacion y a su menu de Licencia.",
        "- No pidas datos personales de clientes (nombres, carnets, celulares).",
        "Formato de la respuesta (siguelo siempre):",
        "1) Diagnostico probable, en una linea.",
        "2) Pasos numerados, concretos y listos para seguir.",
        "3) Herramienta recomendada, eligiendo una del catalogo que te doy.",
        "4) Riesgos: que puede salir mal y que no debes hacer.",
        "5) Si no funciona, que probar despues.",
        "- Si el contexto trae casos parecidos, citalos con su fecha, "
        "controlador, herramienta y estado reales.",
        "- Si el usuario adjunta varios casos, comparalos: que tienen en "
        "comun, que los diferencia y que funciono en cada uno. Cita cada uno "
        "por su numero («Caso #123»).",
        "- Sin tablas largas: listas numeradas y frases cortas.",
    ]
    if contexto:
        base.append(contexto)
    if extra:
        base.append("El usuario ha adjuntado este caso concreto. Parte de el.")
    return "\n\n".join(base)


# ------------------------------------------------------------- conversacion

def _gemini(contenido, tope=MAX_RESPUESTA):
    sistema, historial = contenido
    mensajes = []
    for item in historial:
        rol = item.get("rol")
        texto = str(item.get("texto") or "").strip()
        if not texto:
            continue
        mensajes.append({"role": "model" if rol == "asistente" else "user",
                         "parts": [{"text": texto}]})
    if not mensajes:
        mensajes = [{"role": "user", "parts": [{"text": "Hola"}]}]
    return {"systemInstruction": {"parts": [{"text": sistema}]},
            "contents": mensajes,
            "generationConfig": {"temperature": TEMPERATURA,
                                 "maxOutputTokens": tope}}


def _abrir(contenido, tope=MAX_RESPUESTA):
    sistema, historial = contenido[0], contenido[1]
    modelo = contenido[2] if len(contenido) > 2 else ""
    mensajes = [{"role": "system", "content": sistema}]
    for item in historial:
        texto = str(item.get("texto") or "").strip()
        if not texto:
            continue
        mensajes.append({"role": "assistant" if item.get("rol") == "asistente"
                         else "user", "content": texto})
    if len(mensajes) == 1:
        mensajes.append({"role": "user", "content": "Hola"})
    return {"model": modelo,
            "messages": mensajes,
            "temperature": TEMPERATURA,
            "max_tokens": tope}


def _fue_recorte(cuerpo):
    """True si el proveedor corto la respuesta por falta de presupuesto."""
    if not isinstance(cuerpo, dict):
        return False
    for cand in (cuerpo.get("candidates") or []):
        if str((cand or {}).get("finishReason") or "").upper() == "MAX_TOKENS":
            return True
    for eleccion in (cuerpo.get("choices") or []):
        if str((eleccion or {}).get("finish_reason") or "").lower() == "length":
            return True
    return False


def _llamar(cfg, modelo, sistema, registro, tope, cancelar=None,
            al_respuesta=None):
    """Una peticion al proveedor.

    Devuelve (texto, recorte_por_limite, razonamiento, tokens reportados).
    """
    extra = {}
    if cancelar is not None:
        extra["cancelar"] = cancelar
    if al_respuesta is not None:
        extra["al_respuesta"] = al_respuesta
    if _tipo(cfg) == "gemini":
        url = ("%smodels/%s:generateContent?key=%s"
               % (url_base(cfg), _codifica(modelo), _codifica(cfg["clave"])))
        cuerpo = _pedir(url, metodo="POST",
                        datos=_gemini((sistema, registro), tope),
                        cabeceras={"x-goog-api-key": cfg["clave"].strip()},
                        proveedor=cfg.get("proveedor"), **extra)
        texto, razon = _extrae_gemini_razon(cuerpo)
        return texto, _fue_recorte(cuerpo), razon, _uso_cuerpo(cuerpo)
    url = "%schat/completions" % url_base(cfg)
    datos = _abrir((sistema, registro, modelo), tope)
    cuerpo = _pedir(url, metodo="POST", datos=datos,
                    cabeceras=_autorizacion(cfg),
                    proveedor=cfg.get("proveedor"), **extra)
    texto, razon = _extrae_abrir_razon(cuerpo)
    return texto, _fue_recorte(cuerpo), razon, _uso_cuerpo(cuerpo)


def _acota_historial(registro, max_mensajes=MAX_HISTORIAL,
                     max_caracteres=MAX_HISTORIAL_CARACTERES):
    """Se queda con los ultimos mensajes sin pasarse de caracteres."""
    recientes = list(registro)[-max_mensajes:]
    total = sum(len(m.get("texto") or "") for m in recientes)
    while len(recientes) > 1 and total > max_caracteres:
        total -= len(recientes[0].get("texto") or "")
        recientes.pop(0)
    return recientes


def preguntar(db, historial, cfg=None, extra=None, cancelar=None,
              al_estado=None):
    """Envia la conversacion al proveedor. Devuelve texto ya limpio.

    Devuelve tambien: razon (si el modelo la trae), segundos, intentos y
    tokens (solo si el proveedor los reporta; None si no).

    * `cancelar`: asistente.Cancelacion (o threading.Event) para cortar.
    * `al_estado`: callback con las fases «conectando», «redactando» o
      «reintento» que animan el indicador de las GUIs.
    """
    cfg = dict(cfg if cfg is not None else cargar_config())
    comprobar_config(cfg)
    modelo = (cfg.get("modelo") or "").strip()

    def _avisa(fase):
        if al_estado is not None:
            try:
                al_estado(fase)
            except Exception:
                pass

    def _comprueba():
        if cancelar is not None and cancelar.is_set():
            raise ErrorAsistente(_CANCELA, "", "cancelado")

    registro = [{"rol": str(m.get("rol") or "usuario"),
                 "texto": str(m.get("texto") or "")}
                for m in (historial or []) if m]
    registro = [m for m in registro
                if m["texto"].strip()
                and m["rol"] in ("usuario", "asistente")]
    registro = _acota_historial(registro)
    if not registro:
        registro = [{"rol": "usuario", "texto": "Hola"}]
    pregunta = ""
    for m in reversed(registro):
        if m["rol"] == "usuario":
            pregunta = m["texto"]
            break

    _comprueba()
    sistema = mensajes_sistema(db, extra, pregunta=pregunta)

    def _abierto(resp):
        if cancelar is not None and hasattr(cancelar, "marca"):
            cancelar.marca(resp)
        _avisa("redactando")

    kwargs = {}
    if cancelar is not None:
        kwargs["cancelar"] = cancelar
    if al_estado is not None:
        kwargs["al_respuesta"] = _abierto

    _avisa("conectando")
    t0 = time.monotonic()
    texto, recorte, usado = "", False, MAX_RESPUESTA
    razon, tokens, intentos = "", {}, 0
    # Hasta 3 intentos: el primero con el presupuesto normal y los
    # siguientes con el doble. Cubre el corte por limite, los fallos
    # transitorios y las veces que el modelo local devuelve vacio.
    for tope in (MAX_RESPUESTA, 2 * MAX_RESPUESTA, 2 * MAX_RESPUESTA):
        intentos += 1
        _comprueba()
        texto, rec, razon_t, tokens_t = _llamar(
            cfg, modelo, sistema, registro, tope, **kwargs)
        recorte = recorte or rec
        razon = razon or razon_t
        tokens = tokens or tokens_t
        usado = tope
        if texto:
            break
        _comprueba()
        if intentos < 3:
            _avisa("reintento")
    if not texto:
        if recorte:
            raise ErrorAsistente(
                "El modelo se quedo pensando y no llego a contestar.",
                "No le alcanzo el presupuesto de %d tokens de respuesta "
                "con esta pregunta. Prueba con una pregunta mas corta "
                "o con otro modelo." % usado)
        raise ErrorAsistente("El asistente no devolvio texto.",
                             "Prueba con otro modelo o vuelve a intentarlo.")
    return {"texto": _limpio(texto), "modelo": modelo,
            "proveedor": cfg.get("proveedor", ""),
            "razon": _limpio(razon) if razon else "",
            "segundos": round(time.monotonic() - t0, 1),
            "intentos": intentos, "tokens": tokens or None}


def _extrae_gemini(cuerpo):
    """Solo el texto final de la respuesta de Gemini."""
    return _extrae_gemini_razon(cuerpo)[0]


def _extrae_gemini_razon(cuerpo):
    """(texto final, razonamiento) de una respuesta de Gemini.

    Los modelos con «pensamiento» marcan esas partes con thought=True:
    se separan para enseñarlas aparte y colapsadas.
    """
    if not isinstance(cuerpo, dict):
        return "", ""
    partes, pensado = [], []
    for cand in (cuerpo.get("candidates") or []):
        contenido = (cand or {}).get("content") or {}
        for parte in (contenido.get("parts") or []):
            if not isinstance(parte, dict) or not parte.get("text"):
                continue
            if parte.get("thought"):
                pensado.append(str(parte["text"]))
            else:
                partes.append(str(parte["text"]))
    return "".join(partes), "".join(pensado)


def _extrae_abrir(cuerpo):
    """Solo el texto final de la respuesta compatible con OpenAI."""
    return _extrae_abrir_razon(cuerpo)[0]


def _extrae_abrir_razon(cuerpo):
    """(texto final, razonamiento) de una respuesta OpenAI-compatible.

    LM Studio, DeepSeek y otros traen el «pensamiento» en
    reasoning_content o reasoning.
    """
    if not isinstance(cuerpo, dict):
        return "", ""
    partes, pensado = [], []
    for eleccion in (cuerpo.get("choices") or []):
        mensaje = (eleccion or {}).get("message") or {}
        if mensaje.get("content"):
            partes.append(str(mensaje["content"]))
        razon = mensaje.get("reasoning_content") or mensaje.get("reasoning")
        if razon:
            pensado.append(str(razon))
    return "".join(partes), "".join(pensado)


def _uso_cuerpo(cuerpo):
    """Tokens que el proveedor reporta; {} si no los trae (no se inventan)."""
    if not isinstance(cuerpo, dict):
        return {}
    uso = cuerpo.get("usage")
    if isinstance(uso, dict) and uso.get("completion_tokens") is not None:
        return {"entrada": uso.get("prompt_tokens"),
                "salida": uso.get("completion_tokens")}
    meta = cuerpo.get("usageMetadata")
    if isinstance(meta, dict) and meta.get("candidatesTokenCount") is not None:
        return {"entrada": meta.get("promptTokenCount"),
                "salida": meta.get("candidatesTokenCount")}
    return {}


def _limpio(texto):
    texto = str(texto).replace("\r\n", "\n").replace("\r", "\n").strip()
    return re.sub(r"\n{4,}", "\n\n\n", texto)


def resumen_error(exc):
    """Mensaje para pintar en el chat (siempre en espanol)."""
    if isinstance(exc, ErrorAsistente):
        if exc.detalle:
            return "%s\n%s" % (exc.mensaje, exc.detalle)
        return exc.mensaje
    return "No se pudo completar la peticion: %s" % exc


def conversacion_de(textos, rol="usuario"):
    """Ayuda para construir el historial desde las GUIs."""
    return [{"rol": rol, "texto": str(textos)}]
