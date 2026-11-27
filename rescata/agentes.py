"""Orquestación agéntica de Rescata.

Dos motores con la misma interfaz (un generador de eventos):

* CoordinadorClaude  - Claude (claude-opus-5-5) decide qué herramienta usar,
  con qué argumentos, y se autocorrige cuando una regla de negocio falla.
* CoordinadorOpenAI  - el mismo flujo con modelos de OpenAI (function calling).
* CoordinadorLocal   - motor de reglas sin red ni API key (respaldo para demos
  y pruebas). Sigue el mismo flujo de agentes.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from typing import Any

from . import data
from .herramientas import AGENTE_DE_HERRAMIENTA, DEFINICIONES, ErrorHerramienta, ejecutar
from .modelos import Almacen, normalizar



def _cargar_env(ruta: str = ".env") -> None:
    """Carga variables de un archivo .env sin sobrescribir las del entorno."""
    try:
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea and not linea.startswith("#") and "=" in linea:
                    clave, valor = linea.split("=", 1)
                    os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))
    except OSError:
        pass


_cargar_env()

MODELO = os.getenv("RESCATA_MODEL", "claude-opus-5-5")
MODELO_OPENAI = os.getenv("RESCATA_OPENAI_MODEL", "gpt-5.4-mini")
ESFUERZO_OPENAI = os.getenv("RESCATA_OPENAI_EFFORT", "none")  # chat.completions + tools requiere "none"
ESFUERZO = os.getenv("RESCATA_EFFORT", "low")
MAX_TURNOS = 16

SISTEMA = """Eres el Coordinador de Rescata, un sistema multiagente que rescata excedentes de alimentos \
en el Área Metropolitana de Guadalajara y los redistribuye a comedores, albergues y bancos de alimentos \
(ODS 2 Hambre cero y ODS 12 Producción y consumo responsables).

Diriges a seis agentes especialistas, cada uno expuesto como herramienta:
1. Recepción (registrar_donacion) - convierte el mensaje libre del donante en datos estructurados.
2. Inocuidad (verificar_inocuidad) - nunca redistribuyas algo no apto.
3. Emparejamiento (buscar_receptores, asignar_receptores) - elige a quién va cada kilo.
4. Logística (programar_recoleccion) - voluntario, vehículo, ruta y tiempo.
5. Comunicación (enviar_notificaciones) - mensajes a cada actor.
6. Impacto (calcular_impacto) - comidas, CO2e evitado, personas alcanzadas.

Flujo esperado: registrar -> verificar inocuidad -> buscar receptores -> asignar -> programar -> \
notificar -> calcular impacto. Reglas:
- Si un alimento no es apto, no lo asignes y explícale al donante por qué con respeto.
- Prioriza necesidad y poblaciones vulnerables (infancia, adultos mayores), pero evita rutas largas para \
comida preparada. Divide la donación entre varios receptores si excede la capacidad de uno.
- Si una herramienta devuelve error, lee el mensaje, corrige los argumentos y vuelve a llamarla.
- Si el mensaje no es un reporte de excedente de alimentos, no llames herramientas: responde brevemente \
qué información necesitas.
- Estima valores faltantes con criterio (p. ej. "una charola" ~ 3 kg; "para hoy" ~ 8 h) y anótalo en notas.

Al terminar, responde en español con un resumen de 3 a 5 líneas para el coordinador humano: qué se rescató, \
a dónde va, quién recoge y el impacto."""


def _evento(tipo: str, **kw: Any) -> dict:
    return {"tipo": tipo, **kw}


def _paso(nombre: str, entrada: dict, salida: dict | None, error: str | None = None) -> dict:
    return _evento("paso", agente=AGENTE_DE_HERRAMIENTA.get(nombre, "Coordinador"), herramienta=nombre,
                   entrada=entrada, salida=salida, error=error)


def _correr_herramienta(alm: Almacen, nombre: str, entrada: dict) -> tuple[dict | None, str | None]:
    try:
        return ejecutar(alm, nombre, entrada), None
    except ErrorHerramienta as e:
        return None, str(e)
    except (TypeError, KeyError, ValueError) as e:
        return None, f"Argumentos inválidos para {nombre}: {e}"


# --------------------------------------------------------------------- Claude

class CoordinadorClaude:
    motor = "claude"

    def __init__(self, cliente: Any | None = None) -> None:
        import anthropic

        self._anthropic = anthropic
        self.cliente = cliente or anthropic.Anthropic()

    def ejecutar(self, alm: Almacen, mensaje: str) -> Iterator[dict]:
        a = self._anthropic
        mensajes: list[dict] = [{"role": "user", "content": f"Nuevo mensaje de un donante:\n\n{mensaje}"}]
        donacion_id = None
        for _ in range(MAX_TURNOS):
            yield _evento("pensando", agente="Coordinador")
            try:
                resp = self.cliente.beta.messages.create(
                    model=MODELO,
                    max_tokens=16000,
                    system=SISTEMA,
                    tools=DEFINICIONES,
                    messages=mensajes,
                    output_config={"effort": ESFUERZO},
                    betas=["server-side-fallback-2026-07-01"],
                    fallbacks="default",
                )
            except a.AuthenticationError:
                yield _evento("error", mensaje="API key de Anthropic inválida. Usa RESCATA_ENGINE=local para la demo.")
                return
            except a.RateLimitError:
                yield _evento("error", mensaje="Límite de uso de la API alcanzado; intenta en un minuto.")
                return
            except a.APIStatusError as e:
                yield _evento("error", mensaje=f"Error de la API ({e.status_code}): {e.message}")
                return
            except a.APIConnectionError:
                yield _evento("error", mensaje="Sin conexión con la API de Anthropic.")
                return

            if resp.stop_reason == "refusal":
                yield _evento("error", mensaje="El modelo declinó procesar este mensaje.")
                return

            mensajes.append({"role": "assistant", "content": resp.content})
            usos = [b for b in resp.content if b.type == "tool_use"]
            if resp.stop_reason == "pause_turn":
                continue
            if not usos:
                texto = "\n".join(b.text for b in resp.content if b.type == "text").strip()
                yield _evento("fin", resumen=texto, donacion_id=donacion_id)
                return

            resultados = []
            for uso in usos:
                entrada = dict(uso.input)
                salida, error = _correr_herramienta(alm, uso.name, entrada)
                if salida and uso.name == "registrar_donacion":
                    donacion_id = salida["donacion_id"]
                yield _paso(uso.name, entrada, salida, error)
                resultados.append({
                    "type": "tool_result", "tool_use_id": uso.id,
                    "content": json.dumps(salida if error is None else {"error": error}, ensure_ascii=False),
                    **({"is_error": True} if error else {}),
                })
            mensajes.append({"role": "user", "content": resultados})
        yield _evento("fin", resumen="Se alcanzó el máximo de pasos del agente.", donacion_id=donacion_id)


# --------------------------------------------------------------------- OpenAI

HERRAMIENTAS_OPENAI = [
    {"type": "function", "function": {"name": d["name"], "description": d["description"],
                                      "parameters": d["input_schema"], "strict": True}}
    for d in DEFINICIONES
]


class CoordinadorOpenAI:
    motor = "openai"

    def __init__(self, cliente: Any | None = None) -> None:
        import openai

        self._openai = openai
        self.cliente = cliente or openai.OpenAI()

    def ejecutar(self, alm: Almacen, mensaje: str) -> Iterator[dict]:
        o = self._openai
        mensajes: list[dict] = [
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": f"Nuevo mensaje de un donante:\n\n{mensaje}"},
        ]
        donacion_id = None
        for _ in range(MAX_TURNOS):
            yield _evento("pensando", agente="Coordinador")
            try:
                resp = self.cliente.chat.completions.create(
                    model=MODELO_OPENAI,
                    messages=mensajes,
                    tools=HERRAMIENTAS_OPENAI,
                    reasoning_effort=ESFUERZO_OPENAI,
                )
            except o.AuthenticationError:
                yield _evento("error", mensaje="API key de OpenAI inválida. Usa RESCATA_ENGINE=local para la demo.")
                return
            except o.RateLimitError:
                yield _evento("error", mensaje="Límite de uso de la API alcanzado; intenta en un minuto.")
                return
            except o.APIStatusError as e:
                yield _evento("error", mensaje=f"Error de la API ({e.status_code}): {e.message}")
                return
            except o.APIConnectionError:
                yield _evento("error", mensaje="Sin conexión con la API de OpenAI.")
                return

            msg = resp.choices[0].message
            if getattr(msg, "refusal", None):
                yield _evento("error", mensaje="El modelo declinó procesar este mensaje.")
                return
            llamadas = msg.tool_calls or []
            mensajes.append(msg.model_dump(exclude_none=True))
            if not llamadas:
                yield _evento("fin", resumen=(msg.content or "").strip(), donacion_id=donacion_id)
                return

            for ll in llamadas:
                nombre = ll.function.name
                try:
                    entrada = json.loads(ll.function.arguments or "{}")
                    salida, error = _correr_herramienta(alm, nombre, entrada)
                except json.JSONDecodeError:
                    entrada, salida, error = {}, None, "Los argumentos no son JSON válido; vuelve a intentarlo."
                if salida and nombre == "registrar_donacion":
                    donacion_id = salida["donacion_id"]
                yield _paso(nombre, entrada, salida, error)
                mensajes.append({
                    "role": "tool", "tool_call_id": ll.id,
                    "content": json.dumps(salida if error is None else {"error": error}, ensure_ascii=False),
                })
        yield _evento("fin", resumen="Se alcanzó el máximo de pasos del agente.", donacion_id=donacion_id)


# ---------------------------------------------------------------- Local/reglas

_LEXICO = {
    "preparado": ["comida", "guisado", "arroz", "frijoles", "sopa", "tamal", "torta", "sandwich", "menu",
                  "platillo", "pozole", "birria", "lonche", "ensalada preparada", "pasta", "charola"],
    "lacteo_carne": ["leche", "queso", "yogur", "yogurt", "crema", "pollo", "carne", "res", "cerdo", "huevo",
                     "jamon", "pescado", "salchicha"],
    "fruta_verdura": ["fruta", "verdura", "manzana", "platano", "naranja", "jitomate", "tomate", "papa", "cebolla",
                      "zanahoria", "lechuga", "aguacate", "mango", "pepino", "calabaza", "chile", "limon", "sandia",
                      "melon", "papaya", "guayaba", "nopal", "fresa", "uva", "pera", "durazno", "brocoli", "elote"],
    "panaderia": ["pan", "bolillo", "concha", "tortilla", "pastel", "galleta", "birote", "telera", "dona"],
    "no_perecedero": ["arroz crudo", "frijol en grano", "atun", "lata", "enlatado", "pasta seca", "cereal", "aceite",
                      "azucar", "harina", "abarrote", "despensa", "sopa de pasta"],
}
_HORAS_DEFECTO = {"preparado": 6, "lacteo_carne": 48, "fruta_verdura": 72, "panaderia": 24, "no_perecedero": 720}

_PATRON_ITEM = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(kg|kilos?|kilogramos?|litros?|l|lts?|piezas?|pzas?|charolas?|cajas?|bolsas?)\s+(?:de\s+)?"
    r"([a-zñ ]+?)(?=\s*(?:,|\.|;|\by\b|\bque\b|\bpara\b|\bcon\b|\bcaduca|\bvence|\bhoy\b|\bmanana\b|$))")

_PESO_UNIDAD = {"pieza": 0.1, "pza": 0.1, "charola": 3.0, "caja": 10.0, "bolsa": 2.0, "litro": 1.0, "l": 1.0, "lt": 1.0}


def _categoria(nombre: str) -> str:
    n = normalizar(nombre)
    for cat in ("no_perecedero", "lacteo_carne", "panaderia", "fruta_verdura", "preparado"):
        if any(re.search(rf"\b{re.escape(p)}", n) for p in _LEXICO[cat]):
            return cat
    return "preparado"


def _horas(fragmento: str, categoria: str) -> float:
    f = normalizar(fragmento)
    if m := re.search(r"(\d+(?:[.,]\d+)?)\s*(horas?|hrs?|h)\b", f):
        return float(m.group(1).replace(",", "."))
    if m := re.search(r"(\d+)\s*dias?", f):
        return float(m.group(1)) * 24
    if re.search(r"ya (?:caduc|venc)|caducad[oa]s?\b|vencid[oa]s?\b|echad[oa]s? a perder", f):
        return 0
    if "esta noche" in f or "en la noche" in f or "hoy" in f:
        return 6 if categoria != "preparado" else 4
    if "manana" in f:
        return 24
    if "semana" in f:
        return 168
    return _HORAS_DEFECTO[categoria]


def interpretar_mensaje(mensaje: str) -> dict | None:
    """Agente de Recepción sin LLM: extracción por reglas del mensaje en español."""
    texto = normalizar(mensaje)
    donante = "Donante anónimo"
    if m := re.search(r"(?:soy|somos|habla|le escribe|te escribe)\s+(?:de\s+|del\s+|la\s+|el\s+)?(.+?)(?:\s+(?:en|de la colonia|ubicad[oa]s? en)\s|[,.!]|$)",
                      mensaje, flags=re.IGNORECASE):
        donante = m.group(1).strip()
        for z in data.ZONAS:  # quita "de Providencia" al final del nombre
            donante = re.sub(rf"\s+(?:de|del)\s+{z}$", "", donante, flags=re.IGNORECASE)
        donante = donante[:1].upper() + donante[1:60]
    zona = next((z for z in data.ZONAS if z in texto), "centro")
    items = []
    partes = re.split(r"(?<=[.;])\s+|,\s*(?=\d)|\s+y\s+(?=\d)", texto)
    for parte in partes:
        for m in _PATRON_ITEM.finditer(parte):
            cantidad = float(m.group(1).replace(",", "."))
            unidad = m.group(2)
            nombre = m.group(3).strip()
            base = next((u for u in _PESO_UNIDAD if unidad.startswith(u)), None)
            kg = cantidad * _PESO_UNIDAD[base] if base and not unidad.startswith("k") else cantidad
            cat = _categoria(nombre)
            items.append({"nombre": nombre, "categoria": cat, "cantidad_kg": round(kg, 2),
                          "horas_para_caducar": _horas(parte, cat)})
    if not items:
        return None
    return {"donante": donante, "zona": zona, "items": items, "notas": "Extraído por el motor local de reglas"}


class CoordinadorLocal:
    motor = "local"

    def ejecutar(self, alm: Almacen, mensaje: str) -> Iterator[dict]:
        yield _evento("pensando", agente="Coordinador")
        registro = interpretar_mensaje(mensaje)
        if registro is None:
            yield _evento("fin", resumen="No encontré alimentos con cantidad en el mensaje. Ejemplo: "
                                         "'Soy Panadería La Espiga en Chapultepec, tengo 15 kg de pan que vence hoy'.",
                          donacion_id=None)
            return

        def paso(nombre: str, entrada: dict) -> Iterator[dict]:
            salida, error = _correr_herramienta(alm, nombre, entrada)
            yield _paso(nombre, entrada, salida, error)
            if error:
                raise ErrorHerramienta(error)
            resultado.update({nombre: salida})

        resultado: dict[str, dict] = {}
        try:
            yield from paso("registrar_donacion", registro)
            did = resultado["registrar_donacion"]["donacion_id"]
            yield from paso("verificar_inocuidad", {"donacion_id": did})
            yield from paso("buscar_receptores", {"donacion_id": did})
            candidatos = resultado["buscar_receptores"]["candidatos"]
            don = alm.donaciones[did]
            if not candidatos:
                yield _evento("fin", resumen="Ningún alimento pasó la verificación de inocuidad; se notificó al donante.",
                              donacion_id=did)
                return
            asignaciones = _repartir(alm, don, candidatos)
            yield from paso("asignar_receptores", {"donacion_id": did, "asignaciones": asignaciones,
                                                   "justificacion": "Mayor puntaje de necesidad, cercanía y capacidad; "
                                                                    "se divide cuando excede la capacidad del receptor."})
            yield from paso("programar_recoleccion", {"donacion_id": did})
            nombres = ", ".join(alm.receptores[a["receptor_id"]]["nombre"] for a in asignaciones)
            yield from paso("enviar_notificaciones", {
                "donacion_id": did,
                "mensaje_donante": f"¡Gracias, {don.donante}! Tu donación de {don.kg_aptos:g} kg irá a {nombres}. "
                                   "Un voluntario pasará pronto.",
                "mensaje_receptores": f"Rescata: va en camino una donación ({did}). Por favor confirma al recibir.",
                "mensaje_voluntarios": f"Nueva recolección {did} en {don.zona.title()}. Revisa la ruta en la app.",
            })
            yield from paso("calcular_impacto", {"donacion_id": did})
        except ErrorHerramienta as e:
            yield _evento("fin", resumen=f"El flujo se detuvo: {e}", donacion_id=resultado.get("registrar_donacion", {}).get("donacion_id"))
            return
        imp = resultado["calcular_impacto"]
        no_aptos = [a.nombre for a in don.items if not a.apto]
        resumen = (f"Se rescatan {imp['kg_rescatados']:g} kg de {don.donante} ({don.zona.title()}) para {nombres}. "
                   f"Equivale a ~{imp['comidas_estimadas']} comidas y {imp['co2e_evitado_kg']:g} kg CO2e evitados.")
        if no_aptos:
            resumen += f" No aptos por inocuidad: {', '.join(no_aptos)}."
        yield _evento("fin", resumen=resumen, donacion_id=did)


def _repartir(alm: Almacen, don, candidatos: list[dict]) -> list[dict]:
    """Reparto voraz: llena al mejor candidato compatible y pasa al siguiente."""
    pendientes = [{"nombre": a.nombre, "kg": a.cantidad_kg, "frio": data.CATEGORIAS[a.categoria]["requiere_frio"]}
                  for a in don.items if a.apto]
    asignaciones: list[dict] = []
    for c in candidatos:
        cap = c["capacidad_restante_kg"]
        items = []
        for p in pendientes:
            if p["kg"] <= 0.01 or cap <= 0.01 or (p["frio"] and not c["tiene_refrigeracion"]):
                continue
            kg = round(min(p["kg"], cap), 2)
            items.append({"nombre": p["nombre"], "cantidad_kg": kg})
            p["kg"] -= kg
            cap -= kg
        if items:
            asignaciones.append({"receptor_id": c["receptor_id"], "items": items})
        if all(p["kg"] <= 0.01 for p in pendientes):
            break
    return asignaciones


def crear_coordinador():
    motor = os.getenv("RESCATA_ENGINE", "auto").lower()
    if motor == "local":
        return CoordinadorLocal()
    if motor == "claude" or (motor == "auto" and (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))):
        try:
            return CoordinadorClaude()
        except Exception:  # SDK no instalado o sin credenciales
            if motor == "claude":
                raise
    if motor == "openai" or (motor == "auto" and os.getenv("OPENAI_API_KEY")):
        try:
            return CoordinadorOpenAI()
        except Exception:
            if motor == "openai":
                raise
    return CoordinadorLocal()
