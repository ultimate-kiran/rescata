# 🌱 Rescata — agentes de IA contra el desperdicio de alimentos

**Hackathon Agéntico SoftwareChido 2026B · ITESO**
**ODS 2 Hambre cero · ODS 12 Producción y consumo responsables (meta 12.3)**

Una panadería escribe *"tengo 15 kg de pan dulce que vence hoy"* y, en segundos, un equipo de **agentes de IA** hace lo siguiente:

1. entiende el mensaje,
2. verifica que el alimento sea seguro,
3. elige qué comedor o albergue lo necesita más,
4. asigna un voluntario con el vehículo adecuado y una ruta que llega antes de que caduque,
5. avisa a todos y
6. mide el impacto (comidas, CO₂e evitado, personas alcanzadas).

![Rescata en acción: agentes, inocuidad y ruta de rescate](docs/img/demo.jpg)

## ¿Por qué es agéntico?

El **Agente Coordinador** (OpenAI `gpt-5.4-mini` con *function calling*; también admite Claude) dirige a 6 agentes especialistas expuestos como herramientas:

| Agente | Herramienta | Qué decide |
|---|---|---|
| Recepción | `registrar_donacion` | Extrae alimentos, categoría, kg y caducidad del texto libre |
| Inocuidad | `verificar_inocuidad` | Qué es apto y qué requiere cadena de frío |
| Emparejamiento | `buscar_receptores`, `asignar_receptores` | A quién va cada kilo; divide la donación si conviene |
| Logística | `programar_recoleccion` | Voluntario, vehículo, ruta y ETA contra la caducidad |
| Comunicación | `enviar_notificaciones` | Mensajes para donante, receptores y voluntarios |
| Impacto | `calcular_impacto` | Comidas, CO₂e y personas alcanzadas |

**IA que decide, reglas que protegen.** Las reglas críticas (inocuidad, refrigeración, capacidad) viven en herramientas deterministas. Si el agente intenta algo inválido, la herramienta devuelve el error, el agente **se autocorrige** y reintenta. Esto se ve en vivo en la interfaz y está cubierto por pruebas.

## Demo rápida

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt

# Opción A: con OpenAI (recomendada)
# Crea un archivo .env con OPENAI_API_KEY=sk-... (la app lo carga sola; .env no se sube a git)
uvicorn rescata.app:app --port 8000

# Opción B: sin API key ni red (motor local de reglas)
set RESCATA_ENGINE=local
uvicorn rescata.app:app --port 8000
```

Abre <http://localhost:8000>, usa uno de los mensajes de ejemplo y pulsa **Enviar a los agentes**.

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `OPENAI_API_KEY` | — | Activa el motor OpenAI |
| `RESCATA_ENGINE` | `auto` | `auto`, `openai`, `claude` o `local` |
| `RESCATA_OPENAI_MODEL` | `gpt-5.4-mini` | Modelo de OpenAI |
| `RESCATA_OPENAI_EFFORT` | `none` | Razonamiento de OpenAI (Chat Completions con herramientas requiere `none`) |
| `ANTHROPIC_API_KEY` | — | Motor alternativo Claude |
| `RESCATA_MODEL` | `claude-opus-5-5` | Modelo de Claude |
| `RESCATA_EFFORT` | `low` | Esfuerzo de razonamiento de Claude (`low`, `medium` o `high`) |

## Casos de uso implementados

| CU | Descripción | Dónde verlo |
|---|---|---|
| CU1 | Reportar excedente en lenguaje natural | Panel 1 |
| CU2 | Verificar inocuidad (caducidad y cadena de frío) | Panel 2, agente Inocuidad |
| CU3 | Emparejar receptores y dividir donaciones | Panel 2, agente Emparejamiento |
| CU4 | Programar la recolección con ruta y ETA | Panel 2 y mapa |
| CU5 | Notificar actores | Pestaña **Notificaciones** |
| CU6 | El receptor actualiza necesidades y capacidad | Pestaña **Receptores y necesidades** |
| CU7 | Tablero de impacto | KPIs superiores y mapa |
| CU8 | Confirmar entrega | Pestaña **Entregas** |

## Entregables

- 📄 [Documento de Visión y Alcance](docs/01_vision_y_alcance.md)
- 📐 [Diagramas UML](docs/02_diseno_uml.md): casos de uso, componentes, clases y secuencia ([fuentes PlantUML](docs/uml/))
- 🎬 [Guion del video demo](docs/03_guion_video.md)
- 💻 Código: este repositorio

## Estructura

```
rescata/
  app.py           API FastAPI (streaming NDJSON de eventos de agentes)
  agentes.py       CoordinadorOpenAI, CoordinadorClaude y CoordinadorLocal (respaldo)
  herramientas.py  6 agentes especialistas: reglas de negocio + esquemas de herramientas
  modelos.py       Modelo de dominio y almacén
  data.py          Datos semilla del AMG (ficticios)
  static/          UI web (HTML, CSS, JS, Leaflet)
tests/             Pruebas pytest (incluye la autocorrección del agente)
docs/              Visión, UML, guion del video
```

## Pruebas

```bash
pytest -q
```

## Notas

- Las organizaciones, voluntarios y donantes de la demo son **ficticios**; las coordenadas son aproximadas.
- Las reglas de inocuidad son una simplificación académica y no sustituyen la normativa sanitaria.
- Factores de impacto estimados: ~0.5 kg por comida y ~2.5 kg CO₂e por kg de alimento desperdiciado (FAO, 2013).

## Equipo

| Integrante | Rol |
|---|---|
| Kiran ([@ultimate-kiran](https://github.com/ultimate-kiran)) | Agentes, backend, UI, documentación y video |

Licencia MIT.
