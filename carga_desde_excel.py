"""
Lee data.xlsx, resuelve IDs desde Oracle y carga HORARIOS_CONDUCTORES
ordenado por ID_TURNO, ID_GRUPO.

Requiere: pip install oracledb openpyxl python-dotenv
"""
from __future__ import annotations

import os
import oracledb
import openpyxl
from datetime import date
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuración de conexión
# ---------------------------------------------------------------------------
load_dotenv()

DB_USER     = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST     = os.getenv("DB_HOST")
DB_PORT     = os.getenv("DB_PORT", "1521")
DB_SERVICE  = os.getenv("DB_SERVICE")

DSN = f"{DB_HOST}:{DB_PORT}/{DB_SERVICE}"

EXCEL_FILE = "data.xlsx"
ANIO       = 2026   # Año del calendario
MES        = 7      # Julio


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def get_connection() -> oracledb.Connection:
    return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DSN)


def get_mappings() -> tuple[dict, dict]:
    """
    Devuelve:
        grupos_map : { 'G1': id, 'G2': id, ... }
        turnos_map : { '06H00-14H00': id, 'LIBRE': id, ... }
    """
    grupos_map: dict[str, int] = {}
    turnos_map: dict[str, int] = {}

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT ID, GRUPO FROM GRUPOS_CONDUCTORES")
            for id_grupo, nombre in cur.fetchall():
                grupos_map[nombre.strip().upper()] = id_grupo

            cur.execute("SELECT ID, DESCRIPCION FROM TURNOS_CONDUCTORES")
            for id_turno, descripcion in cur.fetchall():
                turnos_map[descripcion.strip().upper()] = id_turno

    return grupos_map, turnos_map


# ---------------------------------------------------------------------------
# Lectura del Excel
# ---------------------------------------------------------------------------
def leer_excel(ruta: str, anio: int, mes: int) -> list[dict]:
    """
    Parsea data.xlsx y devuelve una lista de dicts:
        [{"fecha": date, "turno": str, "grupos": str}, ...]

    Estructura esperada del Excel:
        Fila 1: encabezado (MES, MAYO...)
        Fila 2: días de la semana
        Fila 3: números de día (DIA, 1, 2, 3 ... 31)
        Filas 4+: turno en col A, grupos en cols B..AF
    """
    wb = openpyxl.load_workbook(ruta)
    ws = wb.active

    registros: list[dict] = []

    # Fila 3 (índice 3 en iter_rows) → números de día
    # Fila 4-7 → turnos con sus grupos
    dias: list[int | None] = []
    turnos_data: list[tuple[str, list[str | None]]] = []

    for idx, row in enumerate(ws.iter_rows(values_only=True)):
        if idx == 2:  # Fila 3: DIA, 1, 2, 3 ...
            dias = list(row[1:])  # Saltar columna "DIA"
        elif idx in (3, 4, 5, 6):  # Filas 4-7: turnos
            turno_nombre = str(row[0]).strip().upper() if row[0] else None
            if turno_nombre:
                grupos_por_dia = list(row[1:])  # Saltar columna del nombre
                turnos_data.append((turno_nombre, grupos_por_dia))

    # Construir registros individuales
    for turno_nombre, grupos_por_dia in turnos_data:
        for col_idx, num_dia in enumerate(dias):
            if num_dia is None:
                continue
            try:
                num_dia = int(num_dia)
            except (ValueError, TypeError):
                continue

            grupos_raw = grupos_por_dia[col_idx] if col_idx < len(grupos_por_dia) else None
            if not grupos_raw:
                continue

            fecha = date(anio, mes, num_dia)

            registros.append({
                "fecha":  fecha,
                "turno":  turno_nombre,
                "grupos": str(grupos_raw).strip(),
            })

    return registros


# ---------------------------------------------------------------------------
# Procesamiento: expandir grupos y asignar IDs
# ---------------------------------------------------------------------------
def expandir_y_asignar_ids(
    registros: list[dict],
    grupos_map: dict,
    turnos_map: dict,
) -> list[tuple[date, int, int]]:
    """
    Para cada registro:
      - Separa el campo 'grupos' por '-' (ej: 'G1-G4-G8' → ['G1','G4','G8'])
      - Resuelve ID_TURNO e ID_GRUPO desde los catálogos
      - Devuelve lista de tuplas (FECHA, ID_TURNO, ID_GRUPO)

    La lista final se ordena por ID_TURNO, ID_GRUPO.
    """
    filas: list[tuple[date, int, int]] = []
    errores: list[str] = []

    for rec in registros:
        turno_key = rec["turno"].upper()
        id_turno = turnos_map.get(turno_key)
        if id_turno is None:
            errores.append(f"Turno no encontrado: '{turno_key}'")
            continue

        partes = [g.strip().upper() for g in rec["grupos"].split("-")]
        for nombre_grupo in partes:
            id_grupo = grupos_map.get(nombre_grupo)
            if id_grupo is None:
                errores.append(f"Grupo no encontrado: '{nombre_grupo}' (turno={turno_key}, fecha={rec['fecha']})")
                continue
            filas.append((rec["fecha"], id_turno, id_grupo))

    if errores:
        print("\n[ADVERTENCIAS]")
        for e in errores:
            print(f"  ⚠  {e}")
        print(f"  Total advertencias: {len(errores)}\n")

    # Ordenar por ID_TURNO, luego ID_GRUPO
    filas.sort(key=lambda x: (x[1], x[2]))
    return filas


# ---------------------------------------------------------------------------
# Inserción (con reemplazo: DELETE + INSERT en la misma transacción)
# ---------------------------------------------------------------------------
def insert_horarios(filas: list[tuple[date, int, int]]) -> None:
    if not filas:
        print("No hay filas para insertar.")
        return

    sql_delete = """
        DELETE FROM HORARIOS_CONDUCTORES
        WHERE TRUNC(FECHA, 'MM') = TO_DATE(:1, 'YYYY-MM')
    """
    periodo = f"{ANIO}-{MES:02d}"   # ej. '2026-05'

    sql_max_id = "SELECT NVL(MAX(ID), 0) FROM HORARIOS_CONDUCTORES"

    sql_insert = """
        INSERT INTO HORARIOS_CONDUCTORES (ID, FECHA, ID_TURNO, ID_GRUPO)
        VALUES (:1, :2, :3, :4)
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1) Borrar solo el mes en curso
            cur.execute(sql_delete, [periodo])
            eliminadas = cur.rowcount
            print(f"  {eliminadas} fila(s) de {periodo} eliminadas.")

            # 2) Obtener el nuevo ID de arranque
            cur.execute(sql_max_id)
            max_id = cur.fetchone()[0]
            print(f"  Último ID en tabla: {max_id}. Nuevos IDs desde: {max_id + 1}")

            # 3) Construir filas con ID incremental
            filas_con_id = [
                (max_id + i + 1, fecha, id_turno, id_grupo)
                for i, (fecha, id_turno, id_grupo) in enumerate(filas)
            ]

            cur.executemany(sql_insert, filas_con_id)
        conn.commit()

    print(f"  {len(filas)} fila(s) insertada(s) correctamente en HORARIOS_CONDUCTORES.")


# ---------------------------------------------------------------------------
# Vista previa (sin insertar)
# ---------------------------------------------------------------------------
def previsualizar(filas: list[tuple[date, int, int]], limite: int = 20) -> None:
    print(f"\n{'FECHA':<14} {'ID_TURNO':>9} {'ID_GRUPO':>9}")
    print("-" * 36)
    for f, it, ig in filas[:limite]:
        print(f"{str(f):<14} {it:>9} {ig:>9}")
    if len(filas) > limite:
        print(f"  ... y {len(filas) - limite} fila(s) más.")
    print(f"\nTotal filas generadas: {len(filas)}")


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print(f"Leyendo {EXCEL_FILE}...")
    registros = leer_excel(EXCEL_FILE, ANIO, MES)
    print(f"  Registros leídos del Excel: {len(registros)}")

    print("Obteniendo mapeos de IDs desde Oracle...")
    grupos_map, turnos_map = get_mappings()
    print(f"  Grupos disponibles : {sorted(grupos_map.keys())}")
    print(f"  Turnos disponibles : {sorted(turnos_map.keys())}")

    filas = expandir_y_asignar_ids(registros, grupos_map, turnos_map)

    # --- Vista previa ---
    previsualizar(filas)

    # --- Confirmar antes de insertar ---
    respuesta = input("\n¿Insertar en HORARIOS_CONDUCTORES? (s/n): ").strip().lower()
    if respuesta == "s":
        insert_horarios(filas)
    else:
        print("Inserción cancelada.")
