
import json

from langchain.tools import tool

from agentes.clasificador import clasificar_solicitud
from agentes.validador import validar_solicitud


@tool
def herramienta_clasificador(descripcion: str) -> str:
    """
    Invoca al Subagente Clasificador.

    USAR primero para identificar tipo de tramite,
    prioridad y confianza.

    NO USAR para validar requisitos ni registrar tickets.
    """
    print("\n[SUBAGENTE CLASIFICADOR] Ejecutando...")

    resultado = clasificar_solicitud(descripcion)

    print("[CLASIFICADOR] Tipo:", resultado["tipo_tramite"])
    print("[CLASIFICADOR] Confianza:", resultado["confianza"])

    return json.dumps(resultado, ensure_ascii=False)


@tool
def herramienta_validador(
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str,
    tipo_tramite: str,
    confianza: float
) -> str:
    """
    Invoca al Subagente Validador.

    USAR despues del Clasificador, proporcionando
    el tipo de tramite y la confianza obtenidos.

    NO USAR para clasificar, registrar o modificar tickets.
    """
    print("\n[SUBAGENTE VALIDADOR] Ejecutando...")

    resultado = validar_solicitud(
        nombre_estudiante=nombre_estudiante,
        correo_institucional=correo_institucional,
        descripcion=descripcion,
        tipo_tramite=tipo_tramite,
        confianza=confianza
    )

    print(
        "[VALIDADOR] Requiere revision:",
        resultado["requiere_revision"]
    )

    return json.dumps(resultado, ensure_ascii=False)
