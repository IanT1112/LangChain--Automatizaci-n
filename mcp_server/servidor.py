"""Servidor MCP de solicitudes académicas (Iteración 2: multi-tenant).

Toda herramienta recibe ``tenant_id``. El tenant lo resuelve la sesión del
usuario y lo pasa el código de la aplicación: nunca lo decide el LLM.
"""
import sys
import hashlib
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
load_dotenv(RAIZ / ".env")

from database.conexion import (  # noqa: E402
    inicializar_db,
    obtener_tenant,
    registrar_solicitud,
    listar_solicitudes,
    listar_solicitudes_estudiante,
    obtener_solicitud,
    actualizar_estado_atencion,
    registrar_calificacion,
    registrar_notificacion,
    listar_en_revision,
    resolver_revision,
)

mcp = FastMCP("solicitudes_academicas", log_level="WARNING")


# ==========================================
# UTILIDADES
# ==========================================

def _tenant_o_error(tenant_id: str) -> tuple[dict | None, dict | None]:
    """Devuelve (tenant, None) si es válido o (None, error) si no lo es."""
    tenant = obtener_tenant((tenant_id or "").strip())
    if tenant is None:
        return None, {"ok": False, "error": "Organización (tenant) no válida."}
    return tenant, None


def _es_admin(clave_admin: str) -> bool:
    token = os.getenv("ADMIN_DEMO_TOKEN", "")
    return bool(token) and clave_admin == token


def _correo_valido(correo: str, dominio: str) -> bool:
    correo = correo.strip().lower()
    return (
        correo.count("@") == 1
        and bool(correo.split("@")[0])
        and correo.endswith("@" + dominio.lower())
    )


def generar_clave(tenant_id: str, correo: str, tipo: str, descripcion: str) -> str:
    """Clave SHA-256 para evitar registrar la misma solicitud dos veces en un tenant."""
    contenido = "|".join([
        tenant_id.strip().lower(),
        correo.strip().lower(),
        tipo.strip().lower(),
        " ".join(descripcion.lower().split()),
    ])
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()


# ==========================================
# CONFIGURACIÓN DEL TENANT
# ==========================================

@mcp.tool()
def obtener_configuracion_tenant(tenant_id: str) -> dict:
    """
    Devuelve la configuración de la organización: nombre, dominio de correo
    y umbral de confianza para registrar sin revisión humana.
    """
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error
    return {
        "ok": True,
        "tenant_id": tenant["id"],
        "nombre": tenant["nombre"],
        "dominio_correo": tenant["dominio_correo"],
        "umbral_confianza": tenant["umbral_confianza"],
    }


# ==========================================
# HERRAMIENTA: REGISTRAR TICKET
# ==========================================

@mcp.tool()
def registrar_ticket(
    tenant_id: str,
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str,
    tipo_tramite: str,
    prioridad: str,
    confianza: float,
    estudiante_id: str = "",
    conversacion_id: str = "",
) -> dict:
    """
    Registra una solicitud académica completa.

    USAR únicamente cuando los datos estén completos, el correo pertenezca al
    dominio de la organización, el trámite esté identificado y la confianza
    alcance el umbral de la organización.
    En cualquier otro caso usar registrar_en_revision.
    """
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error

    if not nombre_estudiante.strip():
        return {"ok": False, "error": "Nombre del estudiante obligatorio.", "que_hacer": "Derivar a revisión."}
    if not descripcion.strip():
        return {"ok": False, "error": "Descripción obligatoria.", "que_hacer": "Solicitar información adicional."}

    correo = correo_institucional.strip().lower()
    if not _correo_valido(correo, tenant["dominio_correo"]):
        return {"ok": False, "error": "Correo institucional inválido.", "que_hacer": "Derivar a revisión."}
    if not 0 <= confianza <= 1:
        return {"ok": False, "error": "La confianza debe estar entre 0 y 1.", "que_hacer": "Corregir la clasificación."}
    if confianza < tenant["umbral_confianza"]:
        return {"ok": False, "error": "Confianza insuficiente para esta organización.", "que_hacer": "Utilizar registrar_en_revision."}
    if tipo_tramite == "otro":
        return {"ok": False, "error": "Tipo de trámite no identificado.", "que_hacer": "Utilizar registrar_en_revision."}

    resultado = registrar_solicitud({
        "tenant_id": tenant["id"],
        "nombre_estudiante": nombre_estudiante,
        "correo_institucional": correo,
        "descripcion": descripcion,
        "tipo_tramite": tipo_tramite,
        "prioridad": prioridad,
        "confianza": confianza,
        "requisitos_faltantes": "[]",
        "requiere_revision": False,
        "motivo_revision": None,
        "estado": "registrado",
        "estado_atencion": "en_espera",
        "estudiante_id": estudiante_id or correo,
        "conversacion_id": conversacion_id or None,
        "clave_idempotencia": generar_clave(tenant["id"], correo, tipo_tramite, descripcion),
    })
    if resultado.get("ok") or resultado.get("duplicado"):
        registrar_notificacion(
            estudiante_id or correo,
            "ticket_registrado",
            f"Solicitud {resultado.get('codigo_ticket')} registrada en modo local.",
            resultado.get("id"),
            tenant_id=tenant["id"],
        )
    return resultado


# ==========================================
# HERRAMIENTA: REGISTRAR EN REVISIÓN
# ==========================================

@mcp.tool()
def registrar_en_revision(
    tenant_id: str,
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str,
    tipo_tramite: str,
    prioridad: str,
    confianza: float,
    requisitos_faltantes: list[str],
    motivo_revision: str,
    estudiante_id: str = "",
    conversacion_id: str = "",
) -> dict:
    """
    Registra una solicitud pendiente de revisión humana.

    USAR cuando falten datos, el correo sea inválido, el trámite sea ambiguo,
    la confianza no alcance el umbral o el Validador detecte problemas.
    """
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error
    if not descripcion.strip():
        return {"ok": False, "error": "La descripción está vacía.", "que_hacer": "Solicitar información al estudiante."}
    if not 0 <= confianza <= 1:
        return {"ok": False, "error": "Confianza fuera de rango.", "que_hacer": "Corregir la confianza."}

    correo = correo_institucional.strip().lower()
    resultado = registrar_solicitud({
        "tenant_id": tenant["id"],
        "nombre_estudiante": nombre_estudiante,
        "correo_institucional": correo,
        "descripcion": descripcion,
        "tipo_tramite": tipo_tramite,
        "prioridad": prioridad,
        "confianza": confianza,
        "requisitos_faltantes": json.dumps(requisitos_faltantes, ensure_ascii=False),
        "requiere_revision": True,
        "motivo_revision": motivo_revision,
        "estado": "en_revision",
        "estado_atencion": "en_espera",
        "estudiante_id": estudiante_id or correo,
        "conversacion_id": conversacion_id or None,
        "clave_idempotencia": generar_clave(tenant["id"], correo, tipo_tramite, descripcion),
    })
    if resultado.get("ok") or resultado.get("duplicado"):
        registrar_notificacion(
            estudiante_id or correo,
            "revision_humana",
            f"Solicitud {resultado.get('codigo_ticket')} derivada a revisión humana.",
            resultado.get("id"),
            tenant_id=tenant["id"],
        )
    return resultado


# ==========================================
# CONSULTAS DEL ESTUDIANTE
# ==========================================

@mcp.tool()
def consultar_solicitudes(
    tenant_id: str,
    estudiante_id: str = "",
    clave_admin: str = "",
) -> list[dict]:
    """
    Consulta las solicitudes propias del estudiante dentro de su organización.
    El listado completo de la organización exige clave administrativa.
    NO USAR para modificar registros.
    """
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return [error]
    if estudiante_id.strip():
        return listar_solicitudes_estudiante(estudiante_id.strip(), tenant["id"])
    if _es_admin(clave_admin):
        return listar_solicitudes(tenant["id"])
    return [{"ok": False, "error": "Se requiere identidad de estudiante o autorización administrativa."}]


@mcp.tool()
def consultar_ticket(tenant_id: str, solicitud_id: int, estudiante_id: str) -> dict:
    """Consulta un ticket propio, validando estudiante y organización."""
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error
    ticket = obtener_solicitud(solicitud_id, estudiante_id.strip(), tenant["id"])
    if ticket is None:
        return {"ok": False, "error": "Ticket no disponible para este estudiante."}
    return ticket


@mcp.tool()
def registrar_calificacion_ticket(
    tenant_id: str,
    solicitud_id: int,
    estudiante_id: str,
    calificacion: int,
    comentario: str = "",
) -> dict:
    """Registra una calificación (1-5) solo cuando el ticket está cerrado."""
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error
    try:
        ticket = registrar_calificacion(
            solicitud_id, estudiante_id.strip(), calificacion, comentario, tenant["id"]
        )
    except (ValueError, PermissionError) as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "ticket": ticket}


# ==========================================
# OPERACIONES ADMINISTRATIVAS (revisor / coordinador)
# ==========================================

@mcp.tool()
def actualizar_estado_ticket(
    tenant_id: str,
    solicitud_id: int,
    estado_atencion: str,
    clave_admin: str,
) -> dict:
    """Operación administrativa protegida para cambiar el estado de atención."""
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error
    if not _es_admin(clave_admin):
        return {"ok": False, "error": "Operación administrativa no autorizada."}
    try:
        ticket = actualizar_estado_atencion(
            solicitud_id, estado_atencion, administrativo=True, tenant_id=tenant["id"]
        )
    except (ValueError, PermissionError) as exc:
        return {"ok": False, "error": str(exc)}
    if ticket is None:
        return {"ok": False, "error": "Ticket no encontrado en esta organización."}

    registrar_notificacion(
        ticket.get("estudiante_id") or ticket.get("correo_institucional"),
        "cambio_estado",
        f"El ticket {ticket['codigo_ticket']} cambió a {estado_atencion}.",
        solicitud_id,
        tenant_id=tenant["id"],
    )
    return {"ok": True, "ticket": ticket}


@mcp.tool()
def listar_casos_en_revision(tenant_id: str, clave_admin: str) -> list[dict]:
    """Cola de casos pendientes de revisión humana de la organización (solo revisor)."""
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return [error]
    if not _es_admin(clave_admin):
        return [{"ok": False, "error": "Operación administrativa no autorizada."}]
    return listar_en_revision(tenant["id"])


@mcp.tool()
def resolver_revision_ticket(
    tenant_id: str,
    solicitud_id: int,
    decision: str,
    revisor: str,
    clave_admin: str,
    comentario: str = "",
) -> dict:
    """
    El revisor humano aprueba o rechaza un caso en revisión.
    decision: 'aprobar' (pasa a registrado) o 'rechazar' (se cierra).
    """
    tenant, error = _tenant_o_error(tenant_id)
    if error:
        return error
    if not _es_admin(clave_admin):
        return {"ok": False, "error": "Operación administrativa no autorizada."}
    try:
        ticket = resolver_revision(solicitud_id, tenant["id"], decision, revisor, comentario)
    except (ValueError, PermissionError) as exc:
        return {"ok": False, "error": str(exc)}

    texto = "aprobada" if decision == "aprobar" else "rechazada"
    registrar_notificacion(
        ticket.get("estudiante_id") or ticket.get("correo_institucional"),
        "revision_resuelta",
        f"La revisión del ticket {ticket['codigo_ticket']} fue {texto}.",
        solicitud_id,
        tenant_id=tenant["id"],
    )
    return {"ok": True, "ticket": ticket}


# ==========================================
# INICIAR SERVIDOR MCP
# ==========================================

if __name__ == "__main__":
    inicializar_db()
    mcp.run(transport="stdio")
