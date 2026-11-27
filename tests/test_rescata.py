import json

import pytest
from fastapi.testclient import TestClient

from rescata import herramientas as h
from rescata.agentes import CoordinadorClaude, CoordinadorLocal, CoordinadorOpenAI, interpretar_mensaje
from rescata.app import app
from rescata.modelos import Almacen


@pytest.fixture
def alm():
    return Almacen()


def _registrar(alm, items):
    return h.registrar_donacion(alm, "Prueba", "Chapultepec", items)["donacion_id"]


def test_inocuidad_rechaza_caducado_y_tiempo_insuficiente(alm):
    did = _registrar(alm, [
        {"nombre": "pan", "categoria": "panaderia", "cantidad_kg": 5, "horas_para_caducar": 10},
        {"nombre": "fresas", "categoria": "fruta_verdura", "cantidad_kg": 2, "horas_para_caducar": 0},
        {"nombre": "guisado", "categoria": "preparado", "cantidad_kg": 3, "horas_para_caducar": 1},
    ])
    res = h.verificar_inocuidad(alm, did)
    aptos = {a["nombre"]: a["apto"] for a in res["alimentos"]}
    assert aptos == {"pan": True, "fresas": False, "guisado": False}
    assert res["kg_aptos"] == 5


def test_asignacion_respeta_refrigeracion_y_capacidad(alm):
    did = _registrar(alm, [{"nombre": "leche", "categoria": "lacteo_carne", "cantidad_kg": 10, "horas_para_caducar": 48}])
    h.verificar_inocuidad(alm, did)
    with pytest.raises(h.ErrorHerramienta, match="refrigeración"):
        h.asignar_receptores(alm, did, [{"receptor_id": "R4", "items": [{"nombre": "leche", "cantidad_kg": 10}]}], "x")
    with pytest.raises(h.ErrorHerramienta, match="solo hay"):
        h.asignar_receptores(alm, did, [{"receptor_id": "R1", "items": [{"nombre": "leche", "cantidad_kg": 20}]}], "x")


def test_capacidad_excedida_obliga_a_dividir(alm):
    did = _registrar(alm, [{"nombre": "pan", "categoria": "panaderia", "cantidad_kg": 100, "horas_para_caducar": 24}])
    h.verificar_inocuidad(alm, did)
    with pytest.raises(h.ErrorHerramienta, match="Divide"):
        h.asignar_receptores(alm, did, [{"receptor_id": "R2", "items": [{"nombre": "pan", "cantidad_kg": 100}]}], "x")


def test_flujo_local_completo_divide_y_programa(alm):
    eventos = list(CoordinadorLocal().ejecutar(alm, "Somos Frutería Don Chuy en el Abastos: 700 kg de jitomate"))
    herramientas = [e["herramienta"] for e in eventos if e["tipo"] == "paso"]
    assert herramientas == ["registrar_donacion", "verificar_inocuidad", "buscar_receptores", "asignar_receptores",
                            "programar_recoleccion", "enviar_notificaciones", "calcular_impacto"]
    assert not any(e.get("error") for e in eventos if e["tipo"] == "paso")
    don = next(iter(alm.donaciones.values()))
    assert len(don.asignaciones) >= 2  # 700 kg excede a cualquier receptor
    assert all(alm.capacidad_restante(r) >= 0 for r in alm.receptores)
    assert eventos[-1]["tipo"] == "fin"


def test_interpretar_mensaje_espanol():
    r = interpretar_mensaje("Hola, soy Panadería La Espiga en Chapultepec. Tengo 15 kg de pan dulce que vence hoy "
                            "y 4 charolas de arroz con pollo")
    assert r["donante"] == "Panadería La Espiga"
    assert r["zona"] == "chapultepec"
    assert {i["nombre"]: i["categoria"] for i in r["items"]} == {"pan dulce": "panaderia", "arroz": "preparado"}
    assert r["items"][1]["cantidad_kg"] == 12


def test_mensaje_sin_alimentos(alm):
    eventos = list(CoordinadorLocal().ejecutar(alm, "hola, ¿cómo funciona?"))
    assert eventos[-1]["tipo"] == "fin" and eventos[-1]["donacion_id"] is None


class _Bloque:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _ClienteFalso:
    """Simula a Claude: se equivoca de capacidad, recibe el error y se corrige."""

    def __init__(self):
        self.beta = self
        self.messages = self
        self.turno = 0

    def create(self, **kw):
        self.turno += 1
        usar = lambda n, i: _Bloque(type="tool_use", id=f"t{self.turno}", name=n, input=i)
        guion = {
            1: [usar("registrar_donacion", {"donante": "Pan", "zona": "Centro", "notas": "",
                                            "items": [{"nombre": "pan", "categoria": "panaderia", "cantidad_kg": 70,
                                                       "horas_para_caducar": 20}]})],
            2: [usar("verificar_inocuidad", {"donacion_id": "D001"})],
            3: [usar("asignar_receptores", {"donacion_id": "D001", "justificacion": "x",
                                            "asignaciones": [{"receptor_id": "R2", "items": [{"nombre": "pan", "cantidad_kg": 70}]}]})],
            4: [usar("asignar_receptores", {"donacion_id": "D001", "justificacion": "dividir",
                                            "asignaciones": [{"receptor_id": "R2", "items": [{"nombre": "pan", "cantidad_kg": 40}]},
                                                             {"receptor_id": "R3", "items": [{"nombre": "pan", "cantidad_kg": 30}]}]})],
        }
        if self.turno in guion:
            return _Bloque(stop_reason="tool_use", content=guion[self.turno])
        return _Bloque(stop_reason="end_turn", content=[_Bloque(type="text", text="Listo")])


def test_coordinador_claude_se_autocorrige(alm):
    coord = CoordinadorClaude.__new__(CoordinadorClaude)
    import anthropic
    coord._anthropic, coord.cliente = anthropic, _ClienteFalso()
    eventos = [e for e in coord.ejecutar(alm, "msg") if e["tipo"] in ("paso", "fin")]
    errores = [e for e in eventos if e["tipo"] == "paso" and e["error"]]
    assert len(errores) == 1 and "Divide" in errores[0]["error"]
    assert len(alm.donaciones["D001"].asignaciones) == 2
    assert eventos[-1] == {"tipo": "fin", "resumen": "Listo", "donacion_id": "D001"}


class _OpenAIFalso:
    """Simula a OpenAI con el mismo guion: error de capacidad y autocorrección."""

    def __init__(self):
        self.chat = self
        self.completions = self
        self.guion = _ClienteFalso()

    def create(self, **kw):
        from openai.types.chat import ChatCompletionMessage

        r = self.guion.create()
        if r.stop_reason == "end_turn":
            msg = {"role": "assistant", "content": "Listo"}
        else:
            msg = {"role": "assistant", "content": None, "tool_calls": [
                {"id": b.id, "type": "function", "function": {"name": b.name, "arguments": json.dumps(b.input)}}
                for b in r.content]}
        return _Bloque(choices=[_Bloque(message=ChatCompletionMessage.model_validate(msg))])


def test_coordinador_openai_se_autocorrige(alm):
    coord = CoordinadorOpenAI.__new__(CoordinadorOpenAI)
    import openai
    coord._openai, coord.cliente = openai, _OpenAIFalso()
    eventos = [e for e in coord.ejecutar(alm, "msg") if e["tipo"] in ("paso", "fin")]
    errores = [e for e in eventos if e["tipo"] == "paso" and e["error"]]
    assert len(errores) == 1 and "Divide" in errores[0]["error"]
    assert len(alm.donaciones["D001"].asignaciones) == 2
    assert eventos[-1] == {"tipo": "fin", "resumen": "Listo", "donacion_id": "D001"}


def test_api_flujo_completo(monkeypatch):
    monkeypatch.setenv("RESCATA_ENGINE", "local")
    c = TestClient(app)
    c.post("/api/reiniciar")
    r = c.post("/api/donaciones", json={"mensaje": "Soy Panadería La Espiga en Chapultepec, 15 kg de pan que vence hoy"})
    eventos = [json.loads(l) for l in r.text.splitlines()]
    fin = eventos[-1]
    assert fin["tipo"] == "fin" and fin["donacion"]["estado"] == "programada"
    a = fin["donacion"]["asignaciones"][0]
    assert c.post(f"/api/donaciones/{fin['donacion_id']}/entregas/{a['receptor_id']}").json()["estado"] == "entregada"
    assert c.put("/api/receptores/R1", json={"necesidades": {"panaderia": 1.0}}).json()["necesidades"]["panaderia"] == 1.0
    est = c.get("/api/estado").json()
    assert est["impacto"]["kg_entregados"] == 15 and est["motor"] == "local"
