#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas de asistente.py (chatbot con IA).

No se hace ninguna peticion real a internet: se parchea asistente._pedir
(el mismo truco que test_fuentes.py con fuentes.pedir).
"""

import json
import os
import sys
import tempfile
import urllib.error

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asistente          # noqa: E402
import licencia           # noqa: E402
from nucleo import DB, ayuda_texto  # noqa: E402

OKS = [0]
FALLAS = []


def check(nombre, cond, extra=""):
    if cond:
        OKS[0] += 1
        print("  OK   " + nombre)
    else:
        FALLAS.append(nombre)
        print("  FAIL " + nombre + ((" -> " + str(extra)) if extra != "" else ""))
    return bool(cond)


def _pedir_falso(url, metodo="GET", datos=None, cabeceras=None,
                 proveedor=""):
    """Respuestas simuladas segun la URL que se pida."""
    PETICIONES.append((url, metodo, datos, cabeceras or {}))
    if "/models?" in url or url.rstrip("/").endswith("/models"):
        if "generativelanguage" in url:
            return {"models": [
                {"name": "models/gemini-pro-prueba",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/text-embedding",
                 "supportedGenerationMethods": ["embedContent"]},
                {"name": "models/gemini-flash-prueba",
                 "supportedGenerationMethods": ["generateContent"]},
            ]}
        return {"data": [{"id": "tts-prueba"}, {"id": "modelo-chat-prueba"},
                         {"id": "modelo-chat-prueba"}]}
    if "generateContent" in url:
        return {"candidates": [{"content": {"parts": [
            {"text": "Usa Phison MPALL: en tu base 11 de 11 casos."}]}}]}
    if "chat/completions" in url:
        return {"choices": [{"message": {
            "role": "assistant",
            "content": "Respuesta de prueba en espanol."}}]}
    raise AssertionError("URL inesperada: " + url)


PETICIONES = []
PEDIR_REAL = asistente._pedir


def main():
    print("== configuracion ==")
    carpeta = tempfile.mkdtemp(prefix="asistente_")
    ruta = os.path.join(carpeta, "asistente.json")
    asistente.ruta_config = lambda: ruta

    cfg = asistente.cargar_config()
    check("config por defecto", cfg["proveedor"] == "gemini" and
          cfg["modelo"] == "" and cfg["clave"] == "", cfg)
    cfg.update({"proveedor": "openai", "modelo": "m1", "clave": "sk-prueba"})
    check("guardar_config", asistente.guardar_config(cfg))
    vuelve = asistente.cargar_config()
    check("recarga la misma", vuelve == cfg, (vuelve, cfg))
    check("el fichero tiene la clave",
          json.load(open(ruta, encoding="utf-8"))["clave"] == "sk-prueba")
    check("fichero no versionado en la raiz",
          not os.path.exists(os.path.join(
              os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
              "asistente.json")))
    asistente.guardar_config({"proveedor": "inventado", "clave": "x"})
    check("proveedor desconocido cae a gemini",
          asistente.cargar_config()["proveedor"] == "gemini")
    asistente.guardar_config({"proveedor": "gemini", "clave": "",
                              "modelo": "", "url": ""})

    print("== validacion ==")
    try:
        asistente.comprobar_config({"proveedor": "gemini", "clave": "",
                                    "modelo": "x"})
        check("falta clave", False)
    except asistente.ErrorAsistente as exc:
        check("falta clave", "clave" in exc.mensaje.lower() and exc.detalle,
              exc.mensaje)
    try:
        asistente.comprobar_config({"proveedor": "gemini", "clave": "k",
                                    "modelo": ""})
        check("falta modelo", False)
    except asistente.ErrorAsistente as exc:
        check("falta modelo", "modelo" in exc.mensaje.lower(), exc.mensaje)

    check("url gemini",
          asistente.url_base({"proveedor": "gemini", "url": ""}).endswith(
              "v1beta/"), asistente.url_base({"proveedor": "gemini", "url": ""}))
    check("url openai",
          asistente.url_base({"proveedor": "openai", "url": ""}).endswith("/v1/"))
    check("url personalizada",
          asistente.url_base({"proveedor": "personalizado",
                              "url": "https://ejemplo.cu/v1"})
          == "https://ejemplo.cu/v1/")
    try:
        asistente.url_base({"proveedor": "personalizado", "url": ""})
        check("personalizado sin URL", False)
    except asistente.ErrorAsistente as exc:
        check("personalizado sin URL", "URL" in exc.mensaje, exc.mensaje)
    try:
        asistente.listar_modelos({"proveedor": "gemini", "clave": "",
                                 "modelo": ""})
        check("sin clave no se lista modelos", False)
    except asistente.ErrorAsistente as exc:
        check("sin clave no se lista modelos", "clave" in exc.mensaje.lower(),
              exc.mensaje)

    print("== errores HTTP y de red ==")
    casos = [(401, "clave"), (404, "modelo"), (429, "limite"), (400, "rechazo"),
             (503, "proveedor"), (418, "http 418")]
    for codigo, palabra in casos:
        msg, det = asistente._mensaje_http(codigo, "")
        check("mensaje HTTP %d" % codigo, palabra in msg.lower()
              and (msg or det), msg)
    # el error HTTP cita al proveedor y la URL pedida
    _msg, _det = asistente._mensaje_http(
        401, "", proveedor="openrouter",
        url="https://openrouter.ai/api/v1/models")
    check("401 cita al proveedor", "OpenRouter" in _msg, _msg)
    check("401 manda a configurar", "Configurar" in _det, _det)
    _msg, _det = asistente._mensaje_http(
        404, "", proveedor="groq",
        url="https://api.groq.com/openai/v1/models")
    check("404 cita al proveedor", "Groq" in _msg, _msg)
    check("404 muestra la URL pedida", "api.groq.com" in _det, _det)
    _msg, _det = asistente._mensaje_http(404, "")
    check("404 sin proveedor sigue funcionando",
          "modelo" in _msg.lower(), _msg)
    _msg, _det = asistente._mensaje_http(
        401, "", proveedor="invento", url="")
    check("401 con proveedor raro no rompe", "clave" in _msg.lower(), _msg)
    _msg, _det = asistente._mensaje_http(
        401, "", proveedor="lmstudio",
        url="http://localhost:1345/v1/models")
    check("401 local cita LM Studio", "LM Studio" in _msg, _msg)
    check("401 local avisa de Require API key",
          "Require API key" in _det, _det)
    check("lmstudio usa la URL guardada",
          asistente.url_base({"proveedor": "lmstudio", "clave": "",
                              "modelo": "",
                              "url": "http://localhost:1345/v1"})
          == "http://localhost:1345/v1/")
    check("lmstudio sin URL usa el catalogo",
          asistente.url_base({"proveedor": "lmstudio", "clave": "",
                              "modelo": "", "url": ""})
          == "http://localhost:1234/v1/")
    check("etiqueta LM Studio sin 'sin clave'",
          asistente.PROVEEDORES["lmstudio"]["etiqueta"]
          == "LM Studio (local)")
    # red: parcheando urlopen
    def _sin_red(*a, **k):
        raise urllib.error.URLError("getaddrinfo failed")
    def _sin_dns(*a, **k):
        raise urllib.error.URLError("name or service not known")
    _urlopen_real = asistente.urllib.request.urlopen
    asistente.urllib.request.urlopen = _sin_dns
    try:
        asistente._pedir("https://ejemplo.cu/")
        check("URLError -> sin internet", False)
    except asistente.ErrorAsistente as exc:
        check("URLError -> sin internet",
              exc.mensaje == "Sin conexion a internet." and "DNS" in exc.detalle,
              (exc.mensaje, exc.detalle))
    finally:
        asistente.urllib.request.urlopen = _urlopen_real

    print("== modelos ==")
    asistente._pedir = _pedir_falso
    try:
        PETICIONES[:] = []
        cfg = {"proveedor": "gemini", "clave": "g-prueba", "modelo": ""}
        modelos = asistente.listar_modelos(cfg)
        check("modelos de gemini", modelos == ["gemini-pro-prueba",
                                               "gemini-flash-prueba"], modelos)
        check("gemini pide una sola pagina de modelos",
              len(PETICIONES) == 1 and "/models?" in PETICIONES[0][0],
              PETICIONES)
        check("gemini lleva la clave en la URL",
              "key=g-prueba" in PETICIONES[0][0], PETICIONES[0][0])
        auto = asistente.modelo_predeterminado(cfg)
        check("modelo automatico descarta embeddings",
              auto == "gemini-pro-prueba", auto)
        PETICIONES[:] = []
        cfg2 = {"proveedor": "openai", "clave": "sk-1", "modelo": ""}
        modelos2 = asistente.listar_modelos(cfg2)
        check("modelos de openai", modelos2 == ["tts-prueba",
                                                "modelo-chat-prueba"], modelos2)
        check("openai usa Authorization Bearer",
              PETICIONES[0][3].get("Authorization") == "Bearer sk-1",
              PETICIONES[0][3])
        check("modelo automatico descarta tts",
              asistente.modelo_predeterminado(cfg2) == "modelo-chat-prueba",
              asistente.modelo_predeterminado(cfg2))
        PETICIONES[:] = []
        cfg3 = {"proveedor": "lmstudio", "clave": "", "modelo": ""}
        check("lmstudio no requiere clave",
              asistente.requiere_clave(cfg3) is False)
        check("gemini si requiere clave",
              asistente.requiere_clave(
                  {"proveedor": "gemini", "clave": "", "modelo": ""}) is True)
        check("url de lmstudio es local",
              asistente.url_base(cfg3).startswith("http://localhost:1234/v1/"),
              asistente.url_base(cfg3))
        modelos3 = asistente.listar_modelos(cfg3)
        check("modelos de lmstudio sin clave",
              modelos3 == ["tts-prueba", "modelo-chat-prueba"], modelos3)
        check("lmstudio no envia Authorization",
              "Authorization" not in PETICIONES[0][3], PETICIONES[0][3])
        try:
            asistente.comprobar_config(cfg3)
            check("comprobar lmstudio sin clave pide modelo, no clave", False)
        except asistente.ErrorAsistente as exc:
            check("comprobar lmstudio sin clave pide modelo, no clave",
                  "modelo" in exc.mensaje.lower()
                  and "clave" not in exc.mensaje.lower(), exc.mensaje)

        print("== preguntar (falso) ==")
        db = DB()
        db.check()
        N0 = db.stats()["total"]
        _c0 = db.connect()
        OBS0 = _c0.execute("SELECT COUNT(*) FROM soluciones "
                           "WHERE observaciones IS NOT NULL").fetchone()[0]
        contexto = asistente.preparar_contexto(db)
        check("contexto con total", ("%d soluciones" % N0) in contexto,
              contexto[:200])
        check("contexto con familias", "Phison" in contexto
              and "efectividad" in contexto)
        check("contexto con herramientas",
              "ChipGenius" in contexto and "categoria" in contexto)
        check("contexto sin alucinar versiones",
              "(version sin verificar)" in asistente.preparar_contexto(
                  db, tope=50000),
              [l for l in contexto.splitlines() if "ChipGenius" in l])
        check("contexto acotado", len(contexto) <= 6000, len(contexto))
        check("contexto sin db", asistente.preparar_contexto(None) == "")

        sistema = asistente.mensajes_sistema(db)
        check("system en espanol", "espanol" in sistema.lower()
              or "Espanol" in sistema, sistema[:120])
        check("regla de honestidad", "por verificar" in sistema)
        check("regla de firmware", "firmware" in sistema.lower())
        check("temas cubiertos", "microSD" in sistema and "M.2" in sistema
              and "HDD" in sistema)

        PETICIONES[:] = []
        resp = asistente.preguntar(db, [{"rol": "usuario",
                                         "texto": "¿que uso para Phison?"}],
                                   {"proveedor": "gemini",
                                    "clave": "g-prueba",
                                    "modelo": "gemini-pro-prueba"})
        check("respuesta de gemini", "Phison MPALL" in resp["texto"], resp)
        check("devuelve modelo y proveedor",
              resp["modelo"] == "gemini-pro-prueba"
              and resp["proveedor"] == "gemini", resp)
        url, metodo, cuerpo, cab = PETICIONES[-1]
        check("POST a generateContent",
              metodo == "POST" and "generateContent" in url, (metodo, url))
        check("payload con systemInstruction",
              "systemInstruction" in cuerpo and "contents" in cuerpo)
        check("roles del historial",
              [m["role"] for m in cuerpo["contents"]] == ["user"], cuerpo)
        check("temperature y tope",
              cuerpo["generationConfig"]["temperature"] == 0.2
              and cuerpo["generationConfig"]["maxOutputTokens"]
              == asistente.MAX_RESPUESTA)

        PETICIONES[:] = []
        resp2 = asistente.preguntar(db, [
            {"rol": "usuario", "texto": "hola"},
            {"rol": "asistente", "texto": "dime"},
            {"rol": "usuario", "texto": "y Alcor?"}],
            {"proveedor": "openai", "clave": "sk-1",
             "modelo": "modelo-chat-prueba"})
        url, metodo, cuerpo, cab = PETICIONES[-1]
        check("POST a chat/completions",
              metodo == "POST" and url.endswith("/chat/completions"), url)
        check("model en el payload", cuerpo["model"] == "modelo-chat-prueba",
              cuerpo.get("model"))
        check("orden de mensajes",
              [m["role"] for m in cuerpo["messages"]] == ["system", "user",
                                                         "assistant", "user"],
              cuerpo["messages"])
        check("respuesta de openai", "espanol" in resp2["texto"], resp2)
        check("Bearer en openai", cab["Authorization"] == "Bearer sk-1", cab)

        PETICIONES[:] = []
        resp3 = asistente.preguntar(db, [{"rol": "usuario", "texto": "hola"}],
                                    {"proveedor": "lmstudio", "clave": "",
                                     "modelo": "modelo-chat-prueba"})
        url3, _m3, cuerpo3, cab3 = PETICIONES[-1]
        check("lmstudio pregunta sin clave",
              "espanol" in resp3["texto"]
              and url3.startswith("http://localhost:1234/v1/"), (url3, resp3))
        check("lmstudio sin Bearer", "Authorization" not in cab3, cab3)
        check("lmstudio devuelve proveedor",
              resp3["proveedor"] == "lmstudio", resp3)

        print("== URL rota del servidor local ==")
        for _ent, _esp in [
                ("http://localhost:1345/v1/chat",
                 "http://localhost:1345/v1"),
                ("http://localhost:1345/v1/chat/", "http://localhost:1345/v1"),
                ("http://localhost:1345/v1/chat/completions",
                 "http://localhost:1345/v1"),
                ("http://localhost:1345/v1/completions",
                 "http://localhost:1345/v1"),
                ("http://localhost:1345/v1/models",
                 "http://localhost:1345/v1"),
                ("  http://localhost:1345/v1/  ", "http://localhost:1345/v1"),
                ("http://localhost:1345/v1/v1", "http://localhost:1345/v1"),
                ("https://api.openai.com/v1", "https://api.openai.com/v1"),
                ("", "")]:
            check("normaliza %r" % _ent,
                  asistente.normaliza_url(_ent) == _esp,
                  asistente.normaliza_url(_ent))
        check("url_base sana /v1/chat",
              asistente.url_base({"proveedor": "lmstudio", "clave": "",
                                  "modelo": "m",
                                  "url": "http://localhost:1345/v1/chat"})
              == "http://localhost:1345/v1/")
        _m404, _d404 = asistente._mensaje_http(
            404, "<html><body><h1>Error</h1><p>Not found</p></body></html>",
            proveedor="lmstudio",
            url="http://localhost:1345/v1/chat/models")
        check("404 local pide terminar en /v1",
              "/v1" in _d404 and "chat/completions" in _d404, _d404[:120])
        check("404 local sin HTML", "<" not in _d404, _d404[:80])
        check("404 local cita el modelo cargado", "cargado" in _d404)
        PETICIONES[:] = []
        _r_rota = asistente.preguntar(
            db, [{"rol": "usuario", "texto": "primera"},
                 {"rol": "error", "texto": "La URL o el modelo no son correctos"},
                 {"rol": "usuario", "texto": "segunda"}],
            {"proveedor": "lmstudio", "modelo": "m", "clave": "",
             "url": "http://localhost:1/v1/chat"})
        _u_r, _me_r, _c_r, _ca_r = PETICIONES[-1]
        check("URL rota funciona de punta a punta",
              _u_r.endswith("/v1/chat/completions"), _u_r)
        check("el error previo no se reenvia",
              "La URL o el modelo" not in json.dumps(_c_r, ensure_ascii=False))
        check("el error previo ni se cuenta",
              [m["role"] for m in _c_r["messages"]]
              == ["system", "user", "user"], _c_r["messages"])

        try:
            asistente.preguntar(db, [{"rol": "usuario", "texto": "x"}],
                                {"proveedor": "gemini", "clave": "",
                                 "modelo": ""})
            check("preguntar sin clave", False)
        except asistente.ErrorAsistente as exc:
            check("preguntar sin clave", "clave" in exc.mensaje.lower(),
                  exc.mensaje)

        # modelo que no devuelve texto
        def _vacio(url, metodo="GET", datos=None, cabeceras=None,
                   proveedor=""):
            return {"candidates": []}
        asistente._pedir = _vacio
        try:
            asistente.preguntar(db, [{"rol": "usuario", "texto": "x"}],
                                {"proveedor": "gemini", "clave": "k",
                                 "modelo": "m"})
            check("sin texto -> error", False)
        except asistente.ErrorAsistente as exc:
            check("sin texto -> error", "devolvio texto" in exc.mensaje,
                  exc.mensaje)

        check("MAX_RESPUESTA", asistente.MAX_RESPUESTA == 3000,
              asistente.MAX_RESPUESTA)

        # recorte por limite en openai: reintenta con el doble
        TOPES = []
        def _corto(url, metodo="GET", datos=None, cabeceras=None,
                   proveedor=""):
            tope = (datos or {}).get("max_tokens")
            if tope is None:
                tope = ((datos or {}).get("generationConfig")
                        or {}).get("maxOutputTokens")
            TOPES.append(tope)
            return {"choices": [{"message": {"content": None},
                                 "finish_reason": "length"}]}
        asistente._pedir = _corto
        try:
            asistente.preguntar(db, [{"rol": "usuario", "texto": "x"}],
                                {"proveedor": "openai", "clave": "k",
                                 "modelo": "m"})
            check("recorte -> error", False)
        except asistente.ErrorAsistente as exc:
            check("recorte -> error",
                  "quedo pensando" in exc.mensaje, exc.mensaje)
            check("recorte cita el presupuesto",
                  "6000" in (exc.detalle or ""), exc.detalle)
        check("reintenta hasta 3 veces con el doble",
              TOPES == [asistente.MAX_RESPUESTA,
                        2 * asistente.MAX_RESPUESTA,
                        2 * asistente.MAX_RESPUESTA], TOPES)

        # recorte por limite en gemini
        def _corto_g(url, metodo="GET", datos=None, cabeceras=None,
                     proveedor=""):
            return {"candidates": [{"finishReason": "MAX_TOKENS",
                                    "content": {"parts": []}}]}
        asistente._pedir = _corto_g
        try:
            asistente.preguntar(db, [{"rol": "usuario", "texto": "x"}],
                                {"proveedor": "gemini", "clave": "k",
                                 "modelo": "m"})
            check("recorte gemini -> error", False)
        except asistente.ErrorAsistente as exc:
            check("recorte gemini -> error",
                  "quedo pensando" in exc.mensaje, exc.mensaje)

        # con texto no hay reintento: una sola llamada
        N_LLAM = [0]
        def _bien(url, metodo="GET", datos=None, cabeceras=None,
                  proveedor=""):
            N_LLAM[0] += 1
            return {"choices": [{"message": {"content": "hola"},
                                 "finish_reason": "stop"}]}
        asistente._pedir = _bien
        r = asistente.preguntar(db, [{"rol": "usuario", "texto": "x"}],
                                {"proveedor": "openai", "clave": "k",
                                 "modelo": "m"})
        check("con texto no reintenta",
              r["texto"] == "hola" and N_LLAM[0] == 1, (r, N_LLAM[0]))
    finally:
        asistente._pedir = PEDIR_REAL
        asistente.ruta_config = lambda: os.path.join(tempfile.gettempdir(),
                                                     "asistente_test.json")

    print("== utilidades ==")
    check("resumen_error", "Sin conexion" in asistente.resumen_error(
        asistente.ErrorAsistente("Sin conexion a internet.", "DNS")))
    check("resumen_error generico",
          asistente.resumen_error(ValueError("x")).startswith(
              "No se pudo completar"))
    check("conversacion_de",
          asistente.conversacion_de("hola") == [{"rol": "usuario",
                                                 "texto": "hola"}])
    check("ayuda menciona LM Studio",
          "LM Studio" in ayuda_texto()
          and "no te pide clave" in ayuda_texto(), "ayuda del asistente")
    check("licencia tiene chat", "chat" in licencia.FUNCIONES)
    check("nombre de la funcion chat",
          "asistente" in licencia.NOMBRE_FUNCION["chat"].lower(),
          licencia.NOMBRE_FUNCION["chat"])
    check("mensaje de compra de chat",
          "Asistente" in licencia.mensaje_compra("chat"),
          licencia.mensaje_compra("chat"))

    print("== proveedores nuevos y paginacion ==")
    check("siete proveedores", len(asistente.ORDEN_PROVEEDORES) == 7,
          asistente.ORDEN_PROVEEDORES)
    for _prov, _url in (("openrouter", "https://openrouter.ai/api/v1"),
                        ("deepseek", "https://api.deepseek.com/v1"),
                        ("groq", "https://api.groq.com/openai/v1")):
        _d = asistente.PROVEEDORES.get(_prov)
        check("%s esta en el catalogo" % _prov, _d is not None, _d)
        if not _d:
            continue
        check("%s es compatible con OpenAI" % _prov, _d["tipo"] == "openai", _d)
        check("%s con su URL oficial" % _prov, _d["url"] == _url, _d["url"])
        check("%s pide clave" % _prov,
              asistente.requiere_clave({"proveedor": _prov}) is True)
        check("url_base de %s" % _prov,
              asistente.url_base({"proveedor": _prov,
                                  "url": ""}).rstrip("/") == _url,
              asistente.url_base({"proveedor": _prov, "url": ""}))
        check("ayuda en espanol de %s" % _prov,
              len(_d.get("ayuda", "")) > 20, _d.get("ayuda"))

    # paginacion: gemini puede devolver varias paginas de modelos
    _pedir_pag = asistente._pedir
    _cuenta_pag = {"n": 0}

    def _paginado(url, metodo="GET", datos=None, cabeceras=None,
                    proveedor=""):
        _cuenta_pag["n"] += 1
        if "pageToken=" in url:
            return {"models": [
                {"name": "models/gemini-ultima",
                 "supportedGenerationMethods": ["generateContent"]}]}
        return {"models": [
            {"name": "models/gemini-lista",
             "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-embed",
             "supportedGenerationMethods": ["embedContent"]}],
            "nextPageToken": "pagina-2"}

    asistente._pedir = _paginado
    try:
        _mods = asistente.listar_modelos({"proveedor": "gemini",
                                          "clave": "k", "modelo": ""})
        check("gemini pagina hasta el final", _cuenta_pag["n"] == 2,
              _cuenta_pag["n"])
        check("une las dos paginas",
              _mods == ["gemini-lista", "gemini-ultima"], _mods)
        check("descarta los que no generan texto",
              "gemini-embed" not in _mods, _mods)
    finally:
        asistente._pedir = _pedir_pag

    # URL final y clave de cada uno de los siete proveedores
    for _prov in asistente.ORDEN_PROVEEDORES:
        _cfg7 = {"proveedor": _prov, "clave": "k", "modelo": "m",
                 "url": ""}
        if _prov == "personalizado":
            _cfg7["url"] = "https://mi-servidor.local/v1"
        try:
            _base7 = asistente.url_base(_cfg7)
            _ok7 = _base7.startswith("http")
        except asistente.ErrorAsistente:
            _ok7 = False
        check("url_base final de %s" % _prov, _ok7, _prov)
        check("requiere_clave de %s" % _prov,
              asistente.requiere_clave({"proveedor": _prov})
              is (_prov != "lmstudio"), _prov)
    # personalizado sin URL sigue pidiendo la direccion
    try:
        asistente.url_base({"proveedor": "personalizado", "url": ""})
        check("personalizado sin URL avisa", False)
    except asistente.ErrorAsistente as exc:
        check("personalizado sin URL avisa", "URL" in str(exc), str(exc))

    # ------------------------------ procesamiento visible y mejores respuestas
    print("== procesamiento visible y respuestas mejores ==")
    check("temperatura fija tecnica",
          asistente.TEMPERATURA == 0.2
          and asistente._abrir(("s", [], "m"))["temperature"] == 0.2
          and asistente._gemini(("s", []))["generationConfig"]["temperature"]
          == 0.2)
    check("historial acotado a 12 mensajes",
          len(asistente._acota_historial(
              [{"rol": "usuario", "texto": "m%d" % k}
               for k in range(30)])) == 12)
    _largos = [{"rol": "usuario", "texto": "x" * 3000} for _k in range(5)]
    _cortos = asistente._acota_historial(_largos)
    check("historial acotado a 6000 caracteres",
          2 <= len(_cortos) <= 3
          and sum(len(m["texto"]) for m in _cortos) <= 6000,
          (len(_cortos), sum(len(m["texto"]) for m in _cortos)))

    _fases = []
    _capturado = {}

    def _pedir_fases(url, metodo="GET", datos=None, cabeceras=None,
                     proveedor="", **kw):
        _capturado["datos"] = datos
        if kw.get("al_respuesta") is not None:
            kw["al_respuesta"](object())
        return {"choices": [{"message": {
                    "content": "Respuesta con estructura.",
                    "reasoning_content": "Pense el caso."},
                    "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 22}}

    db = DB()
    db.check()
    _cfg8 = {"proveedor": "openai", "clave": "k", "modelo": "m", "url": ""}
    asistente._pedir = _pedir_fases
    try:
        _r = asistente.preguntar(
            db, [{"rol": "usuario", "texto": "Hola"}], _cfg8,
            al_estado=_fases.append)
    finally:
        asistente._pedir = PEDIR_REAL
    check("fases conectando y redactando",
          _fases[:2] == ["conectando", "redactando"], _fases)
    check("devuelve el razonamiento", _r.get("razon") == "Pense el caso.",
          _r.get("razon"))
    check("devuelve los segundos",
          isinstance(_r.get("segundos"), (int, float)), _r.get("segundos"))
    check("tokens solo si el proveedor los da",
          _r.get("tokens") == {"entrada": 11, "salida": 22},
          _r.get("tokens"))
    check("respuesta limpia", _r.get("texto") == "Respuesta con estructura.")
    check("un solo intento si hay texto", _r.get("intentos") == 1,
          _r.get("intentos"))

    # las notas de estado no se mandan al modelo
    asistente._pedir = _pedir_fases
    try:
        asistente.preguntar(
            db, [{"rol": "usuario", "texto": "Hola"},
                 {"rol": "sistema", "texto": "Respuesta cancelada."},
                 {"rol": "error", "texto": "Sin conexion."}], _cfg8)
    finally:
        asistente._pedir = PEDIR_REAL
    check("los avisos de estado no van al modelo",
          [m["role"] for m in _capturado["datos"]["messages"]]
          == ["system", "user"], _capturado["datos"]["messages"])

    # cancelacion
    _cancel = asistente.Cancelacion()
    _cancel.set()
    try:
        asistente.preguntar(db, [{"rol": "usuario", "texto": "Hola"}], _cfg8,
                            cancelar=_cancel)
        check("cancelacion antes de empezar", False)
    except asistente.ErrorAsistente as exc:
        check("cancelacion antes de empezar", exc.estado == "cancelado",
              exc.estado)
    try:
        PEDIR_REAL("https://ejemplo.invalido/x", cancelar=_cancel)
        check("pedir cancela sin tocar la red", False)
    except asistente.ErrorAsistente as exc:
        check("pedir cancela sin tocar la red", exc.estado == "cancelado",
              exc.estado)
    check("cancelacion empieza limpia", not asistente.Cancelacion().is_set())

    # casos parecidos y tips con datos reales de la BD
    _fila = db.connect().execute(
        "SELECT controlador FROM soluciones WHERE controlador IS NOT NULL "
        "AND controlador != '' AND LENGTH(controlador) >= 4 LIMIT 1"
    ).fetchone()
    _ctrl = (_fila[0] if _fila else "") or ""
    _casos = asistente.casos_parecidos(db, "mi memoria %s no se lee" % _ctrl)
    check("encuentra casos parecidos en la BD", bool(_casos),
          (_ctrl, len(_casos)))
    check("el caso trae controlador y estado",
          bool(_casos) and _casos[0].get("controlador")
          and _casos[0].get("estado"), _casos[:1])
    check("sin pregunta no hay casos", asistente.casos_parecidos(db, "") == [])
    _ctx = asistente.preparar_contexto(db, pregunta="controlador " + _ctrl)
    check("el contexto cita los casos parecidos",
          "Casos parecidos" in _ctx, _ctx[:120])

    _sys_prot = asistente.mensajes_sistema(
        db, pregunta="memoria protegida, no me deja escribir")
    check("tips de proteccion en el prompt", "Tip de proteccion" in _sys_prot)
    check("estructura obligatoria en el prompt",
          "Diagnostico probable" in _sys_prot
          and "Pasos numerados" in _sys_prot and "Riesgos" in _sys_prot)
    _sys_limpio = asistente.mensajes_sistema(
        db, pregunta="que herramienta uso para un controlador Phison")
    check("sin tema de proteccion no hay tips",
          "Tip de proteccion" not in _sys_limpio)

    check("razonamiento OpenAI-compatible",
          asistente._extrae_abrir_razon(
              {"choices": [{"message": {"content": "a",
                                        "reasoning_content": "b"}}]})
          == ("a", "b"))
    check("razonamiento de Gemini (thought)",
          asistente._extrae_gemini_razon(
              {"candidates": [{"content": {"parts": [
                  {"text": "pienso", "thought": True},
                  {"text": "final"}]}}]}) == ("final", "pienso"))
    check("tokens de Gemini",
          asistente._uso_cuerpo(
              {"usageMetadata": {"promptTokenCount": 3,
                                 "candidatesTokenCount": 4}})
          == {"entrada": 3, "salida": 4})
    check("sin tokens no se inventan",
          asistente._uso_cuerpo({"choices": [{"message": {"content": "x"}}]})
          == {})

    # la BD real queda como estaba
    c = DB().connect()
    filas = c.execute("SELECT COUNT(*) FROM soluciones").fetchone()[0]
    obs = c.execute("SELECT COUNT(*) FROM soluciones "
                    "WHERE observaciones IS NOT NULL").fetchone()[0]
    check("BD real intacta", filas == N0 and obs == OBS0, (filas, obs))

    print()
    if FALLAS:
        print("FALLOS: %d -> %s" % (len(FALLAS), FALLAS))
        return 1
    print("TEST ASISTENTE OK (%d comprobaciones)" % OKS[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
