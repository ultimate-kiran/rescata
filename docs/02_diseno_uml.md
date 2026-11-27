# Diseño UML — Rescata

GitHub renderiza los diagramas Mermaid de este documento. En [`docs/uml/`](uml/) están las versiones PlantUML (`.puml`), con notación UML formal, para exportarlas a PNG o SVG.

---

## 1. Diagrama de Casos de Uso

```mermaid
flowchart LR
    Donante(["👤 Donante"])
    Receptor(["👤 Receptor"])
    Voluntario(["👤 Voluntario"])
    Coordinador(["👤 Coordinador de la red"])
    Claude(["🤖 OpenAI API<br/>«sistema externo»"])

    subgraph Rescata["Sistema Rescata"]
        CU1(["CU1 Reportar excedente<br/>en lenguaje natural"])
        CU2(["CU2 Verificar inocuidad"])
        CU3(["CU3 Emparejar receptores"])
        CU4(["CU4 Programar recolección"])
        CU5(["CU5 Notificar actores"])
        CU6(["CU6 Actualizar necesidades<br/>y capacidad"])
        CU7(["CU7 Consultar impacto y mapa"])
        CU8(["CU8 Confirmar entrega"])
    end

    Donante --- CU1
    CU1 -. «include» .-> CU2
    CU1 -. «include» .-> CU3
    CU1 -. «include» .-> CU4
    CU1 -. «include» .-> CU5
    CU1 --- Claude
    Receptor --- CU6
    Receptor --- CU8
    Voluntario --- CU8
    CU5 --- Voluntario
    CU5 --- Receptor
    Coordinador --- CU7
```

| CU | Actor principal | Flujo básico | Flujos alternos |
|---|---|---|---|
| CU1 Reportar excedente | Donante | 1. Escribe el mensaje. 2. El Agente de Recepción extrae los alimentos. 3. Se dispara la cadena CU2→CU5. 4. El donante ve el resumen. | Mensaje sin alimentos → el agente pide los datos faltantes |
| CU2 Verificar inocuidad | Agente de Inocuidad | Revisa horas restantes contra el mínimo de su categoría; marca si requiere frío | Producto caducado → se excluye y se explica al donante |
| CU3 Emparejar receptores | Agente de Emparejamiento | Puntaje = 40 % necesidad + 25 % cercanía + 20 % capacidad + 15 % prioridad social; asigna | Capacidad excedida o sin refrigeración → la herramienta rechaza y el agente divide o reasigna |
| CU4 Programar recolección | Agente de Logística | Elige voluntario y vehículo; calcula ruta y ETA; compara con la caducidad | Sin vehículo refrigerado → aviso al coordinador; ETA > caducidad → riesgo marcado |
| CU5 Notificar | Agente de Comunicación | Mensaje específico a cada rol | — |
| CU6 Actualizar necesidades | Receptor | Ajusta la necesidad por categoría (0–100 %) y la capacidad diaria | Categoría inválida → error 422 |
| CU7 Consultar impacto | Coordinador | KPIs, mapa, entregas y bitácora de mensajes | — |
| CU8 Confirmar entrega | Voluntario o Receptor | Marca la asignación como entregada; la donación pasa a «entregada» al completar todas | Asignación inexistente → 404 |

---

## 2. Diagrama de Componentes

```mermaid
flowchart TB
    subgraph Cliente["Navegador"]
        UI["UI web<br/>index.html · app.js · estilos.css"]
        Leaflet["Leaflet + OpenStreetMap"]
    end

    subgraph Servidor["Servidor Python"]
        API["API REST · FastAPI<br/>rescata/app.py"]
        Fabrica["crear_coordinador()<br/>selección de motor"]
        subgraph Agentes["rescata/agentes.py"]
            CO["CoordinadorOpenAI<br/>bucle de function calling"]
            CC["CoordinadorClaude<br/>alternativo"]
            CL["CoordinadorLocal<br/>motor de reglas / respaldo"]
        end
        Herr["Herramientas de agentes especialistas<br/>rescata/herramientas.py<br/>Recepción · Inocuidad · Emparejamiento<br/>Logística · Comunicación · Impacto"]
        Modelo["Modelo de dominio + Almacén<br/>rescata/modelos.py"]
        Datos["Datos semilla AMG<br/>rescata/data.py"]
    end

    OpenAIAPI[("OpenAI API<br/>gpt-5.4-mini")]
    ClaudeAPI[("Claude API<br/>alternativa")]

    UI -- "HTTP JSON / NDJSON en vivo" --> API
    UI --> Leaflet
    API --> Fabrica --> CO & CC & CL
    CO -- "Chat Completions + tools" --> OpenAIAPI
    CC -- "Messages API + tools" --> ClaudeAPI
    CO --> Herr
    CC --> Herr
    CL --> Herr
    Herr --> Modelo --> Datos
    API --> Modelo
```

**Interfaces expuestas por la API**

| Método | Ruta | Caso de uso |
|---|---|---|
| POST | `/api/donaciones` | CU1–CU5 (respuesta NDJSON con cada paso de los agentes en vivo) |
| GET | `/api/estado` | CU7 |
| PUT | `/api/receptores/{id}` | CU6 |
| POST | `/api/donaciones/{id}/entregas/{receptor}` | CU8 |
| POST | `/api/reiniciar` | Demo |

---

## 3. Diagrama de Clases

```mermaid
classDiagram
    direction LR

    class Coordinador {
        <<interface>>
        +motor: str
        +ejecutar(alm: Almacen, mensaje: str) Iterator~Evento~
    }
    class CoordinadorOpenAI {
        +motor = "openai"
        -cliente: OpenAI
        +ejecutar(alm, mensaje) Iterator~Evento~
    }
    class CoordinadorClaude {
        +motor = "claude"
        -cliente: Anthropic
        +ejecutar(alm, mensaje) Iterator~Evento~
    }
    class CoordinadorLocal {
        +motor = "local"
        +ejecutar(alm, mensaje) Iterator~Evento~
        -interpretar_mensaje(texto) dict
        -repartir(don, candidatos) list
    }
    Coordinador <|.. CoordinadorOpenAI
    Coordinador <|.. CoordinadorClaude
    Coordinador <|.. CoordinadorLocal

    class Herramientas {
        <<module>>
        +registrar_donacion()
        +verificar_inocuidad()
        +buscar_receptores()
        +asignar_receptores()
        +programar_recoleccion()
        +enviar_notificaciones()
        +calcular_impacto()
        +confirmar_entrega()
    }
    CoordinadorOpenAI ..> Herramientas : invoca vía tool_calls
    CoordinadorClaude ..> Herramientas : invoca vía tool_use
    CoordinadorLocal ..> Herramientas : invoca en orden fijo

    class Almacen {
        +receptores: dict
        +voluntarios: dict
        +donaciones: dict~str, Donacion~
        +notificaciones: list
        +capacidad_restante(id) float
        +impacto_total() dict
        +reiniciar()
    }
    class Donacion {
        +id: str
        +donante: str
        +zona: str
        +coords: tuple
        +estado: str
        +justificacion: str
        +kg_aptos() float
    }
    class Alimento {
        +nombre: str
        +categoria: str
        +cantidad_kg: float
        +horas_para_caducar: float
        +apto: bool
        +motivo: str
    }
    class Asignacion {
        +receptor_id: str
        +items: list
        +voluntario_id: str
        +distancia_km: float
        +eta_min: int
        +ruta: list
        +entregada: bool
        +kg() float
    }
    class Receptor {
        +id, nombre, tipo, zona
        +capacidad_kg_dia: float
        +tiene_refrigeracion: bool
        +necesidades: dict
        +prioridad: float
    }
    class Voluntario {
        +id, nombre, zona
        +vehiculo: str
        +refrigerado: bool
        +capacidad_kg: float
    }

    Herramientas ..> Almacen
    Almacen "1" o-- "*" Donacion
    Almacen "1" o-- "*" Receptor
    Almacen "1" o-- "*" Voluntario
    Donacion "1" *-- "1..*" Alimento
    Donacion "1" *-- "0..*" Asignacion
    Asignacion "*" --> "1" Receptor
    Asignacion "*" --> "0..1" Voluntario
```

Estados de una donación: `registrada → verificada → asignada → programada → entregada`.

---

## 4. Diagrama de Secuencia — CU1 Reportar excedente (motor OpenAI, con autocorrección)

```mermaid
sequenceDiagram
    autonumber
    actor D as Donante
    participant UI as UI web
    participant API as API FastAPI
    participant C as CoordinadorOpenAI
    participant L as OpenAI API
    participant H as Herramientas
    participant A as Almacén

    D->>UI: "Somos Frutería Don Chuy en el Abastos: 700 kg de jitomate…"
    UI->>API: POST /api/donaciones
    API->>C: ejecutar(mensaje)
    C->>L: chat.completions.create(system, tools, mensaje)
    L-->>C: tool_call registrar_donacion{donante, zona, items}
    C->>H: registrar_donacion(...)
    H->>A: guardar Donacion D001
    C-->>UI: evento paso (Recepción)
    C->>L: mensaje role=tool
    L-->>C: tool_call verificar_inocuidad(D001)
    C->>H: verificar_inocuidad
    C-->>UI: evento paso (Inocuidad)
    L-->>C: tool_call buscar_receptores(D001)
    C->>H: buscar_receptores → candidatos con puntaje
    L-->>C: tool_call asignar_receptores(700 kg → R3)
    C->>H: asignar_receptores
    H-->>C: ERROR "solo puede recibir 500 kg… Divide la donación"
    C-->>UI: evento paso con error
    C->>L: mensaje role=tool {error}
    L-->>C: tool_call asignar_receptores(500 kg → R3, 120 kg → R6, 80 kg → R1)
    C->>H: asignar_receptores ✓
    L-->>C: tool_call programar_recoleccion(D001)
    C->>H: voluntarios, rutas, ETA vs caducidad
    L-->>C: tool_call enviar_notificaciones(...)
    C->>H: mensajes a donante, receptores y voluntarios
    L-->>C: tool_call calcular_impacto(D001)
    C->>H: kg, comidas, CO2e
    L-->>C: respuesta sin tool_calls + resumen
    C-->>API: evento fin
    API-->>UI: NDJSON (pasos en vivo + fin)
    UI-->>D: resumen, mapa de ruta y KPIs actualizados
```

---

## 5. Decisiones de diseño

1. **Patrón Estrategia** para los motores (`CoordinadorOpenAI` / `CoordinadorClaude` / `CoordinadorLocal`). Comparten interfaz y producen los mismos eventos, así que la UI y las pruebas no dependen del motor.
2. **Herramientas deterministas como «guardarraíles».** El LLM decide, pero no puede violar las reglas de inocuidad, capacidad ni cadena de frío. Los errores regresan al modelo como resultado de la herramienta (`{"error": ...}`) para que el agente se autocorrija.
3. **Esquemas estrictos** (`strict: true`, `additionalProperties: false`) en las herramientas, para que los argumentos del modelo siempre sean válidos.
4. **Streaming NDJSON** de eventos: el usuario ve a cada agente trabajar en tiempo real, lo que hace el proceso transparente y auditable.
5. **Fallback de motor**: OpenAI, Claude o el motor de reglas local cuando no hay credenciales, sin cambiar la UI.
