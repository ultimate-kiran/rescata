# Texto para el formulario de Devpost (copiar y pegar)

**Project name:** Rescata

**Elevator pitch (máx. 200 caracteres):**
Agentes de IA que rescatan comida en Guadalajara: el negocio escribe por chat y los agentes verifican, asignan, rutean y miden el impacto en segundos. ODS 2 y 12.

**Built with:** python, fastapi, openai, gpt-5.4-mini, javascript, leaflet, openstreetmap, pytest

**Try it out:** enlace al repositorio de GitHub · enlace al video de YouTube

---

## Inspiration
En México se desperdician millones de toneladas de alimentos al año, mientras millones de personas viven con inseguridad alimentaria. En Guadalajara, panaderías, restaurantes y bodegas del Abastos tiran comida buena todos los días, y los comedores comunitarios a pocos kilómetros sí la quieren. El problema no es la voluntad: es la **coordinación**. La comida preparada dura horas, y coordinar por llamadas y grupos de WhatsApp toma más.

## What it does
Rescata es un **sistema multiagente**. El donante escribe en lenguaje natural ("nos sobraron 4 charolas de arroz con pollo, aguantan 5 horas") y un **Agente Coordinador** (OpenAI GPT-5.4 mini) dirige a seis especialistas:
- **Recepción**: extrae alimentos, categoría, kg y caducidad.
- **Inocuidad**: rechaza lo caducado y detecta lo que requiere cadena de frío.
- **Emparejamiento**: puntúa a los receptores por necesidad, cercanía, capacidad y población vulnerable, y divide la donación cuando conviene.
- **Logística**: elige voluntario y vehículo (refrigerado si hace falta), y calcula la ruta y una ETA que llegue antes de la caducidad.
- **Comunicación**: mensajes distintos para donante, receptores y voluntarios.
- **Impacto**: comidas, CO₂e evitado y personas alcanzadas.

Los receptores actualizan sus necesidades en tiempo real, los voluntarios confirman entregas y el coordinador ve un tablero con mapa y KPIs.

## How we built it
- Python + FastAPI.
- Bucle de *function calling* de la API de OpenAI (`gpt-5.4-mini`) con herramientas de esquema estricto (motor alternativo: Claude).
- UI en HTML/JS con Leaflet; los pasos de los agentes se transmiten en vivo por NDJSON.
- Principio clave: **IA que decide, reglas que protegen**. Inocuidad, capacidad y refrigeración se validan en herramientas deterministas. Si el agente propone algo inválido, recibe el error y se autocorrige.
- Motor local de reglas como respaldo sin red. 8 pruebas con pytest.

## Challenges we ran into
- Equilibrar la autonomía del agente con la seguridad alimentaria. Lo resolvimos sacando las reglas críticas del prompt y metiéndolas en herramientas verificables.
- Entender el español coloquial con unidades informales ("charolas", "piezas", "para hoy").
- Que la demo nunca falle: el motor de respaldo usa exactamente el mismo flujo de eventos.

## Accomplishments that we're proud of
- Del mensaje a la ruta asignada en segundos, con cada decisión visible y auditable.
- La autocorrección del agente ante reglas de negocio, con una prueba automatizada que la cubre.
- Los 8 casos de uso funcionando de punta a punta.

## What we learned
Diseñar sistemas agénticos es diseñar **herramientas**: buenas descripciones, esquemas estrictos y errores accionables valen más que un prompt largo.

## What's next for Rescata
- Integración real con WhatsApp Business.
- Ruteo con tráfico real.
- Piloto con un banco de alimentos y un municipio del AMG.
- Predicción de excedentes por hora y día.
- Reportes ESG para donantes.

## Entregables
- Documento de Visión y Alcance: `docs/01_vision_y_alcance.md`
- Diagramas UML (casos de uso, componentes, clases, secuencia): `docs/02_diseno_uml.md` y `docs/uml/`
- Código: repositorio de GitHub
- Video demo: YouTube
