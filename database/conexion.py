"""Persistencia de tickets con aislamiento por organización (tenant).

Iteración 2: toda tabla de negocio tiene ``tenant_id`` y toda consulta
filtra por él. El tenant lo resuelve la sesión, nunca el LLM.
"""
import os
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(os.getenv("DB_PATH", Path(__file__).resolve().parent / "solicitudes.db"))

# Tenant piloto: los datos anteriores a la Iteración 2 se migran a él.
TENANT_DEFECTO = "upao-isia"

TENANTS_INICIALES = [
    # (id, nombre, dominio de correo, umbral de confianza)
    ("upao-isia", "UPAO · Escuela de Ingeniería de Sistemas e IA", "upao.edu.pe", 0.80),
    ("upao-civil", "UPAO · Escuela de Ingeniería Civil", "upao.edu.pe", 0.85),
]


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


def conectar():
    conexion = sqlite3.connect(DB_PATH)
    conexion.row_factory = sqlite3.Row
    return conexion


def _columnas(conexion, tabla: str) -> set[str]:
    return {fila[1] for fila in conexion.execute(f"PRAGMA table_info({tabla})").fetchall()}


def _migrar(conexion, tabla: str, migraciones: dict[str, str]):
    """Agrega columnas faltantes sin borrar datos (migración idempotente)."""
    existentes = _columnas(conexion, tabla)
    for nombre, definicion in migraciones.items():
        if nombre not in existentes:
            conexion.execute(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {definicion}")


def _codigo(fila: dict) -> dict:
    fila["codigo_ticket"] = f"T-{fila['id']:04d}"
    return fila


# ==========================================
# ESQUEMA Y MIGRACIONES
# ==========================================

def inicializar_db():
    with conectar() as conexion:
        # ---------- Tenants ----------
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS tenants (
                id TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                dominio_correo TEXT NOT NULL,
                umbral_confianza REAL NOT NULL DEFAULT 0.80,
                activo INTEGER NOT NULL DEFAULT 1,
                fecha_creacion TEXT NOT NULL
            )
        """)
        for tenant_id, nombre, dominio, umbral in TENANTS_INICIALES:
            conexion.execute(
                """
                INSERT OR IGNORE INTO tenants
                    (id, nombre, dominio_correo, umbral_confianza, fecha_creacion)
                VALUES (?, ?, ?, ?, ?)
                """,
                (tenant_id, nombre, dominio, umbral, ahora())
            )

        # ---------- Solicitudes (tickets) ----------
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
        _migrar(conexion, "solicitudes", {
            "estudiante_id": "TEXT",
            "conversacion_id": "TEXT",
            "estado_atencion": "TEXT NOT NULL DEFAULT 'en_espera'",
            "fecha_actualizacion": "TEXT",
            "fecha_cierre": "TEXT",
            "calificacion": "INTEGER",
            "comentario_calificacion": "TEXT",
            "fecha_calificacion": "TEXT",
            # Iteración 2
            "tenant_id": f"TEXT NOT NULL DEFAULT '{TENANT_DEFECTO}'",
            "decision_revision": "TEXT",
            "comentario_revision": "TEXT",
            "revisado_por": "TEXT",
            "fecha_revision": "TEXT",
        })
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
            CREATE INDEX IF NOT EXISTS idx_solicitudes_tenant_estudiante
            ON solicitudes (tenant_id, estudiante_id)
        """)
        conexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_solicitudes_tenant_estado
            ON solicitudes (tenant_id, estado)
        """)

        # ---------- Notificaciones ----------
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
        _migrar(conexion, "notificaciones", {
            "tenant_id": f"TEXT NOT NULL DEFAULT '{TENANT_DEFECTO}'",
        })

        # ---------- Uso de tokens (FinOps: la factura se atribuye por tenant) ----------
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS uso_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL,
                conversacion_id TEXT,
                turno_id TEXT NOT NULL,
                nodo TEXT NOT NULL,
                modelo TEXT NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                costo_usd REAL NOT NULL,
                fecha TEXT NOT NULL
            )
        """)
        conexion.execute("""
            CREATE INDEX IF NOT EXISTS idx_uso_tokens_tenant ON uso_tokens (tenant_id, fecha)
        """)


# ==========================================
# TENANTS
# ==========================================

def listar_tenants() -> list[dict]:
    with conectar() as conexion:
        filas = conexion.execute(
            "SELECT * FROM tenants WHERE activo = 1 ORDER BY nombre"
        ).fetchall()
    return [dict(fila) for fila in filas]


def obtener_tenant(tenant_id: str) -> dict | None:
    with conectar() as conexion:
        fila = conexion.execute(
            "SELECT * FROM tenants WHERE id = ? AND activo = 1", (tenant_id,)
        ).fetchone()
    return dict(fila) if fila else None


def exigir_tenant(tenant_id: str) -> dict:
    """Devuelve el tenant o lanza PermissionError si no existe o está inactivo."""
    tenant = obtener_tenant((tenant_id or "").strip())
    if tenant is None:
        raise PermissionError("Organización no válida")
    return tenant


# ==========================================
# SOLICITUDES
# ==========================================

def registrar_solicitud(datos: dict) -> dict:
    tenant_id = datos.get("tenant_id") or TENANT_DEFECTO
    exigir_tenant(tenant_id)
    fecha = ahora()

    try:
        with conectar() as conexion:
            cursor = conexion.execute("""
                INSERT INTO solicitudes (
                    nombre_estudiante, correo_institucional, descripcion,
                    tipo_tramite, prioridad, confianza, requisitos_faltantes,
                    requiere_revision, motivo_revision, estado,
                    clave_idempotencia, fecha_registro, estudiante_id,
                    conversacion_id, estado_atencion, fecha_actualizacion,
                    tenant_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                fecha,
                tenant_id,
            ))
            return {
                "ok": True,
                "id": cursor.lastrowid,
                "codigo_ticket": f"T-{cursor.lastrowid:04d}",
                "estado": datos["estado"],
                "tenant_id": tenant_id,
            }

    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed" not in str(error):
            raise
        with conectar() as conexion:
            existente = conexion.execute(
                """
                SELECT id, estado FROM solicitudes
                WHERE clave_idempotencia = ? AND tenant_id = ?
                """,
                (datos["clave_idempotencia"], tenant_id)
            ).fetchone()
        return {
            "ok": False,
            "duplicado": True,
            "id": existente["id"] if existente else None,
            "codigo_ticket": f"T-{existente['id']:04d}" if existente else None,
            "estado": existente["estado"] if existente else None,
            "tenant_id": tenant_id,
        }


def listar_solicitudes(tenant_id: str = TENANT_DEFECTO) -> list[dict]:
    """Listado administrativo, siempre acotado a una organización."""
    with conectar() as conexion:
        filas = conexion.execute(
            "SELECT * FROM solicitudes WHERE tenant_id = ? ORDER BY id DESC",
            (tenant_id,)
        ).fetchall()
    return [_codigo(dict(fila)) for fila in filas]


def obtener_solicitud(
    solicitud_id: int,
    estudiante_id: str | None = None,
    tenant_id: str = TENANT_DEFECTO,
):
    """Obtiene un ticket del tenant y, si se indica, verifica su propietario."""
    consulta = "SELECT * FROM solicitudes WHERE id = ? AND tenant_id = ?"
    parametros: list = [solicitud_id, tenant_id]

    if estudiante_id is not None:
        consulta += " AND estudiante_id = ?"
        parametros.append(estudiante_id)

    with conectar() as conexion:
        fila = conexion.execute(consulta, parametros).fetchone()
    return _codigo(dict(fila)) if fila else None


def listar_solicitudes_estudiante(
    estudiante_id: str,
    tenant_id: str = TENANT_DEFECTO,
) -> list[dict]:
    with conectar() as conexion:
        filas = conexion.execute(
            """
            SELECT * FROM solicitudes
            WHERE tenant_id = ?
              AND (estudiante_id = ? OR correo_institucional = ?)
            ORDER BY id DESC
            """,
            (tenant_id, estudiante_id, estudiante_id)
        ).fetchall()
    return [_codigo(dict(fila)) for fila in filas]


def actualizar_estado_atencion(
    solicitud_id: int,
    estado_atencion: str,
    *,
    estudiante_id: str | None = None,
    administrativo: bool = False,
    tenant_id: str = TENANT_DEFECTO,
) -> dict | None:
    estados = {"en_espera", "en_atencion", "atendido", "cerrado"}
    if estado_atencion not in estados:
        raise ValueError("Estado de atención no permitido")
    if not administrativo:
        raise PermissionError("Solo una operación administrativa puede cambiar el estado")

    fecha = ahora()
    fecha_cierre = fecha if estado_atencion in {"atendido", "cerrado"} else None
    consulta = """
        UPDATE solicitudes
        SET estado_atencion = ?, fecha_actualizacion = ?, fecha_cierre = ?
        WHERE id = ? AND tenant_id = ?
    """
    parametros = [estado_atencion, fecha, fecha_cierre, solicitud_id, tenant_id]
    if estudiante_id:
        consulta += " AND estudiante_id = ?"
        parametros.append(estudiante_id)

    with conectar() as conexion:
        conexion.execute(consulta, parametros)
    return obtener_solicitud(solicitud_id, estudiante_id, tenant_id)


def registrar_calificacion(
    solicitud_id: int,
    estudiante_id: str,
    calificacion: int,
    comentario: str = "",
    tenant_id: str = TENANT_DEFECTO,
) -> dict:
    if calificacion not in range(1, 6):
        raise ValueError("La calificación debe estar entre 1 y 5")

    with conectar() as conexion:
        fila = conexion.execute(
            """
            SELECT estado_atencion, calificacion FROM solicitudes
            WHERE id = ? AND estudiante_id = ? AND tenant_id = ?
            """,
            (solicitud_id, estudiante_id, tenant_id)
        ).fetchone()

        if not fila:
            raise PermissionError("Ticket no disponible para este estudiante")
        if fila["estado_atencion"] not in {"atendido", "cerrado"}:
            raise ValueError("El ticket aún no está cerrado")
        if fila["calificacion"] is not None:
            raise ValueError("El ticket ya tiene una calificación")

        conexion.execute(
            """
            UPDATE solicitudes
            SET calificacion = ?, comentario_calificacion = ?, fecha_calificacion = ?
            WHERE id = ? AND estudiante_id = ? AND tenant_id = ?
            """,
            (calificacion, comentario.strip(), ahora(), solicitud_id, estudiante_id, tenant_id)
        )
    return obtener_solicitud(solicitud_id, estudiante_id, tenant_id)


# ==========================================
# REVISIÓN HUMANA (HITL del revisor)
# ==========================================

def listar_en_revision(tenant_id: str) -> list[dict]:
    """Cola de casos pendientes de revisión humana de una organización."""
    with conectar() as conexion:
        filas = conexion.execute(
            """
            SELECT * FROM solicitudes
            WHERE tenant_id = ? AND estado = 'en_revision' AND decision_revision IS NULL
            ORDER BY id ASC
            """,
            (tenant_id,)
        ).fetchall()
    return [_codigo(dict(fila)) for fila in filas]


def resolver_revision(
    solicitud_id: int,
    tenant_id: str,
    decision: str,
    revisor: str,
    comentario: str = "",
) -> dict:
    """El revisor aprueba (pasa a 'registrado') o rechaza (se cierra) un caso."""
    if decision not in {"aprobar", "rechazar"}:
        raise ValueError("La decisión debe ser 'aprobar' o 'rechazar'")
    if not revisor.strip():
        raise ValueError("Debe indicarse el revisor")

    with conectar() as conexion:
        fila = conexion.execute(
            """
            SELECT estado, decision_revision FROM solicitudes
            WHERE id = ? AND tenant_id = ?
            """,
            (solicitud_id, tenant_id)
        ).fetchone()
        if not fila:
            raise PermissionError("Ticket no disponible en esta organización")
        if fila["estado"] != "en_revision" or fila["decision_revision"] is not None:
            raise ValueError("El ticket no está pendiente de revisión")

        fecha = ahora()
        if decision == "aprobar":
            conexion.execute(
                """
                UPDATE solicitudes
                SET estado = 'registrado', requiere_revision = 0,
                    decision_revision = 'aprobado', comentario_revision = ?,
                    revisado_por = ?, fecha_revision = ?, fecha_actualizacion = ?
                WHERE id = ? AND tenant_id = ?
                """,
                (comentario.strip(), revisor.strip(), fecha, fecha, solicitud_id, tenant_id)
            )
        else:
            conexion.execute(
                """
                UPDATE solicitudes
                SET decision_revision = 'rechazado', comentario_revision = ?,
                    revisado_por = ?, fecha_revision = ?, fecha_actualizacion = ?,
                    estado_atencion = 'cerrado', fecha_cierre = ?
                WHERE id = ? AND tenant_id = ?
                """,
                (comentario.strip(), revisor.strip(), fecha, fecha, fecha, solicitud_id, tenant_id)
            )
    return obtener_solicitud(solicitud_id, tenant_id=tenant_id)


# ==========================================
# NOTIFICACIONES (simuladas)
# ==========================================

def registrar_notificacion(
    estudiante_id: str,
    tipo: str,
    contenido: str,
    solicitud_id: int | None = None,
    tenant_id: str = TENANT_DEFECTO,
) -> dict:
    fecha = ahora()
    with conectar() as conexion:
        cursor = conexion.execute(
            """
            INSERT INTO notificaciones
                (estudiante_id, solicitud_id, tipo, contenido, simulada, fecha, tenant_id)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (estudiante_id, solicitud_id, tipo, contenido, fecha, tenant_id)
        )
    return {"id": cursor.lastrowid, "simulada": True, "fecha": fecha}


def listar_notificaciones(estudiante_id: str, tenant_id: str = TENANT_DEFECTO) -> list[dict]:
    with conectar() as conexion:
        filas = conexion.execute(
            """
            SELECT * FROM notificaciones
            WHERE estudiante_id = ? AND tenant_id = ?
            ORDER BY id DESC
            """,
            (estudiante_id, tenant_id)
        ).fetchall()
    return [dict(fila) for fila in filas]


# ==========================================
# USO DE TOKENS Y COSTO (FinOps)
# ==========================================

def registrar_uso(tenant_id: str, conversacion_id: str | None, turno_id: str, usos: list[dict]) -> float:
    """Guarda el consumo de cada nodo del Deep Agent y devuelve el costo del turno."""
    from agentes.costos import costo_usd

    total = 0.0
    fecha = ahora()
    with conectar() as conexion:
        for uso in usos:
            costo = costo_usd(uso["modelo"], uso["input_tokens"], uso["output_tokens"])
            total += costo
            conexion.execute(
                """
                INSERT INTO uso_tokens (tenant_id, conversacion_id, turno_id, nodo, modelo,
                                        input_tokens, output_tokens, costo_usd, fecha)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (tenant_id, conversacion_id, turno_id, uso["nodo"], uso["modelo"],
                 uso["input_tokens"], uso["output_tokens"], costo, fecha)
            )
    return total


def resumen_uso(tenant_id: str) -> dict:
    """Consumo agregado de una organización: por nodo y por invocación (turno)."""
    with conectar() as conexion:
        por_nodo = [dict(f) for f in conexion.execute(
            """
            SELECT nodo, modelo, COUNT(*) AS llamadas,
                   SUM(input_tokens) AS input_tokens, SUM(output_tokens) AS output_tokens,
                   SUM(costo_usd) AS costo_usd
            FROM uso_tokens WHERE tenant_id = ?
            GROUP BY nodo, modelo ORDER BY costo_usd DESC
            """,
            (tenant_id,)
        ).fetchall()]
        total = conexion.execute(
            """
            SELECT COUNT(DISTINCT turno_id) AS invocaciones,
                   COALESCE(SUM(input_tokens), 0) AS input_tokens,
                   COALESCE(SUM(output_tokens), 0) AS output_tokens,
                   COALESCE(SUM(costo_usd), 0) AS costo_usd
            FROM uso_tokens WHERE tenant_id = ?
            """,
            (tenant_id,)
        ).fetchone()
    total = dict(total)
    n = total["invocaciones"] or 0
    total["costo_por_invocacion"] = total["costo_usd"] / n if n else 0.0
    total["tokens_entrada_por_invocacion"] = total["input_tokens"] / n if n else 0
    total["tokens_salida_por_invocacion"] = total["output_tokens"] / n if n else 0
    return {"por_nodo": por_nodo, "total": total}
