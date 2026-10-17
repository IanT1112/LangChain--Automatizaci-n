
import sqlite3
import json
from uuid import uuid4
from datetime import datetime, timezone

from database.conexion import conectar


def ahora():
    return datetime.now(timezone.utc).isoformat()


def inicializar_chat_db():
    """Crea las tablas para conversaciones y mensajes."""

    with conectar() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS conversaciones (
                id TEXT PRIMARY KEY,
                estudiante_id TEXT NOT NULL,
                titulo TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente'
                    CHECK (
                        estado IN (
                            'pendiente',
                            'en_espera',
                            'atendido'
                        )
                    ),
                solicitud_id INTEGER,
                fecha_creacion TEXT NOT NULL,
                fecha_actualizacion TEXT NOT NULL,
                FOREIGN KEY (solicitud_id)
                    REFERENCES solicitudes(id)
            )
        """)

        columnas = {
            fila[1]
            for fila in db.execute(
                "PRAGMA table_info(conversaciones)"
            ).fetchall()
        }

        migraciones = {
            "estado_conversacional": "TEXT NOT NULL DEFAULT 'capturando'",
            "analisis_pendiente": "TEXT",
            "nombre_estudiante": "TEXT",
            "correo_institucional": "TEXT",
            "ticket_id": "INTEGER",
        }

        for nombre, definicion in migraciones.items():
            if nombre not in columnas:
                db.execute(
                    f"ALTER TABLE conversaciones ADD COLUMN {nombre} {definicion}"
                )

        db.execute("""
            CREATE TABLE IF NOT EXISTS mensajes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversacion_id TEXT NOT NULL,
                rol TEXT NOT NULL
                    CHECK (rol IN ('user', 'assistant')),
                contenido TEXT NOT NULL,
                fecha TEXT NOT NULL,
                FOREIGN KEY (conversacion_id)
                    REFERENCES conversaciones(id)
            )
        """)


def crear_conversacion(estudiante_id: str) -> str:
    chat_id = str(uuid4())
    fecha = ahora()

    with conectar() as db:
        db.execute("""
            INSERT INTO conversaciones (
                id, estudiante_id, titulo, estado,
                fecha_creacion, fecha_actualizacion
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            chat_id, estudiante_id, "Nueva solicitud",
            "pendiente", fecha, fecha
        ))

    return chat_id


def listar_conversaciones(estudiante_id: str) -> list[dict]:
    with conectar() as db:
        filas = db.execute("""
            SELECT *
            FROM conversaciones
            WHERE estudiante_id = ?
            ORDER BY fecha_actualizacion DESC
        """, (estudiante_id,)).fetchall()

        conversaciones = [dict(fila) for fila in filas]
        for conversacion in conversaciones:
            if not conversacion.get("solicitud_id"):
                continue
            ticket = db.execute(
                "SELECT estado_atencion FROM solicitudes WHERE id = ?",
                (conversacion["solicitud_id"],)
            ).fetchone()
            if ticket:
                conversacion["estado"] = ticket["estado_atencion"]

    return conversaciones


def obtener_conversacion(
    chat_id: str,
    estudiante_id: str
) -> dict | None:
    with conectar() as db:
        fila = db.execute("""
            SELECT *
            FROM conversaciones
            WHERE id = ? AND estudiante_id = ?
        """, (chat_id, estudiante_id)).fetchone()

    return dict(fila) if fila else None


def listar_mensajes(
    chat_id: str,
    estudiante_id: str
) -> list[dict]:
    if not obtener_conversacion(chat_id, estudiante_id):
        return []

    with conectar() as db:
        filas = db.execute("""
            SELECT rol, contenido, fecha
            FROM mensajes
            WHERE conversacion_id = ?
            ORDER BY id ASC
        """, (chat_id,)).fetchall()

    return [dict(fila) for fila in filas]


def guardar_mensaje(
    chat_id: str,
    estudiante_id: str,
    rol: str,
    contenido: str
):
    if rol not in ("user", "assistant"):
        raise ValueError("Rol de mensaje no permitido")

    if not contenido.strip():
        raise ValueError("No se pueden guardar mensajes vacios")

    fecha = ahora()

    with conectar() as db:
        # Verificar pertenencia dentro de la misma transacción.
        propietario = db.execute("""
            SELECT id FROM conversaciones
            WHERE id = ? AND estudiante_id = ?
        """, (chat_id, estudiante_id)).fetchone()

        if propietario is None:
            raise PermissionError(
                "Conversacion no disponible para este estudiante"
            )

        db.execute("""
            INSERT INTO mensajes (
                conversacion_id, rol, contenido, fecha
            )
            VALUES (?, ?, ?, ?)
        """, (chat_id, rol, contenido, fecha))

        db.execute("""
            UPDATE conversaciones
            SET fecha_actualizacion = ?
            WHERE id = ? AND estudiante_id = ?
        """, (fecha, chat_id, estudiante_id))


def actualizar_titulo(
    chat_id: str,
    estudiante_id: str,
    titulo: str
):
    with conectar() as db:
        db.execute("""
            UPDATE conversaciones
            SET titulo = ?, fecha_actualizacion = ?
            WHERE id = ? AND estudiante_id = ?
        """, (titulo, ahora(), chat_id, estudiante_id))


def actualizar_contexto(
    chat_id: str,
    estudiante_id: str,
    *,
    estado: str | None = None,
    estado_conversacional: str | None = None,
    analisis_pendiente: dict | None = None,
    nombre_estudiante: str | None = None,
    correo_institucional: str | None = None,
    ticket_id: int | None = None
):
    """Actualiza el estado persistente de una conversación propia."""
    campos = []
    valores = []

    actualizaciones = {
        "estado": estado,
        "estado_conversacional": estado_conversacional,
        "analisis_pendiente": (
            json.dumps(analisis_pendiente, ensure_ascii=False)
            if analisis_pendiente is not None else None
        ),
        "nombre_estudiante": nombre_estudiante,
        "correo_institucional": correo_institucional,
        "ticket_id": ticket_id,
    }

    for campo, valor in actualizaciones.items():
        if valor is not None:
            campos.append(f"{campo} = ?")
            valores.append(valor)

    if not campos:
        return

    campos.append("fecha_actualizacion = ?")
    valores.extend([ahora(), chat_id, estudiante_id])

    with conectar() as db:
        db.execute(
            f"""
            UPDATE conversaciones
            SET {', '.join(campos)}
            WHERE id = ? AND estudiante_id = ?
            """,
            valores
        )


def obtener_contexto(chat_id: str, estudiante_id: str) -> dict | None:
    conversacion = obtener_conversacion(chat_id, estudiante_id)
    if conversacion is None:
        return None

    pendiente = conversacion.get("analisis_pendiente")
    if pendiente:
        try:
            conversacion["analisis_pendiente"] = json.loads(pendiente)
        except json.JSONDecodeError:
            conversacion["analisis_pendiente"] = None
    return conversacion


def vincular_solicitud(
    chat_id: str,
    estudiante_id: str,
    solicitud_id: int,
    estado: str = "en_espera"
):
    """Vincula un ticket ya registrado a la conversación propietaria."""
    with conectar() as db:
        db.execute(
            """
            UPDATE conversaciones
            SET solicitud_id = ?, ticket_id = ?, estado = ?,
                estado_conversacional = 'registrado',
                analisis_pendiente = NULL,
                fecha_actualizacion = ?
            WHERE id = ? AND estudiante_id = ?
            """,
            (solicitud_id, solicitud_id, estado, ahora(), chat_id, estudiante_id)
        )


def eliminar_conversacion(chat_id: str, estudiante_id: str) -> bool:
    """Elimina una conversación propia y sus mensajes, sin borrar el ticket."""
    with conectar() as db:
        propietario = db.execute(
            """
            SELECT id FROM conversaciones
            WHERE id = ? AND estudiante_id = ?
            """,
            (chat_id, estudiante_id)
        ).fetchone()

        if propietario is None:
            raise PermissionError("Conversación no disponible para este estudiante")

        # Conservamos el ticket y quitamos solo el vínculo con el chat eliminado.
        db.execute(
            """
            UPDATE solicitudes
            SET conversacion_id = NULL
            WHERE conversacion_id = ?
            """,
            (chat_id,)
        )
        db.execute(
            "DELETE FROM mensajes WHERE conversacion_id = ?",
            (chat_id,)
        )
        db.execute(
            """
            DELETE FROM conversaciones
            WHERE id = ? AND estudiante_id = ?
            """,
            (chat_id, estudiante_id)
        )

    return True
