
import sys
import hashlib
import json
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# ==========================================
# CONFIGURACION DEL PROYECTO
# ==========================================

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from database.conexion import (
    inicializar_db,
    registrar_solicitud,
    listar_solicitudes,
    listar_solicitudes_estudiante,
    obtener_solicitud,
    actualizar_estado_atencion,
    registrar_calificacion,
    registrar_notificacion
)

mcp = FastMCP("solicitudes_academicas")

UMBRAL_CONFIANZA = 0.80


# ==========================================
# GENERACION DE CLAVE DE IDEMPOTENCIA
# ==========================================

def generar_clave(
    correo: str,
    tipo: str,
    descripcion: str
) -> str:
    """
    Genera una clave SHA-256 para evitar
    registrar solicitudes duplicadas.
    """

    contenido = "|".join([
        correo.strip().lower(),
        tipo.strip().lower(),
        " ".join(descripcion.lower().split())
    ])

    return hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


# ==========================================
# HERRAMIENTA 1: REGISTRAR TICKET
# ==========================================

@mcp.tool()
def registrar_ticket(
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str,
    tipo_tramite: str,
    prioridad: str,
    confianza: float,
    estudiante_id: str = "",
    conversacion_id: str = ""
) -> dict:
    """
    Registra una solicitud académica completa en SQLite.

    USAR únicamente cuando:
    - Los datos obligatorios estén completos.
    - El correo institucional sea válido.
    - El trámite esté identificado.
    - La confianza sea igual o superior a 0.80.

    NO USAR cuando falten requisitos o exista
    incertidumbre. En esos casos utilizar
    registrar_en_revision.
    """

    # Validar datos obligatorios
    if not nombre_estudiante.strip():
        return {
            "ok": False,
            "error": "Nombre del estudiante obligatorio.",
            "que_hacer": "Derivar a revisión."
        }

    if not descripcion.strip():
        return {
            "ok": False,
            "error": "Descripción obligatoria.",
            "que_hacer": "Solicitar información adicional."
        }

    # Validar correo institucional
    correo = correo_institucional.strip().lower()

    if (
        correo.count("@") != 1
        or not correo.endswith("@upao.edu.pe")
        or not correo.split("@")[0]
    ):
        return {
            "ok": False,
            "error": "Correo institucional inválido.",
            "que_hacer": "Derivar a revisión."
        }

    # Validar confianza
    if not 0 <= confianza <= 1:
        return {
            "ok": False,
            "error": "La confianza debe estar entre 0 y 1.",
            "que_hacer": "Corregir la clasificación."
        }

    if confianza < UMBRAL_CONFIANZA:
        return {
            "ok": False,
            "error": "Confianza insuficiente.",
            "que_hacer": "Utilizar registrar_en_revision."
        }

    # Validar tipo de trámite
    if tipo_tramite == "otro":
        return {
            "ok": False,
            "error": "Tipo de trámite no identificado.",
            "que_hacer": "Utilizar registrar_en_revision."
        }

    # Preparar datos
    datos = {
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
        "clave_idempotencia": generar_clave(
            correo,
            tipo_tramite,
            descripcion
        )
    }

    # Registrar en SQLite
    resultado = registrar_solicitud(datos)
    if resultado.get("ok") or resultado.get("duplicado"):
        registrar_notificacion(
            estudiante_id or correo,
            "ticket_registrado",
            f"Solicitud {resultado.get('codigo_ticket')} registrada en modo local.",
            resultado.get("id")
        )
    return resultado


# ==========================================
# HERRAMIENTA 2: REGISTRAR EN REVISION
# ==========================================

@mcp.tool()
def registrar_en_revision(
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str,
    tipo_tramite: str,
    prioridad: str,
    confianza: float,
    requisitos_faltantes: list[str],
    motivo_revision: str,
    estudiante_id: str = "",
    conversacion_id: str = ""
) -> dict:
    """
    Registra una solicitud pendiente de revisión humana.

    USAR cuando:
    - Falten datos obligatorios.
    - El correo institucional sea inválido.
    - El tipo de trámite sea ambiguo.
    - La confianza sea inferior a 0.80.
    - El Subagente Validador detecte problemas.

    PERMITE registrar solicitudes con nombre vacío
    o correo inválido para su posterior revisión.

    NO USAR para registrar una solicitud completa
    que no requiere revisión.
    """

    # La descripción debe contener al menos información
    # para identificar el motivo de la solicitud.
    if not descripcion.strip():
        return {
            "ok": False,
            "error": "La descripción está vacía.",
            "que_hacer": "Solicitar información al estudiante."
        }

    # Validar rango de confianza
    if not 0 <= confianza <= 1:
        return {
            "ok": False,
            "error": "Confianza fuera de rango.",
            "que_hacer": "Corregir la confianza."
        }

    # Preparar información para revisión
    datos = {
        "nombre_estudiante": nombre_estudiante,
        "correo_institucional": correo_institucional.strip().lower(),
        "descripcion": descripcion,
        "tipo_tramite": tipo_tramite,
        "prioridad": prioridad,
        "confianza": confianza,
        "requisitos_faltantes": json.dumps(
            requisitos_faltantes,
            ensure_ascii=False
        ),
        "requiere_revision": True,
        "motivo_revision": motivo_revision,
        "estado": "en_revision",
        "estado_atencion": "en_espera",
        "estudiante_id": estudiante_id or correo_institucional.strip().lower(),
        "conversacion_id": conversacion_id or None,
        "clave_idempotencia": generar_clave(
            correo_institucional,
            tipo_tramite,
            descripcion
        )
    }

    # Registrar en SQLite
    resultado = registrar_solicitud(datos)
    if resultado.get("ok") or resultado.get("duplicado"):
        registrar_notificacion(
            estudiante_id or correo_institucional.strip().lower(),
            "revision_humana",
            f"Solicitud {resultado.get('codigo_ticket')} derivada a revisión humana simulada.",
            resultado.get("id")
        )
    return resultado


# ==========================================
# HERRAMIENTA 3: CONSULTAR SOLICITUDES
# ==========================================

@mcp.tool()
def consultar_solicitudes(
    estudiante_id: str = "",
    clave_admin: str = ""
) -> list[dict]:
    """
    Consulta las solicitudes propias almacenadas en SQLite.

    USAR para:
    - Consultar tickets del estudiante autenticado.
    - Consultar solicitudes propias en revisión.
    - Una consulta global exige clave administrativa.

    NO USAR para modificar o eliminar registros.
    """

    if estudiante_id.strip():
        return listar_solicitudes_estudiante(estudiante_id.strip())

    token_configurado = os.getenv("ADMIN_DEMO_TOKEN", "")
    if token_configurado and clave_admin == token_configurado:
        return listar_solicitudes()

    return [{
        "ok": False,
        "error": "La consulta global requiere una identidad de estudiante o autorización administrativa."
    }]


@mcp.tool()
def consultar_ticket(
    solicitud_id: int,
    estudiante_id: str
) -> dict:
    """Consulta un ticket propio, validando la identidad del estudiante."""
    ticket = obtener_solicitud(solicitud_id, estudiante_id.strip())
    if ticket is None:
        return {
            "ok": False,
            "error": "Ticket no disponible para este estudiante."
        }
    return ticket


@mcp.tool()
def registrar_calificacion_ticket(
    solicitud_id: int,
    estudiante_id: str,
    calificacion: int,
    comentario: str = ""
) -> dict:
    """Registra una calificación solo cuando el ticket está cerrado."""
    try:
        ticket = registrar_calificacion(
            solicitud_id,
            estudiante_id.strip(),
            calificacion,
            comentario
        )
    except (ValueError, PermissionError) as error:
        return {"ok": False, "error": str(error)}
    return {"ok": True, "ticket": ticket}


@mcp.tool()
def actualizar_estado_ticket(
    solicitud_id: int,
    estado_atencion: str,
    clave_admin: str
) -> dict:
    """Operación administrativa protegida para cerrar tickets en demo local."""
    token_configurado = os.getenv("ADMIN_DEMO_TOKEN", "")
    if not token_configurado or clave_admin != token_configurado:
        return {"ok": False, "error": "Operación administrativa no autorizada."}

    try:
        ticket = actualizar_estado_atencion(
            solicitud_id,
            estado_atencion,
            administrativo=True
        )
    except (ValueError, PermissionError) as error:
        return {"ok": False, "error": str(error)}

    if ticket is None:
        return {"ok": False, "error": "Ticket no encontrado."}

    registrar_notificacion(
        ticket.get("estudiante_id") or ticket.get("correo_institucional"),
        "cambio_estado",
        f"El ticket {ticket['codigo_ticket']} cambió a {estado_atencion}.",
        solicitud_id
    )
    return {"ok": True, "ticket": ticket}


# ==========================================
# INICIAR SERVIDOR MCP
# ==========================================

if __name__ == "__main__":
    inicializar_db()

    # Transporte stdio utilizado en la Sesion 05
    mcp.run(transport="stdio")
