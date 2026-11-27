"""Datos semilla del Área Metropolitana de Guadalajara (AMG).

Todas las organizaciones y personas son FICTICIAS, creadas para la demostración.
Las coordenadas de las zonas son aproximadas.
"""

from __future__ import annotations

# Zonas conocidas del AMG -> (lat, lon) aproximados
ZONAS: dict[str, tuple[float, float]] = {
    "centro": (20.6767, -103.3475),
    "chapultepec": (20.6736, -103.3707),
    "americana": (20.6720, -103.3650),
    "providencia": (20.6930, -103.3880),
    "santa tere": (20.6835, -103.3620),
    "zapopan": (20.7206, -103.3916),
    "andares": (20.7097, -103.4127),
    "tlaquepaque": (20.6407, -103.3110),
    "tonala": (20.6236, -103.2342),
    "oblatos": (20.6950, -103.3050),
    "miravalle": (20.6050, -103.3500),
    "las aguilas": (20.6390, -103.4180),
    "iteso": (20.6080, -103.4150),
    "abastos": (20.6560, -103.3920),
    "huentitan": (20.7280, -103.3270),
    "tlajomulco": (20.4733, -103.4436),
    "el salto": (20.5200, -103.1800),
    "minerva": (20.6745, -103.3920),
}

# Categorías de alimentos y reglas de inocuidad simplificadas
CATEGORIAS = {
    "preparado": {"etiqueta": "Comida preparada", "requiere_frio": True, "min_horas": 2},
    "lacteo_carne": {"etiqueta": "Lácteos, carnes y huevo", "requiere_frio": True, "min_horas": 4},
    "fruta_verdura": {"etiqueta": "Frutas y verduras", "requiere_frio": False, "min_horas": 6},
    "panaderia": {"etiqueta": "Panadería y tortillas", "requiere_frio": False, "min_horas": 3},
    "no_perecedero": {"etiqueta": "Abarrotes no perecederos", "requiere_frio": False, "min_horas": 0},
}

RECEPTORES_SEMILLA = [
    {
        "id": "R1",
        "nombre": "Comedor Comunitario Santa Cecilia",
        "tipo": "comedor",
        "zona": "oblatos",
        "poblacion": "Niñas, niños y adultos mayores",
        "personas_atendidas": 180,
        "capacidad_kg_dia": 60,
        "tiene_refrigeracion": True,
        "necesidades": {"preparado": 0.9, "lacteo_carne": 0.8, "fruta_verdura": 0.7, "panaderia": 0.5, "no_perecedero": 0.6},
        "prioridad": 1.0,
    },
    {
        "id": "R2",
        "nombre": "Albergue Casa Esperanza",
        "tipo": "albergue",
        "zona": "centro",
        "poblacion": "Personas en situación de calle y migrantes",
        "personas_atendidas": 90,
        "capacidad_kg_dia": 40,
        "tiene_refrigeracion": True,
        "necesidades": {"preparado": 1.0, "lacteo_carne": 0.6, "fruta_verdura": 0.6, "panaderia": 0.8, "no_perecedero": 0.5},
        "prioridad": 0.95,
    },
    {
        "id": "R3",
        "nombre": "Banco de Alimentos Comunitario del Sur",
        "tipo": "banco_alimentos",
        "zona": "tlaquepaque",
        "poblacion": "Familias en pobreza alimentaria",
        "personas_atendidas": 1200,
        "capacidad_kg_dia": 500,
        "tiene_refrigeracion": True,
        "necesidades": {"preparado": 0.2, "lacteo_carne": 0.7, "fruta_verdura": 0.9, "panaderia": 0.6, "no_perecedero": 1.0},
        "prioridad": 0.8,
    },
    {
        "id": "R4",
        "nombre": "Estancia Infantil Pequeños Gigantes",
        "tipo": "estancia_infantil",
        "zona": "miravalle",
        "poblacion": "Primera infancia",
        "personas_atendidas": 70,
        "capacidad_kg_dia": 25,
        "tiene_refrigeracion": False,
        "necesidades": {"preparado": 0.3, "lacteo_carne": 0.4, "fruta_verdura": 1.0, "panaderia": 0.7, "no_perecedero": 0.6},
        "prioridad": 1.0,
    },
    {
        "id": "R5",
        "nombre": "Comedor Parroquial San Juan Bosco",
        "tipo": "comedor",
        "zona": "zapopan",
        "poblacion": "Adultos mayores",
        "personas_atendidas": 120,
        "capacidad_kg_dia": 45,
        "tiene_refrigeracion": True,
        "necesidades": {"preparado": 0.8, "lacteo_carne": 0.5, "fruta_verdura": 0.6, "panaderia": 0.9, "no_perecedero": 0.4},
        "prioridad": 0.85,
    },
    {
        "id": "R6",
        "nombre": "Red Vecinal Tonalá Solidaria",
        "tipo": "red_vecinal",
        "zona": "tonala",
        "poblacion": "Familias de artesanos",
        "personas_atendidas": 300,
        "capacidad_kg_dia": 120,
        "tiene_refrigeracion": False,
        "necesidades": {"preparado": 0.4, "lacteo_carne": 0.3, "fruta_verdura": 0.8, "panaderia": 0.8, "no_perecedero": 0.9},
        "prioridad": 0.9,
    },
]

VOLUNTARIOS_SEMILLA = [
    {"id": "V1", "nombre": "Ana (voluntaria)", "zona": "chapultepec", "vehiculo": "auto", "refrigerado": False, "capacidad_kg": 80, "disponible": True},
    {"id": "V2", "nombre": "Luis (voluntario)", "zona": "tlaquepaque", "vehiculo": "camioneta refrigerada", "refrigerado": True, "capacidad_kg": 600, "disponible": True},
    {"id": "V3", "nombre": "Sofía (voluntaria)", "zona": "zapopan", "vehiculo": "auto con hielera", "refrigerado": True, "capacidad_kg": 60, "disponible": True},
    {"id": "V5", "nombre": "Mateo (voluntario)", "zona": "abastos", "vehiculo": "camioneta de carga", "refrigerado": False, "capacidad_kg": 500, "disponible": True},
    {"id": "V4", "nombre": "Diego (voluntario)", "zona": "oblatos", "vehiculo": "bicicleta de carga", "refrigerado": False, "capacidad_kg": 30, "disponible": True},
]

# Factores de impacto (estimaciones; ver docs/01_vision_y_alcance.md para fuentes)
KG_POR_COMIDA = 0.5          # ~0.5 kg de alimento por comida servida
KG_CO2E_POR_KG = 2.5         # huella de carbono media del alimento desperdiciado (FAO 2013)
VELOCIDAD_URBANA_KMH = 22.0  # velocidad promedio en tráfico urbano del AMG
MINUTOS_MANIOBRA = 10        # carga/descarga por parada
