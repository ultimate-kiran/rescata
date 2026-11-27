"""Herramientas de dominio que usan los agentes.

Cada herramienta es una función determinista (reglas de negocio verificables).
El agente decide CUÁNDO y CON QUÉ argumentos llamarlas; las reglas críticas
(inocuidad, capacidad, cadena de frío, caducidad) se validan aquí, no en el LLM.
"""

from __future__ import annotations

from typing import Any

from . import data
from .modelos import Alimento, Almacen, Asignacion, Donacion, haversine_km, ubicar_zona


class ErrorHerramienta(Exception):
    """Error de validación que se devuelve al agente para que corrija."""


def _donacion(alm: Almacen, donacion_id: str):
    d = alm.donaciones.get(donacion_id)
    if d is None:
        raise ErrorHerramienta(f"No existe la donación {donacion_id}")
    return d


# ---------------------------------------------------------------- herramientas

def registrar_donacion(alm: Almacen, donante: str, zona: str, items: list[dict], notas: str = "") -> dict:
    if not items:
        raise ErrorHerramienta("La donación debe incluir al menos un alimento")
    alimentos = []
    for it in items:
        cat = it.get("categoria")
        if cat not in data.CATEGORIAS:
            raise ErrorHerramienta(f"Categoría inválida '{cat}'. Usa una de {list(data.CATEGORIAS)}")
        kg = float(it.get("cantidad_kg", 0))
        if kg <= 0:
            raise ErrorHerramienta(f"Cantidad inválida para {it.get('nombre')}")
        alimentos.append(Alimento(nombre=it["nombre"], categoria=cat, cantidad_kg=round(kg, 2),
                                  horas_para_caducar=float(it.get("horas_para_caducar", 24))))
    zona_n, coords = ubicar_zona(zona)
    don = Donacion(id=alm.nuevo_id(), donante=donante or "Donante anónimo", zona=zona_n, coords=coords,
                   items=alimentos, notas=notas)
    alm.donaciones[don.id] = don
    return {"donacion_id": don.id, "zona_detectada": zona_n,
            "total_kg": round(sum(a.cantidad_kg for a in alimentos), 2), "items": len(alimentos)}


def verificar_inocuidad(alm: Almacen, donacion_id: str) -> dict:
    d = _donacion(alm, donacion_id)
    resultado = []
    for a in d.items:
        regla = data.CATEGORIAS[a.categoria]
        if a.horas_para_caducar <= 0:
            a.apto, a.motivo = False, "Producto caducado"
        elif a.horas_para_caducar < regla["min_horas"]:
            a.apto, a.motivo = False, (f"Tiempo restante ({a.horas_para_caducar:g} h) menor al mínimo seguro "
                                       f"de {regla['min_horas']} h para {regla['etiqueta'].lower()}")
        else:
            a.apto = True
            a.motivo = "Requiere cadena de frío" if regla["requiere_frio"] else "Apto"
        resultado.append({"nombre": a.nombre, "categoria": a.categoria, "kg": a.cantidad_kg, "apto": a.apto,
                          "requiere_frio": regla["requiere_frio"], "horas_para_caducar": a.horas_para_caducar,
                          "motivo": a.motivo})
    d.estado = "verificada"
    return {"donacion_id": d.id, "kg_aptos": d.kg_aptos, "alimentos": resultado}


def buscar_receptores(alm: Almacen, donacion_id: str, max_resultados: int = 6) -> dict:
    d = _donacion(alm, donacion_id)
    aptos = [a for a in d.items if a.apto]
    if not aptos:
        return {"donacion_id": d.id, "candidatos": [], "aviso": "No hay alimentos aptos para redistribuir"}
    total = sum(a.cantidad_kg for a in aptos)
    necesita_frio = any(data.CATEGORIAS[a.categoria]["requiere_frio"] for a in aptos)
    candidatos = []
    for r in alm.receptores.values():
        cap = alm.capacidad_restante(r["id"])
        if cap <= 0:
            continue
        dist = haversine_km(d.coords, r["coords"])
        necesidad = sum(r["necesidades"].get(a.categoria, 0) * a.cantidad_kg for a in aptos) / total
        cercania = max(0.0, 1 - dist / 30)
        ajuste = min(1.0, cap / total)
        frio_ok = r["tiene_refrigeracion"] or not necesita_frio
        score = 100 * (0.40 * necesidad + 0.25 * cercania + 0.20 * ajuste + 0.15 * r["prioridad"])
        if not frio_ok:
            score *= 0.5
        candidatos.append({
            "receptor_id": r["id"], "nombre": r["nombre"], "zona": r["zona"], "poblacion": r["poblacion"],
            "distancia_km": round(dist, 1), "capacidad_restante_kg": cap,
            "tiene_refrigeracion": r["tiene_refrigeracion"],
            "necesidad_por_categoria": {a.categoria: r["necesidades"].get(a.categoria, 0) for a in aptos},
            "puntaje": round(score, 1),
        })
    candidatos.sort(key=lambda c: c["puntaje"], reverse=True)
    return {"donacion_id": d.id, "kg_aptos": round(total, 2), "requiere_frio": necesita_frio,
            "candidatos": candidatos[:max_resultados]}


def asignar_receptores(alm: Almacen, donacion_id: str, asignaciones: list[dict], justificacion: str) -> dict:
    d = _donacion(alm, donacion_id)
    disponibles = {a.nombre: a.cantidad_kg for a in d.items if a.apto}
    categorias = {a.nombre: a.categoria for a in d.items}
    usado: dict[str, float] = {}
    nuevas: list[Asignacion] = []
    for asg in asignaciones:
        rid = asg["receptor_id"]
        r = alm.receptores.get(rid)
        if r is None:
            raise ErrorHerramienta(f"Receptor {rid} no existe")
        kg_receptor = 0.0
        for it in asg["items"]:
            nombre = it["nombre"]
            if nombre not in disponibles:
                raise ErrorHerramienta(f"'{nombre}' no es un alimento apto de esta donación. Aptos: {list(disponibles)}")
            if data.CATEGORIAS[categorias[nombre]]["requiere_frio"] and not r["tiene_refrigeracion"]:
                raise ErrorHerramienta(f"{r['nombre']} no tiene refrigeración; no puede recibir '{nombre}'")
            usado[nombre] = usado.get(nombre, 0) + float(it["cantidad_kg"])
            kg_receptor += float(it["cantidad_kg"])
        if kg_receptor > alm.capacidad_restante(rid) + 1e-6:
            raise ErrorHerramienta(f"{r['nombre']} solo puede recibir {alm.capacidad_restante(rid)} kg hoy "
                                   f"(se intentó asignar {kg_receptor:g} kg). Divide la donación.")
        nuevas.append(Asignacion(receptor_id=rid, items=[{"nombre": i["nombre"], "cantidad_kg": float(i["cantidad_kg"])}
                                                         for i in asg["items"]]))
    for nombre, kg in usado.items():
        if kg > disponibles[nombre] + 1e-6:
            raise ErrorHerramienta(f"Se asignaron {kg:g} kg de '{nombre}' pero solo hay {disponibles[nombre]:g} kg")
    for a in nuevas:
        alm.receptores[a.receptor_id]["kg_recibidos_hoy"] += a.kg
    d.asignaciones, d.justificacion, d.estado = nuevas, justificacion, "asignada"
    sin_asignar = {n: round(disponibles[n] - usado.get(n, 0), 2) for n in disponibles if disponibles[n] - usado.get(n, 0) > 0.01}
    return {"donacion_id": d.id, "asignaciones": [{"receptor": alm.receptores[a.receptor_id]["nombre"], "kg": a.kg}
                                                  for a in nuevas], "sin_asignar": sin_asignar}


def programar_recoleccion(alm: Almacen, donacion_id: str) -> dict:
    d = _donacion(alm, donacion_id)
    if not d.asignaciones:
        raise ErrorHerramienta("Primero asigna receptores con asignar_receptores")
    categorias = {a.nombre: a.categoria for a in d.items}
    horas = {a.nombre: a.horas_para_caducar for a in d.items}
    rutas = []
    ocupados: set[str] = set()
    for asg in d.asignaciones:
        r = alm.receptores[asg.receptor_id]
        frio = any(data.CATEGORIAS[categorias[i["nombre"]]]["requiere_frio"] for i in asg.items)
        caducidad_min = min(horas[i["nombre"]] for i in asg.items) * 60
        mejores = []
        for v in alm.voluntarios.values():
            if not v["disponible"] or v["id"] in ocupados:
                continue
            if frio and not v["refrigerado"]:
                continue
            if v["capacidad_kg"] < asg.kg:
                continue
            km = haversine_km(v["coords"], d.coords) + haversine_km(d.coords, r["coords"])
            mejores.append((km, v))
        if not mejores:  # permitir reutilizar voluntario si no hay otro
            for v in alm.voluntarios.values():
                if v["disponible"] and (not frio or v["refrigerado"]) and v["capacidad_kg"] >= asg.kg:
                    km = haversine_km(v["coords"], d.coords) + haversine_km(d.coords, r["coords"])
                    mejores.append((km, v))
        if not mejores:
            rutas.append({"receptor": r["nombre"], "estado": "sin_voluntario",
                          "aviso": "No hay voluntario con vehículo adecuado; se notificará al coordinador"})
            continue
        km, v = min(mejores, key=lambda x: x[0])
        eta = int(km / data.VELOCIDAD_URBANA_KMH * 60 + 2 * data.MINUTOS_MANIOBRA)
        asg.voluntario_id, asg.distancia_km, asg.eta_min = v["id"], round(km, 1), eta
        asg.ruta = [list(v["coords"]), list(d.coords), list(r["coords"])]
        ocupados.add(v["id"])
        rutas.append({"receptor": r["nombre"], "voluntario": v["nombre"], "vehiculo": v["vehiculo"],
                      "distancia_km": asg.distancia_km, "eta_min": eta,
                      "margen_antes_de_caducar_min": int(caducidad_min - eta),
                      "estado": "a_tiempo" if eta < caducidad_min else "riesgo_caducidad"})
    d.estado = "programada"
    return {"donacion_id": d.id, "rutas": rutas}


def enviar_notificaciones(alm: Almacen, donacion_id: str, mensaje_donante: str, mensaje_receptores: str,
                          mensaje_voluntarios: str) -> dict:
    d = _donacion(alm, donacion_id)
    enviados = [{"para": d.donante, "rol": "donante", "canal": "WhatsApp (simulado)", "mensaje": mensaje_donante}]
    for a in d.asignaciones:
        enviados.append({"para": alm.receptores[a.receptor_id]["nombre"], "rol": "receptor",
                         "canal": "WhatsApp (simulado)", "mensaje": mensaje_receptores})
        if a.voluntario_id:
            enviados.append({"para": alm.voluntarios[a.voluntario_id]["nombre"], "rol": "voluntario",
                             "canal": "WhatsApp (simulado)", "mensaje": mensaje_voluntarios})
    for e in enviados:
        e["donacion_id"] = d.id
    alm.notificaciones.extend(enviados)
    return {"donacion_id": d.id, "enviados": len(enviados)}


def calcular_impacto(alm: Almacen, donacion_id: str) -> dict:
    d = _donacion(alm, donacion_id)
    kg = sum(a.kg for a in d.asignaciones)
    return {"donacion_id": d.id, "kg_rescatados": round(kg, 1), "comidas_estimadas": int(kg / data.KG_POR_COMIDA),
            "co2e_evitado_kg": round(kg * data.KG_CO2E_POR_KG, 1),
            "personas_alcanzadas": sum(alm.receptores[a.receptor_id]["personas_atendidas"] for a in d.asignaciones)}


def confirmar_entrega(alm: Almacen, donacion_id: str, receptor_id: str) -> dict:
    d = _donacion(alm, donacion_id)
    for a in d.asignaciones:
        if a.receptor_id == receptor_id:
            a.entregada = True
            if all(x.entregada for x in d.asignaciones):
                d.estado = "entregada"
            return {"donacion_id": d.id, "receptor_id": receptor_id, "estado": d.estado}
    raise ErrorHerramienta(f"La donación {donacion_id} no tiene asignación para {receptor_id}")


# ------------------------------------------------- definiciones para Claude

_ITEM = {
    "type": "object",
    "properties": {
        "nombre": {"type": "string", "description": "Nombre corto del alimento, p. ej. 'pan dulce'"},
        "categoria": {"type": "string", "enum": list(data.CATEGORIAS),
                      "description": "preparado=comida cocinada; lacteo_carne=lácteos/carnes/huevo; "
                                     "fruta_verdura; panaderia=pan/tortillas; no_perecedero=abarrotes/enlatados"},
        "cantidad_kg": {"type": "number", "description": "Cantidad en kg (convierte piezas/litros a kg estimados)"},
        "horas_para_caducar": {"type": "number",
                               "description": "Horas hasta que deja de ser seguro consumirlo (estima si no se dice)"},
    },
    "required": ["nombre", "categoria", "cantidad_kg", "horas_para_caducar"],
    "additionalProperties": False,
}

_ID = {"donacion_id": {"type": "string", "description": "ID devuelto por registrar_donacion, p. ej. D001"}}


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"name": name, "description": description, "strict": True,
            "input_schema": {"type": "object", "properties": properties, "required": required,
                             "additionalProperties": False}}


DEFINICIONES = [
    _tool("registrar_donacion",
          "Agente de Recepción: registra un reporte de excedente a partir del mensaje del donante. "
          "Extrae donante, zona del AMG y cada alimento con su categoría, kg y horas para caducar.",
          {"donante": {"type": "string"},
           "zona": {"type": "string", "description": "Colonia/municipio del AMG mencionado (p. ej. Chapultepec, Zapopan)"},
           "items": {"type": "array", "items": _ITEM},
           "notas": {"type": "string", "description": "Detalles útiles: horario, contacto, empaque"}},
          ["donante", "zona", "items", "notas"]),
    _tool("verificar_inocuidad",
          "Agente de Inocuidad: aplica reglas de seguridad alimentaria (caducidad mínima y cadena de frío). "
          "Siempre debe llamarse antes de buscar receptores.", _ID, ["donacion_id"]),
    _tool("buscar_receptores",
          "Agente de Emparejamiento: lista receptores candidatos con puntaje (necesidad, cercanía, "
          "capacidad restante, prioridad social) y si tienen refrigeración.", _ID, ["donacion_id"]),
    _tool("asignar_receptores",
          "Agente de Emparejamiento: decide la distribución final. Puede dividir la donación entre varios "
          "receptores. Respeta capacidad restante y refrigeración; si falla, corrige y vuelve a intentar.",
          {**_ID,
           "asignaciones": {"type": "array", "items": {
               "type": "object",
               "properties": {"receptor_id": {"type": "string"},
                              "items": {"type": "array", "items": {
                                  "type": "object",
                                  "properties": {"nombre": {"type": "string"}, "cantidad_kg": {"type": "number"}},
                                  "required": ["nombre", "cantidad_kg"], "additionalProperties": False}}},
               "required": ["receptor_id", "items"], "additionalProperties": False}},
           "justificacion": {"type": "string", "description": "Por qué esta distribución (1-2 frases)"}},
          ["donacion_id", "asignaciones", "justificacion"]),
    _tool("programar_recoleccion",
          "Agente de Logística: asigna voluntarios con vehículo adecuado (frío si hace falta), calcula "
          "ruta y tiempo estimado y verifica que llegue antes de caducar.", _ID, ["donacion_id"]),
    _tool("enviar_notificaciones",
          "Agente de Comunicación: envía mensajes breves y cálidos en español (WhatsApp simulado) al donante, "
          "a los receptores y a los voluntarios con lo que cada uno debe hacer.",
          {**_ID, "mensaje_donante": {"type": "string"}, "mensaje_receptores": {"type": "string"},
           "mensaje_voluntarios": {"type": "string"}},
          ["donacion_id", "mensaje_donante", "mensaje_receptores", "mensaje_voluntarios"]),
    _tool("calcular_impacto",
          "Agente de Impacto: calcula kg rescatados, comidas, CO2e evitado y personas alcanzadas.",
          _ID, ["donacion_id"]),
]

FUNCIONES = {
    "registrar_donacion": registrar_donacion,
    "verificar_inocuidad": verificar_inocuidad,
    "buscar_receptores": buscar_receptores,
    "asignar_receptores": asignar_receptores,
    "programar_recoleccion": programar_recoleccion,
    "enviar_notificaciones": enviar_notificaciones,
    "calcular_impacto": calcular_impacto,
}

AGENTE_DE_HERRAMIENTA = {
    "registrar_donacion": "Recepción",
    "verificar_inocuidad": "Inocuidad",
    "buscar_receptores": "Emparejamiento",
    "asignar_receptores": "Emparejamiento",
    "programar_recoleccion": "Logística",
    "enviar_notificaciones": "Comunicación",
    "calcular_impacto": "Impacto",
}


def ejecutar(alm: Almacen, nombre: str, argumentos: dict[str, Any]) -> dict:
    if nombre not in FUNCIONES:
        raise ErrorHerramienta(f"Herramienta desconocida: {nombre}")
    return FUNCIONES[nombre](alm, **argumentos)
