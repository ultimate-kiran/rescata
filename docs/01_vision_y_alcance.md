# Documento de Visión y Alcance — Rescata

**Proyecto:** Rescata — agentes de IA contra el desperdicio de alimentos
**Hackathon:** Hackathon Agéntico SoftwareChido 2026B (ITESO, Diseño de Software)
**ODS principal:** ODS 2 — Hambre cero · **ODS secundario:** ODS 12 — Producción y consumo responsables (meta 12.3)
**Versión:** 1.0 · noviembre 2026

---

## 1. Contexto y problema

En México se desperdician millones de toneladas de alimentos al año (el Banco Mundial estimó alrededor de 20 millones de toneladas en 2017), mientras millones de personas viven con inseguridad alimentaria. En el Área Metropolitana de Guadalajara (AMG) lo vemos todos los días: panaderías que tiran el pan del día, restaurantes con charolas que sobran tras el servicio, y bodegas del Mercado de Abastos que descartan fruta madura pero perfectamente comestible.

Los comedores comunitarios, albergues y bancos de alimentos **sí quieren** esa comida, pero el rescate falla por tres razones de coordinación, no de voluntad:

1. **Tiempo.** La comida preparada dura pocas horas. Coordinar por llamadas y grupos de WhatsApp toma más tiempo del que el alimento resiste.
2. **Emparejamiento.** El donante no sabe qué organización necesita qué, cuál tiene refrigeración ni cuál ya está llena hoy.
3. **Logística y confianza.** Falta quien recoja, en un vehículo adecuado, y la garantía de que el alimento es seguro.

## 2. Visión

> *Que ningún alimento comestible del AMG termine en la basura mientras alguien a pocos kilómetros tiene hambre.*

Rescata es un **sistema multiagente** en el que cualquier negocio reporta su excedente en lenguaje natural, como lo haría por WhatsApp, y en segundos un equipo de agentes de IA:

- entiende el mensaje,
- verifica la inocuidad,
- elige a qué receptores enviar cada kilo,
- asigna un voluntario con el vehículo correcto y una ruta que llega antes de que caduque,
- avisa a todos los actores y
- mide el impacto (comidas, CO₂e evitado, personas alcanzadas).

## 3. ¿Por qué una solución *agéntica*?

| Tarea | Por qué no basta un formulario o reglas fijas | Qué hace el agente |
|---|---|---|
| Entender el reporte | Los donantes escriben "4 charolas de arroz con pollo, aguantan 5 horas", no llenan formularios | Extrae alimentos, categoría, kg y caducidad; estima lo que falte |
| Decidir la distribución | Hay que equilibrar necesidad, cercanía, capacidad, refrigeración y población vulnerable | Razona con los candidatos y **divide** la donación cuando conviene |
| Recuperarse de errores | Las reglas fallan cuando un receptor está lleno | Lee el error de la herramienta, **se corrige** y reintenta |
| Comunicar | Cada actor necesita un mensaje distinto | Redacta mensajes específicos y cálidos |

**Principio de diseño — IA que decide, reglas que protegen.** El LLM (OpenAI GPT-5.4 mini) orquesta y decide, pero las reglas críticas (inocuidad, cadena de frío, capacidad y caducidad) viven en herramientas deterministas y verificables. El agente no puede asignar leche a un receptor sin refrigeración aunque lo intente: la herramienta lo rechaza y el agente corrige.

## 4. Actores e interesados

| Actor | Necesidad | Beneficio |
|---|---|---|
| **Donante** (panadería, restaurante, frutería, supermercado) | Deshacerse del excedente rápido y sin papeleo | Reporta en 10 segundos y ve el impacto social de su donación |
| **Receptor** (comedor, albergue, banco de alimentos, estancia infantil) | Recibir lo que necesita y puede almacenar | Declara sus necesidades y capacidad; recibe solo lo útil |
| **Voluntario** | Saber qué recoger, dónde y por qué ruta | Ruta clara y tiempo estimado |
| **Coordinador de la red** | Visibilidad y métricas para donantes y fondeadores | Tablero de impacto en tiempo real |
| **API de LLM — OpenAI (sistema externo)** | — | Motor de razonamiento del Coordinador |

## 5. Alcance

### 5.1 Dentro del alcance (MVP entregado)

| # | Caso de uso | Estado |
|---|---|---|
| CU1 | Reportar excedente en lenguaje natural | ✅ |
| CU2 | Verificar inocuidad (caducidad mínima por categoría y cadena de frío) | ✅ |
| CU3 | Emparejar receptores con puntaje multicriterio y dividir donaciones | ✅ |
| CU4 | Programar la recolección (voluntario, vehículo, ruta y ETA contra la caducidad) | ✅ |
| CU5 | Notificar a donante, receptores y voluntarios (WhatsApp simulado) | ✅ |
| CU6 | El receptor actualiza sus necesidades y su capacidad diaria | ✅ |
| CU7 | El coordinador consulta el tablero de impacto y el mapa | ✅ |
| CU8 | Confirmar la entrega y cerrar el ciclo | ✅ |

Además, el MVP tiene tres motores intercambiables: **OpenAI** (`gpt-5.4-mini` con *function calling*), **Claude** (`claude-opus-5-5`, alternativo) y un **motor local de reglas** sin red. El motor local sirve de respaldo, para pruebas automatizadas y para demos sin conexión.

### 5.2 Fuera del alcance (versiones futuras)

- Integración real con la API de WhatsApp Business (hoy los mensajes se simulan).
- Ruteo con tráfico real (hoy se usa distancia geodésica × 1.3 y una velocidad urbana promedio).
- Autenticación y roles; persistencia en base de datos (hoy los datos viven en memoria).
- Recibos deducibles de impuestos para donantes.
- Predicción de excedentes por día y hora con datos históricos.

## 6. Supuestos y restricciones

- Las organizaciones y personas de la demo son **ficticias**; las coordenadas de las zonas del AMG son aproximadas.
- Las reglas de inocuidad son una simplificación académica. No sustituyen la normativa sanitaria aplicable (p. ej. NOM-251-SSA1-2009) ni la revisión humana en sitio.
- Factores de impacto (estimaciones):
  - ~0.5 kg de alimento por comida.
  - ~2.5 kg CO₂e por kg de alimento desperdiciado. Este promedio se deriva de FAO (2013), *Food Wastage Footprint*: ~3.3 Gt CO₂e por ~1.3 Gt de alimento desperdiciado.

## 7. Arquitectura en una línea

`Donante → API FastAPI → Agente Coordinador (OpenAI) → herramientas de 6 agentes especialistas → Almacén → Tablero web + mapa`.
Detalle en [`docs/02_diseno_uml.md`](02_diseno_uml.md).

## 8. Viabilidad

**Técnica.**
- Python + FastAPI y la API de OpenAI (con soporte alternativo para Claude).
- Las reglas críticas son deterministas y tienen pruebas automatizadas (`pytest`, 8 pruebas, entre ellas una de autocorrección del agente).
- Si no hay API key o conexión, el sistema cae automáticamente al motor local.

**Económica.**
- Cada donación requiere ~7 a 9 llamadas de herramientas en una sola conversación con esfuerzo `low`. Eso cuesta del orden de centavos de dólar por donación (a precios de lista de la API).
- Una sola donación de 20 kg evita ~50 kg CO₂e y aporta ~40 comidas.
- El hospedaje cabe en un servidor pequeño (≈ USD 5–10/mes).

**Modelo de sostenibilidad.**
- Gratis para receptores.
- Patrocinio de empresas donantes a cambio de reportes de impacto ESG.
- Alianzas con bancos de alimentos y gobierno municipal.

## 9. Indicadores de éxito

| Indicador | Meta piloto (3 meses, 1 municipio) |
|---|---|
| Tiempo de reporte a asignación | < 1 minuto (hoy: horas) |
| Kg rescatados | 5 toneladas |
| Comidas | 10,000 |
| % de rescates entregados antes de caducar | > 95 % |
| Donantes activos | 30 negocios |

## 10. Riesgos y mitigación

| Riesgo | Mitigación |
|---|---|
| El LLM se equivoca al interpretar | Las herramientas validan todo; los errores regresan al agente para que corrija; la traza queda visible |
| Alimento inseguro | Reglas conservadoras; el voluntario confirma en sitio; trazabilidad por ID |
| Falla de la API de IA | Respaldo automático al motor local; *fallback* de modelo del lado del servidor |
| Baja adopción de donantes | Canal conversacional (sin apps nuevas) y reporte de impacto para su marca |

## 11. Equipo

| Integrante | Rol |
|---|---|
| _Nombre 1_ | Agentes y backend |
| _Nombre 2_ | UI, mapa y tablero |
| _Nombre 3_ | Documentación, UML y video |
