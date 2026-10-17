
from typing import Literal
from pydantic import BaseModel, Field

from agentes.modelo import obtener_modelo


class ResultadoClasificacion(BaseModel):
    tipo_tramite: Literal[
        "constancia_estudios",
        "certificado_estudios",
        "reserva_aula",
        "cambio_horario",
        "reclamo_academico",
        "otro"
    ] = Field(description="Tipo de trámite académico identificado")

    prioridad: Literal["baja", "normal", "alta"] = Field(
        description="Prioridad según la urgencia y el contexto"
    )

    confianza: float = Field(
        ge=0,
        le=1,
        description="Confianza estimada de la clasificación"
    )

    justificacion: str = Field(
        description="Explicación breve de la clasificación"
    )


INSTRUCCION = """
Eres el Subagente Clasificador de solicitudes académicas
de una universidad.

TU RESPONSABILIDAD:
- Analizar la descripción de una solicitud.
- Identificar el tipo de trámite académico.
- Asignar una prioridad.
- Estimar una confianza entre 0 y 1.
- Justificar brevemente la clasificación.

TIPOS DE TRÁMITES:
- constancia_estudios
- certificado_estudios
- reserva_aula
- cambio_horario
- reclamo_academico
- otro

CRITERIOS:
- Prioridad alta: urgencia explícita y justificada.
- Prioridad normal: trámite habitual.
- Prioridad baja: consulta sin urgencia.
- Cuando la solicitud sea ambigua, utilizar "otro"
  y reducir la confianza.

RESTRICCIONES:
- No inventes información.
- No registres tickets.
- No decidas si los requisitos están completos.
- No asegures que un trámite será aprobado.
- La confianza es una estimación del modelo,
  no una probabilidad estadísticamente calibrada.
"""


def clasificar_solicitud(descripcion: str) -> dict:
    modelo = obtener_modelo()

    clasificador = modelo.with_structured_output(
        ResultadoClasificacion,
        method="json_schema"
    )

    respuesta = clasificador.invoke([
        ("system", INSTRUCCION),
        ("human", f"Solicitud del estudiante: {descripcion}")
    ])

    return respuesta.model_dump()
