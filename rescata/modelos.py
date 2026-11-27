"""Modelos de dominio y almacén en memoria."""

from __future__ import annotations

import copy
import itertools
import math
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime

from . import data


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    # factor 1.3: las calles no son línea recta
    return 2 * 6371 * math.asin(math.sqrt(h)) * 1.3


def normalizar(texto: str) -> str:
    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return texto.translate(reemplazos).lower().strip()


def ubicar_zona(zona: str) -> tuple[str, tuple[float, float]]:
    """Devuelve (zona_normalizada, coordenadas). Si no se reconoce, usa el centro."""
    z = normalizar(zona)
    for nombre, coords in data.ZONAS.items():
        if nombre in z or z in nombre:
            return nombre, coords
    return "centro", data.ZONAS["centro"]


@dataclass
class Alimento:
    nombre: str
    categoria: str
    cantidad_kg: float
    horas_para_caducar: float
    apto: bool | None = None
    motivo: str = ""


@dataclass
class Asignacion:
    receptor_id: str
    items: list[dict]  # [{nombre, cantidad_kg}]
    voluntario_id: str | None = None
    distancia_km: float | None = None
    eta_min: int | None = None
    ruta: list[list[float]] = field(default_factory=list)
    entregada: bool = False

    @property
    def kg(self) -> float:
        return round(sum(i["cantidad_kg"] for i in self.items), 2)


@dataclass
class Donacion:
    id: str
    donante: str
    zona: str
    coords: tuple[float, float]
    items: list[Alimento]
    notas: str = ""
    estado: str = "registrada"  # registrada -> verificada -> asignada -> programada -> entregada
    asignaciones: list[Asignacion] = field(default_factory=list)
    justificacion: str = ""
    creada: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    @property
    def kg_aptos(self) -> float:
        return round(sum(i.cantidad_kg for i in self.items if i.apto), 2)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kg_aptos"] = self.kg_aptos
        for a, obj in zip(d["asignaciones"], self.asignaciones):
            a["kg"] = obj.kg
        return d


class Almacen:
    """Estado de la aplicación (en memoria; suficiente para el prototipo)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.reiniciar()

    def reiniciar(self) -> None:
        with getattr(self, "_lock", threading.RLock()):
            self.receptores: dict[str, dict] = {r["id"]: copy.deepcopy(r) for r in data.RECEPTORES_SEMILLA}
            for r in self.receptores.values():
                r["coords"] = data.ZONAS[r["zona"]]
                r["kg_recibidos_hoy"] = 0.0
            self.voluntarios: dict[str, dict] = {v["id"]: copy.deepcopy(v) for v in data.VOLUNTARIOS_SEMILLA}
            for v in self.voluntarios.values():
                v["coords"] = data.ZONAS[v["zona"]]
            self.donaciones: dict[str, Donacion] = {}
            self.notificaciones: list[dict] = []
            self._ids = itertools.count(1)

    def nuevo_id(self) -> str:
        return f"D{next(self._ids):03d}"

    def capacidad_restante(self, receptor_id: str) -> float:
        r = self.receptores[receptor_id]
        return round(max(0.0, r["capacidad_kg_dia"] - r["kg_recibidos_hoy"]), 2)

    def impacto_total(self) -> dict:
        entregado = sum(a.kg for d in self.donaciones.values() for a in d.asignaciones if a.entregada)
        programado = sum(a.kg for d in self.donaciones.values() for a in d.asignaciones)
        return {
            "donaciones": len(self.donaciones),
            "kg_programados": round(programado, 1),
            "kg_entregados": round(entregado, 1),
            "comidas": int(programado / data.KG_POR_COMIDA),
            "co2e_evitado_kg": round(programado * data.KG_CO2E_POR_KG, 1),
            "receptores_beneficiados": len({a.receptor_id for d in self.donaciones.values() for a in d.asignaciones}),
        }


almacen = Almacen()
