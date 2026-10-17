
from typing import Literal
from pydantic import BaseModel, Field

from agentes.modelo import obtener_modelo


class ResultadoValidacion(BaseModel):
    requisitos_completos: bool = Field(
        description="Indica si los datos mínimos están completos"
    )

    requisitos_verificados: list[str] = Field(
        description="Datos cuya presencia pudo comprobarse"
    )

    requisitos_faltantes: list[str] = Field(
        description="Datos obligatorios ausentes o inválidos"
    )

    requiere_revision: bool = Field(
        description="Indica si necesita revisión humana"
    )

    motivo_revision: str = Field(
        description="Motivo de revisión o cadena vacía si no requiere"
    )


INSTRUCCION = """
Eres el Subagente Validador de solicitudes académicas.

TU RESPONSABILIDAD:
- Verificar la presencia de datos mínimos.
- Identificar información faltante o inválida.
- Determinar si se necesita revisión humana.
- Explicar el motivo de revisión.

REGLAS DE VALIDACION DEL PROTOTIPO:
1. El estudiante debe proporcionar nombre completo.
2. Debe tener correo institucional @upao.edu.pe.
3. La descripción debe expresar claramente la solicitud.
4. El tipo de trámite debe ser identificable.

IMPORTANTE:
Estas son reglas de validación del prototipo,
no requisitos oficiales de los trámites universitarios.

CRITERIOS PARA REVISION:
- Nombre o correo faltante.
- Correo institucional inválido.
- Descripción insuficiente o ambigua.
- Tipo de trámite "otro".
- Confianza de clasificación inferior a 0.80.

RESTRICCIONES:
- No inventes requisitos académicos.
- No supongas que se adjuntaron documentos.
- No registres tickets.
- No modifiques información.
- No declares aprobado un trámite.
- Devuelve únicamente los resultados de validación.
"""


def validar_solicitud(
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str,
    tipo_tramite: str,
    confianza: float
) -> dict:

    modelo = obtener_modelo()

    validador = modelo.with_structured_output(
        ResultadoValidacion,
        method="json_schema"
    )

    datos = f"""
    Nombre: {nombre_estudiante}
    Correo: {correo_institucional}
    Descripción: {descripcion}
    Tipo de trámite: {tipo_tramite}
    Confianza de clasificación: {confianza}
    """

    respuesta = validador.invoke([
        ("system", INSTRUCCION),
        ("human", datos)
    ])

    return respuesta.model_dump()
