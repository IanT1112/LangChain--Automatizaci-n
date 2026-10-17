from __future__ import annotations

import json
import re

from agentes.orquestador_langchain import analizar_con_orquestador
from database.chat_db import (
    actualizar_contexto,
    actualizar_titulo,
    guardar_mensaje,
    obtener_contexto,
    vincular_solicitud,
)
from servicios.mcp_client import llamar_mcp


RESPUESTAS_CONFIRMACION = {
    "si", "sí", "confirmo", "confirmar", "registrar", "adelante", "ok"
}


def _es_confirmacion(texto: str) -> bool:
    normalizado = re.sub(r"[^a-záéíóúüñ ]", "", texto.lower()).strip()
    return (
        normalizado in RESPUESTAS_CONFIRMACION
        or normalizado.startswith("sí ")
        or normalizado.startswith("si ")
    )


def _resumen(resultado: dict) -> str:
    faltantes = resultado.get("requisitos_faltantes") or []
    if faltantes:
        lista = ", ".join(faltantes)
        return (
            "Para continuar necesito completar estos datos: "
            f"{lista}. Puedes responder en tu siguiente mensaje."
        )

    revision = "Sí, podría requerir revisión humana." if resultado.get("requiere_revision") else "No, cumple las validaciones del prototipo."
    return (
        "He analizado tu solicitud.\n\n"
        f"- Tipo: `{resultado['tipo_tramite']}`\n"
        f"- Prioridad: `{resultado['prioridad']}`\n"
        f"- Confianza estimada: `{resultado['confianza']:.2f}`\n"
        f"- Revisión humana: {revision}\n\n"
        "¿Confirmas que deseas registrarla?"
    )


def _descripcion_con_contexto(chat_id: str, estudiante_id: str, entrada: str) -> str:
    from database.chat_db import listar_mensajes

    mensajes = listar_mensajes(chat_id, estudiante_id)
    previos = [
        mensaje["contenido"]
        for mensaje in mensajes
        if mensaje["rol"] == "user"
    ][-6:-1]
    return " ".join(previos + [entrada]).strip()


def procesar_mensaje(
    chat_id: str,
    estudiante_id: str,
    nombre_estudiante: str,
    correo_institucional: str,
    entrada: str,
) -> dict:
    """Persiste un mensaje y avanza un turno del flujo conversacional."""
    entrada = entrada.strip()
    if not entrada:
        raise ValueError("El mensaje no puede estar vacío")

    contexto = obtener_contexto(chat_id, estudiante_id)
    if contexto is None:
        raise PermissionError("Conversación no disponible para este estudiante")

    guardar_mensaje(chat_id, estudiante_id, "user", entrada)

    pendiente = contexto.get("analisis_pendiente")
    if contexto.get("estado_conversacional") == "confirmando" and pendiente:
        if _es_confirmacion(entrada):
            argumentos = {
                "nombre_estudiante": pendiente["nombre_estudiante"],
                "correo_institucional": pendiente["correo_institucional"],
                "descripcion": pendiente["descripcion"],
                "tipo_tramite": pendiente["tipo_tramite"],
                "prioridad": pendiente["prioridad"],
                "confianza": pendiente["confianza"],
                "estudiante_id": estudiante_id,
                "conversacion_id": chat_id,
            }
            herramienta = (
                "registrar_en_revision"
                if pendiente["requiere_revision"]
                else "registrar_ticket"
            )
            if herramienta == "registrar_en_revision":
                argumentos["requisitos_faltantes"] = pendiente.get("requisitos_faltantes", [])
                argumentos["motivo_revision"] = pendiente.get("motivo_revision", "Requiere revisión humana")

            registro = llamar_mcp(herramienta, argumentos)
            if not isinstance(registro, dict) or not (registro.get("ok") or registro.get("duplicado")):
                respuesta = "No pude registrar la solicitud todavía. El sistema MCP la rechazó: " + str(registro.get("error", "error desconocido"))
                guardar_mensaje(chat_id, estudiante_id, "assistant", respuesta)
                return {"respuesta": respuesta, "registro": registro}

            ticket_id = registro.get("id")
            if ticket_id is None:
                raise RuntimeError("MCP no devolvió el identificador del ticket")
            codigo = registro.get("codigo_ticket") or f"T-{ticket_id:04d}"
            estado = "en_espera"
            vincular_solicitud(chat_id, estudiante_id, ticket_id, estado)
            respuesta = (
                f"Tu solicitud ha sido registrada correctamente.\n\n"
                f"Código de seguimiento: **{codigo}**\n"
                "Estado: **En espera**.\n\n"
                "El registro no implica que el caso ya esté resuelto."
            )
            guardar_mensaje(chat_id, estudiante_id, "assistant", respuesta)
            return {"respuesta": respuesta, "registro": registro}

        respuesta = "De acuerdo. No registraré el caso todavía. Puedes corregir o ampliar la información de tu solicitud."
        actualizar_contexto(chat_id, estudiante_id, estado_conversacional="capturando")
        guardar_mensaje(chat_id, estudiante_id, "assistant", respuesta)
        return {"respuesta": respuesta, "registro": None}

    descripcion = _descripcion_con_contexto(chat_id, estudiante_id, entrada)
    resultado = analizar_con_orquestador(
        nombre_estudiante,
        correo_institucional,
        descripcion
    )
    actualizar_contexto(
        chat_id,
        estudiante_id,
        estado_conversacional="confirmando" if not resultado.get("requisitos_faltantes") else "capturando",
        analisis_pendiente=resultado,
        nombre_estudiante=nombre_estudiante,
        correo_institucional=correo_institucional,
    )

    if contexto.get("titulo") == "Nueva solicitud":
        actualizar_titulo(chat_id, estudiante_id, entrada[:47] + ("..." if len(entrada) > 50 else ""))

    respuesta = _resumen(resultado)
    guardar_mensaje(chat_id, estudiante_id, "assistant", respuesta)
    return {"respuesta": respuesta, "analisis": resultado, "registro": None}

