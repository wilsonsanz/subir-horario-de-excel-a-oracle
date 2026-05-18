"""
Script de carga automática para la tabla HORARIOS_CONDUCTORES.
Requiere: pip install oracledb python-dotenv
"""

import oracledb
import os
from datetime import datetime
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuración de conexión (cargada desde .env)
# ---------------------------------------------------------------------------
load_dotenv()

DB_USER     = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST     = os.getenv("DB_HOST")
DB_PORT     = os.getenv("DB_PORT", "1521")
DB_SERVICE  = os.getenv("DB_SERVICE")

DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"


# ---------------------------------------------------------------------------
# Función de conexión
# ---------------------------------------------------------------------------
def get_connection() -> oracledb.Connection:
    """Retorna una conexión activa a la base de datos Oracle."""
    return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DSN)


# ---------------------------------------------------------------------------
# get_mappings()
# ---------------------------------------------------------------------------
def get_mappings() -> tuple[dict, dict]:
    """
    Consulta las tablas de catálogo y devuelve dos diccionarios:
      - grupos_map  : { 'G1': 2, 'G2': 3, ... }
      - turnos_map  : { '06H00-14H00': 1, 'LIBRE': 4, ... }

    Returns:
        (grupos_map, turnos_map)
    """
    grupos_map: dict[str, int] = {}
    turnos_map: dict[str, int] = {}

    with get_connection() as conn:
        with conn.cursor() as cur:
            # --- Grupos ---
            cur.execute("SELECT ID_GRUPO, NOMBRE FROM GRUPOS_CONDUCTORES")
            for row in cur.fetchall():
                id_grupo, nombre = row
                grupos_map[nombre.strip().upper()] = id_grupo

            # --- Turnos ---
            cur.execute("SELECT ID_TURNO, DESCRIPCION FROM TURNOS_CONDUCTORES")
            for row in cur.fetchall():
                id_turno, descripcion = row
                turnos_map[descripcion.strip().upper()] = id_turno

    return grupos_map, turnos_map


# ---------------------------------------------------------------------------
# insert_horarios()
# ---------------------------------------------------------------------------
def insert_horarios(lista_datos: list[dict]) -> None:
    """
    Inserta registros en HORARIOS_CONDUCTORES.

    Cada elemento de `lista_datos` debe tener la forma:
        {
            "fecha":  "2026-05-04",          # str YYYY-MM-DD o datetime.date
            "turno":  "06H00-14H00",         # descripción del turno (upper)
            "grupos": "G5-G6"                # uno o varios grupos separados por '-'
        }

    La función separa los grupos con split('-'), resuelve los IDs en los
    catálogos y ejecuta una inserción masiva con executemany().
    """
    grupos_map, turnos_map = get_mappings()

    # Construir lista plana de filas (fecha, id_turno, id_grupo)
    rows: list[tuple] = []

    for item in lista_datos:
        # --- Fecha ---
        fecha_raw = item["fecha"]
        if isinstance(fecha_raw, str):
            fecha = datetime.strptime(fecha_raw, "%Y-%m-%d").date()
        else:
            fecha = fecha_raw  # ya es datetime.date

        # --- Turno ---
        turno_key = item["turno"].strip().upper()
        id_turno = turnos_map.get(turno_key)
        if id_turno is None:
            raise ValueError(
                f"Turno '{turno_key}' no encontrado en TURNOS_CONDUCTORES. "
                f"Valores disponibles: {list(turnos_map.keys())}"
            )

        # --- Grupos (puede venir 'G1', 'G1-G6', 'G1-G4-G8', etc.) ---
        partes_grupo = [g.strip().upper() for g in item["grupos"].split("-")]
        for nombre_grupo in partes_grupo:
            id_grupo = grupos_map.get(nombre_grupo)
            if id_grupo is None:
                raise ValueError(
                    f"Grupo '{nombre_grupo}' no encontrado en GRUPOS_CONDUCTORES. "
                    f"Valores disponibles: {list(grupos_map.keys())}"
                )
            rows.append((fecha, id_turno, id_grupo))

    if not rows:
        print("No hay filas para insertar.")
        return

    sql = """
        INSERT INTO HORARIOS_CONDUCTORES (FECHA, ID_TURNO, ID_GRUPO)
        VALUES (:1, :2, :3)
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(sql, rows)
        conn.commit()

    print(f"{len(rows)} fila(s) insertada(s) correctamente en HORARIOS_CONDUCTORES.")


# ---------------------------------------------------------------------------
# Ejemplo: calendario del 4 de mayo
# ---------------------------------------------------------------------------
#
# Imagen de referencia (4 de mayo):
#   Mañana  (06H00-14H00) : G5-G6
#   Tarde   (14H00-22H00) : G3-G7
#   Noche   (22H00-06H00) : G2-G9
#   Libre                 : G1-G4-G8
#
EJEMPLO_04_MAYO = [
    {"fecha": "2026-05-04", "turno": "06H00-14H00", "grupos": "G5-G6"},
    {"fecha": "2026-05-04", "turno": "14H00-22H00", "grupos": "G3-G7"},
    {"fecha": "2026-05-04", "turno": "22H00-06H00", "grupos": "G2-G9"},
    {"fecha": "2026-05-04", "turno": "LIBRE",        "grupos": "G1-G4-G8"},
]


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Puedes reemplazar EJEMPLO_04_MAYO por tu lista completa del mes
    datos_a_insertar = EJEMPLO_04_MAYO

    print(f"Iniciando carga de {len(datos_a_insertar)} entradas de calendario...")
    insert_horarios(datos_a_insertar)
