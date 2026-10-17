
import json

from langchain.agents import create_agent
from langchain_core.messages import ToolMessage

from agentes.modelo import obtener_modelo
from agentes.herramientas import (
    herramienta_clasificador,
    herramienta_validador
)

UMBRAL_CONFIANZA = 0.80


INSTRUCCION_ORQUESTADOR = """
Eres el Agente Orquestador de un sistema universitario
de Gestion de Solicitudes Academicas.

Tu responsabilidad es coordinar dos subagentes
especializados para analizar solicitudes.

FLUJO OBLIGATORIO:

1. Recibir los datos de la solicitud.

2. Invocar herramienta_clasificador utilizando
   la descripcion original del estudiante.

3. Esperar el resultado del Clasificador.

4. Invocar herramienta_validador utilizando:
   - Nombre del estudiante.
   - Correo institucional.
   - Descripcion original.
   - Tipo de tramite obtenido del Clasificador.
   - Confianza obtenida del Clasificador.

5. Analizar los resultados de ambos subagentes.

6. Determinar si requiere revision.

CRITERIOS PARA REVISION:

- Confianza inferior a 0.80.
- Requisitos incompletos.
- Tipo de tramite "otro".
- El Validador indica requiere_revision = true.

Si se cumple cualquiera de esas condiciones,
la solicitud debe pasar a revision.

RESTRICCIONES:

- No inventes datos.
- No modifiques los resultados de los subagentes.
- No registres tickets.
- No envíes correos.
- No declares aprobado un tramite.
- No omitas ninguno de los subagentes.
- No confundas registro del ticket con aprobacion.
- No uses memoria de conversaciones anteriores.

FORMATO DE RESPUESTA FINAL:

Presenta:
- Tipo de tramite.
- Prioridad.
- Confianza.
- Requisitos completos.
- Requisitos faltantes.
- Requiere revision.
- Estado propuesto: registrado o en_revision.
- Justificacion breve.

Esta etapa es solo de analisis.
El registro real se realizara posteriormente con MCP.
"""


def crear_orquestador():
    modelo = obtener_modelo()

    herramientas = [
        herramienta_clasificador,
        herramienta_validador
    ]

    agente = create_agent(
        model=modelo,
        tools=herramientas,
        system_prompt=INSTRUCCION_ORQUESTADOR
    )

    return agente


def analizar_con_orquestador(
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str
) -> dict:
    """Ejecuta el agente LangChain y consolida con reglas deterministas."""
    agente = crear_orquestador()
    mensaje = (
        f"Nombre: {nombre_estudiante}\n"
        f"Correo: {correo_institucional}\n"
        f"Descripción: {descripcion}\n\n"
        "Invoca primero herramienta_clasificador y luego "
        "herramienta_validador. No registres tickets."
    )

    respuesta = agente.invoke(
        {"messages": [{"role": "user", "content": mensaje}]},
        config={"recursion_limit": 12}
    )

    resultados = {}
    for mensaje in respuesta["messages"]:
        if not isinstance(mensaje, ToolMessage):
            continue
        if mensaje.name not in {"herramienta_clasificador", "herramienta_validador"}:
            continue
        if mensaje.status == "error":
            raise RuntimeError(f"Falló el subagente: {mensaje.name}")
        resultados[mensaje.name] = json.loads(mensaje.content)

    if not {"herramienta_clasificador", "herramienta_validador"}.issubset(resultados):
        raise RuntimeError("El Orquestador no ejecutó ambos subagentes")

    clasificacion = resultados["herramienta_clasificador"]
    validacion = resultados["herramienta_validador"]
    confianza = float(clasificacion["confianza"])
    if not 0 <= confianza <= 1:
        raise ValueError("La confianza del Clasificador está fuera de rango")

    correo_valido = (
        correo_institucional.count("@") == 1
        and bool(correo_institucional.split("@")[0].strip())
        and correo_institucional.lower().endswith("@upao.edu.pe")
    )
    faltantes = list(validacion.get("requisitos_faltantes") or [])
    if not nombre_estudiante.strip() and "nombre completo" not in faltantes:
        faltantes.append("nombre completo")
    if not correo_valido and "correo institucional válido" not in faltantes:
        faltantes.append("correo institucional válido")
    if not descripcion.strip() and "descripción de la solicitud" not in faltantes:
        faltantes.append("descripción de la solicitud")

    requiere_revision = (
        bool(validacion.get("requiere_revision"))
        or bool(faltantes)
        or confianza < UMBRAL_CONFIANZA
        or clasificacion["tipo_tramite"] == "otro"
    )
    motivos = []
    if validacion.get("motivo_revision"):
        motivos.append(validacion["motivo_revision"])
    if confianza < UMBRAL_CONFIANZA:
        motivos.append("Confianza de clasificación insuficiente")
    if clasificacion["tipo_tramite"] == "otro":
        motivos.append("Tipo de trámite no identificado")

    return {
        "nombre_estudiante": nombre_estudiante,
        "correo_institucional": correo_institucional,
        "descripcion": descripcion,
        "tipo_tramite": clasificacion["tipo_tramite"],
        "prioridad": clasificacion["prioridad"],
        "confianza": confianza,
        "justificacion": clasificacion.get("justificacion", ""),
        "requisitos_verificados": validacion.get("requisitos_verificados", []),
        "requisitos_faltantes": faltantes,
        "requiere_revision": requiere_revision,
        "motivo_revision": "; ".join(motivos) or "Requiere revisión humana",
        "estado": "en_revision" if requiere_revision else "registrado",
    }
