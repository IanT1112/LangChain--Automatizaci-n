"""Flujo conversacional sobre el Deep Agent (Iteración 2).

El estado del trámite (plan, memoria, interrupciones) vive en el checkpointer
de LangGraph. Aquí solo se persisten los mensajes visibles, se vincula el
ticket con la conversación y se atribuye el costo por tenant.
"""
from __future__ import annotations

from uuid import uuid4

from agentes import deep_agent
from database.chat_db import (
    actualizar_contexto,
    actualizar_titulo,
    guardar_mensaje,
    obtener_contexto,
    vincular_solicitud,
)
from database.conexion import TENANT_DEFECTO, exigir_tenant, registrar_uso


def procesar_mensaje(
    chat_id: str,
    estudiante_id: str,
    nombre_estudiante: str,
    correo_institucional: str,
    entrada: str,
    tenant_id: str = TENANT_DEFECTO,
    grafo=None,
) -> dict:
    """Persiste el mensaje del estudiante y avanza un turno del Deep Agent."""
    entrada = entrada.strip()
    if not entrada:
        raise ValueError("El mensaje no puede estar vacío")

    exigir_tenant(tenant_id)
    contexto = obtener_contexto(chat_id, estudiante_id, tenant_id)
    if contexto is None:
        raise PermissionError("Conversación no disponible para este estudiante")

    guardar_mensaje(chat_id, estudiante_id, "user", entrada, tenant_id)

    resultado = deep_agent.ejecutar_turno(
        grafo or deep_agent.obtener_grafo(),
        tenant_id=tenant_id,
        estudiante_id=estudiante_id,
        conversacion_id=chat_id,
        nombre_estudiante=nombre_estudiante,
        correo_institucional=correo_institucional,
        entrada=entrada,
    )

    costo = registrar_uso(tenant_id, chat_id, str(uuid4()), resultado["uso"]) if resultado["uso"] else 0.0
    resultado["costo_turno_usd"] = costo

    registro = resultado.get("registro")
    if registro and registro.get("id"):
        vincular_solicitud(chat_id, estudiante_id, registro["id"], "en_espera", tenant_id)
    else:
        actualizar_contexto(
            chat_id, estudiante_id,
            estado_conversacional=resultado["esperando"] or (resultado.get("resultado") or "capturando"),
            nombre_estudiante=nombre_estudiante,
            correo_institucional=correo_institucional,
            tenant_id=tenant_id,
        )

    if contexto.get("titulo") == "Nueva solicitud":
        actualizar_titulo(chat_id, estudiante_id, entrada[:47] + ("..." if len(entrada) > 50 else ""), tenant_id)

    guardar_mensaje(chat_id, estudiante_id, "assistant", resultado["respuesta"], tenant_id)
    return resultado
