"""API web de Rescata (FastAPI)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data
from .agentes import crear_coordinador
from .herramientas import ErrorHerramienta, confirmar_entrega
from .modelos import almacen

ESTATICOS = Path(__file__).parent / "static"

app = FastAPI(title="Rescata", description="Agentes contra el desperdicio de alimentos (ODS 2 y 12)")
app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")


class MensajeDonante(BaseModel):
    mensaje: str = Field(min_length=3, max_length=2000)


class ActualizarNecesidades(BaseModel):
    necesidades: dict[str, float] | None = None
    capacidad_kg_dia: float | None = Field(default=None, ge=0, le=5000)


@app.get("/")
def inicio():
    return FileResponse(ESTATICOS / "index.html")


@app.get("/api/estado")
def estado():
    coord = crear_coordinador()
    return {
        "motor": coord.motor,
        "impacto": almacen.impacto_total(),
        "categorias": {k: v["etiqueta"] for k, v in data.CATEGORIAS.items()},
        "receptores": [{**r, "capacidad_restante_kg": almacen.capacidad_restante(r["id"])}
                       for r in almacen.receptores.values()],
        "voluntarios": list(almacen.voluntarios.values()),
        "donaciones": [d.to_dict() for d in reversed(list(almacen.donaciones.values()))],
        "notificaciones": list(reversed(almacen.notificaciones[-30:])),
    }


@app.post("/api/donaciones")
def reportar_excedente(cuerpo: MensajeDonante):
    """CU1: el donante reporta un excedente; los agentes lo procesan (eventos NDJSON en vivo)."""
    coordinador = crear_coordinador()

    def flujo():
        with almacen._lock:
            yield json.dumps({"tipo": "inicio", "motor": coordinador.motor}, ensure_ascii=False) + "\n"
            for evento in coordinador.ejecutar(almacen, cuerpo.mensaje):
                if evento["tipo"] == "fin" and evento.get("donacion_id") in almacen.donaciones:
                    evento["donacion"] = almacen.donaciones[evento["donacion_id"]].to_dict()
                yield json.dumps(evento, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(flujo(), media_type="application/x-ndjson")


@app.put("/api/receptores/{receptor_id}")
def actualizar_receptor(receptor_id: str, cuerpo: ActualizarNecesidades):
    """CU6: un receptor actualiza sus necesidades y capacidad."""
    r = almacen.receptores.get(receptor_id)
    if r is None:
        raise HTTPException(404, "Receptor no encontrado")
    if cuerpo.necesidades:
        for cat, valor in cuerpo.necesidades.items():
            if cat not in data.CATEGORIAS:
                raise HTTPException(422, f"Categoría inválida: {cat}")
            r["necesidades"][cat] = max(0.0, min(1.0, valor))
    if cuerpo.capacidad_kg_dia is not None:
        r["capacidad_kg_dia"] = cuerpo.capacidad_kg_dia
    return {**r, "capacidad_restante_kg": almacen.capacidad_restante(receptor_id)}


@app.post("/api/donaciones/{donacion_id}/entregas/{receptor_id}")
def entregar(donacion_id: str, receptor_id: str):
    """CU8: el voluntario/receptor confirma la entrega."""
    try:
        return confirmar_entrega(almacen, donacion_id, receptor_id)
    except ErrorHerramienta as e:
        raise HTTPException(404, str(e)) from e


@app.post("/api/reiniciar")
def reiniciar():
    almacen.reiniciar()
    return {"ok": True}
