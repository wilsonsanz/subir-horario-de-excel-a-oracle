"""
Ejemplo de calendario completo para Mayo 2026.
Importa y llama a insert_horarios() desde carga_horarios.py.

Adapta los turnos y grupos según las descripciones EXACTAS
que existen en tu tabla TURNOS_CONDUCTORES.
"""

from carga_horarios import insert_horarios

CALENDARIO_MAYO_2026 = [
    # ---- Día 4 ----
    {"fecha": "2026-05-04", "turno": "06H00-14H00", "grupos": "G5-G6"},
    {"fecha": "2026-05-04", "turno": "14H00-22H00", "grupos": "G3-G7"},
    {"fecha": "2026-05-04", "turno": "22H00-06H00", "grupos": "G2-G9"},
    {"fecha": "2026-05-04", "turno": "LIBRE",        "grupos": "G1-G4-G8"},

    # ---- Día 5 ----
    # {"fecha": "2026-05-05", "turno": "06H00-14H00", "grupos": "G1-G3"},
    # {"fecha": "2026-05-05", "turno": "14H00-22H00", "grupos": "G5"},
    # {"fecha": "2026-05-05", "turno": "22H00-06H00", "grupos": "G7-G9"},
    # {"fecha": "2026-05-05", "turno": "LIBRE",        "grupos": "G2-G4-G6-G8"},

    # Continúa agregando los demás días del mes...
]

if __name__ == "__main__":
    insert_horarios(CALENDARIO_MAYO_2026)
