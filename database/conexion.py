import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent / "solicitudes.db"


def conectar():
    conexion = sqlite3.connect(DB_PATH)
    conexion.row_factory = sqlite3.Row
    return conexion


def inicializar_db():
    with conectar() as conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS solicitudes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_estudiante TEXT NOT NULL,
                correo_institucional TEXT NOT NULL,
                descripcion TEXT NOT NULL,
                tipo_tramite TEXT NOT NULL,
                prioridad TEXT NOT NULL,
                confianza REAL NOT NULL,
                requisitos_faltantes TEXT NOT NULL DEFAULT '[]',
                requiere_revision INTEGER NOT NULL,
                motivo_revision TEXT,
                estado TEXT NOT NULL
                    CHECK (estado IN ('registrado', 'en_revision')),
                clave_idempotencia TEXT NOT NULL UNIQUE,
                fecha_registro TEXT NOT NULL
            )
        """)

        # Migraciones compatibles con la base existente del prototipo.
        columnas = {
            fila[1]
            for fila in conexion.execute(
                "PRAGMA table_info(solicitudes)"
            ).fetchall()
        }

        migraciones = {
            "estudiante_id": "TEXT",
            "conversacion_id": "TEXT",
            "estado_atencion": "TEXT NOT NULL DEFAULT 'en_espera'",
            "fecha_actualizacion": "TEXT",
            "fecha_cierre": "TEXT",
            "calificacion": "INTEGER",
            "comentario_calificacion": "TEXT",
            "fecha_calificacion": "TEXT",
        }

        for nombre, definicion in migraciones.items():
            if nombre not in columnas:
                conexion.execute(
                    f"ALTER TABLE solicitudes ADD COLUMN {nombre} {definicion}"
                )

        conexion.execute("""
            UPDATE solicitudes
            SET estudiante_id = COALESCE(estudiante_id, correo_institucional),
                estado_atencion = COALESCE(estado_atencion, 'en_espera'),
                fecha_actualizacion = COALESCE(fecha_actualizacion, fecha_registro)
            WHERE estudiante_id IS NULL
               OR estado_atencion IS NULL
               OR fecha_actualizacion IS NULL
        """)

        conexion.execute("""
            CREATE TABLE IF NOT EXISTS notificaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                estudiante_id TEXT NOT NULL,
                solicitud_id INTEGER,
                tipo TEXT NOT NULL,
                contenido TEXT NOT NULL,
                simulada INTEGER NOT NULL DEFAULT 1,
                fecha TEXT NOT NULL,
                FOREIGN KEY (solicitud_id) REFERENCES solicitudes(id)
            )
        """)


def registrar_solicitud(datos: dict) -> dict:
    fecha = datetime.now(timezone.utc).isoformat()

    try:
        with conectar() as conexion:
            cursor = conexion.execute("""
                INSERT INTO solicitudes (
                    nombre_estudiante,
                    correo_institucional,
                    descripcion,
                    tipo_tramite,
                    prioridad,
                    confianza,
                    requisitos_faltantes,
                    requiere_revision,
                    motivo_revision,
                    estado,
                    clave_idempotencia,
                    fecha_registro,
                    estudiante_id,
                    conversacion_id,
                    estado_atencion,
                    fecha_actualizacion
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                datos["nombre_estudiante"],
                datos["correo_institucional"],
                datos["descripcion"],
                datos["tipo_tramite"],
                datos["prioridad"],
                datos["confianza"],
                datos.get("requisitos_faltantes", "[]"),
                int(datos["requiere_revision"]),
                datos.get("motivo_revision"),
                datos["estado"],
                datos["clave_idempotencia"],
                fecha,
                datos.get("estudiante_id") or datos["correo_institucional"],
                datos.get("conversacion_id"),
                datos.get("estado_atencion", "en_espera"),
                fecha
            ))

            return {
                "ok": True,
                "id": cursor.lastrowid,
                "codigo_ticket": f"T-{cursor.lastrowid:04d}",
                "estado": datos["estado"]
            }

    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed" not in str(error):
            raise

        with conectar() as conexion:
            existente = conexion.execute(
                """
                SELECT id, estado FROM solicitudes
                WHERE clave_idempotencia = ?
                """,
                (datos["clave_idempotencia"],)
            ).fetchone()

        return {
            "ok": False,
            "duplicado": True,
            "id": existente["id"] if existente else None,
            "codigo_ticket": (
                f"T-{existente['id']:04d}"
                if existente else None
            ),
            "estado": existente["estado"] if existente else None
        }


def listar_solicitudes():
    with conectar() as conexion:
        filas = conexion.execute(
            "SELECT * FROM solicitudes ORDER BY id DESC"
        ).fetchall()

        return [dict(fila) for fila in filas]


def obtener_solicitud(solicitud_id: int, estudiante_id: str | None = None):
    """Obtiene un ticket y, si se indica, verifica su propietario."""
    consulta = "SELECT * FROM solicitudes WHERE id = ?"
    parametros: list = [solicitud_id]

    if estudiante_id is not None:
        consulta += " AND estudiante_id = ?"
        parametros.append(estudiante_id)

    with conectar() as conexion:
        fila = conexion.execute(consulta, parametros).fetchone()

    if not fila:
        return None

    resultado = dict(fila)
    resultado["codigo_ticket"] = f"T-{resultado['id']:04d}"
    return resultado


def listar_solicitudes_estudiante(estudiante_id: str) -> list[dict]:
    with conectar() as conexion:
        filas = conexion.execute(
            """
            SELECT * FROM solicitudes
            WHERE estudiante_id = ? OR correo_institucional = ?
            ORDER BY id DESC
            """,
            (estudiante_id, estudiante_id)
        ).fetchall()

    resultados = []
    for fila in filas:
        resultado = dict(fila)
        resultado["codigo_ticket"] = f"T-{resultado['id']:04d}"
        resultados.append(resultado)
    return resultados


def actualizar_estado_atencion(
    solicitud_id: int,
    estado_atencion: str,
    *,
    estudiante_id: str | None = None,
    administrativo: bool = False
) -> dict | None:
    estados = {"en_espera", "en_atencion", "atendido", "cerrado"}
    if estado_atencion not in estados:
        raise ValueError("Estado de atención no permitido")

    if not administrativo:
        raise PermissionError("Solo una operación administrativa puede cambiar el estado")

    fecha = datetime.now(timezone.utc).isoformat()
    fecha_cierre = fecha if estado_atencion in {"atendido", "cerrado"} else None

    with conectar() as conexion:
        conexion.execute(
            """
            UPDATE solicitudes
            SET estado_atencion = ?, fecha_actualizacion = ?, fecha_cierre = ?
            WHERE id = ?
            """ + (" AND estudiante_id = ?" if estudiante_id else ""),
            (
                (estado_atencion, fecha, fecha_cierre, solicitud_id, estudiante_id)
                if estudiante_id
                else (estado_atencion, fecha, fecha_cierre, solicitud_id)
            )
        )

    return obtener_solicitud(solicitud_id, estudiante_id)


def registrar_calificacion(
    solicitud_id: int,
    estudiante_id: str,
    calificacion: int,
    comentario: str = ""
) -> dict:
    if calificacion not in range(1, 6):
        raise ValueError("La calificación debe estar entre 1 y 5")

    with conectar() as conexion:
        fila = conexion.execute(
            """
            SELECT estado_atencion, calificacion
            FROM solicitudes
            WHERE id = ? AND estudiante_id = ?
            """,
            (solicitud_id, estudiante_id)
        ).fetchone()

        if not fila:
            raise PermissionError("Ticket no disponible para este estudiante")
        if fila["estado_atencion"] not in {"atendido", "cerrado"}:
            raise ValueError("El ticket aún no está cerrado")
        if fila["calificacion"] is not None:
            raise ValueError("El ticket ya tiene una calificación")

        fecha = datetime.now(timezone.utc).isoformat()
        conexion.execute(
            """
            UPDATE solicitudes
            SET calificacion = ?, comentario_calificacion = ?,
                fecha_calificacion = ?
            WHERE id = ? AND estudiante_id = ?
            """,
            (calificacion, comentario.strip(), fecha, solicitud_id, estudiante_id)
        )

    return obtener_solicitud(solicitud_id, estudiante_id)


def registrar_notificacion(
    estudiante_id: str,
    tipo: str,
    contenido: str,
    solicitud_id: int | None = None
) -> dict:
    fecha = datetime.now(timezone.utc).isoformat()
    with conectar() as conexion:
        cursor = conexion.execute(
            """
            INSERT INTO notificaciones
                (estudiante_id, solicitud_id, tipo, contenido, simulada, fecha)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (estudiante_id, solicitud_id, tipo, contenido, fecha)
        )
    return {"id": cursor.lastrowid, "simulada": True, "fecha": fecha}


def listar_notificaciones(estudiante_id: str) -> list[dict]:
    with conectar() as conexion:
        filas = conexion.execute(
            """
            SELECT * FROM notificaciones
            WHERE estudiante_id = ?
            ORDER BY id DESC
            """,
            (estudiante_id,)
        ).fetchall()
    return [dict(fila) for fila in filas]
