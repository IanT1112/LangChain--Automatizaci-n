
import asyncio
import json
import sys
from pathlib import Path

from langchain_core.messages import ToolMessage
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agentes.orquestador_langchain import crear_orquestador
from probar_integracion import extraer_datos_mcp


RAIZ = Path(__file__).resolve().parent
SERVIDOR = RAIZ / "mcp_server" / "servidor.py"
UMBRAL = 0.80


def analizar_con_agentes(agente, solicitud):
    """Ejecuta ambos subagentes y recupera sus resultados."""

    mensaje = (
        f"Nombre: {solicitud['nombre_estudiante']}\n"
        f"Correo: {solicitud['correo_institucional']}\n"
        f"Descripcion: {solicitud['descripcion']}\n"
        "Usa el Clasificador y luego el Validador. "
        "No registres tickets."
    )

    respuesta = agente.invoke(
        {"messages": [{"role": "user", "content": mensaje}]},
        config={"recursion_limit": 12}
    )

    resultados = {}

    for msg in respuesta["messages"]:
        if not isinstance(msg, ToolMessage):
            continue

        if msg.name in (
            "herramienta_clasificador",
            "herramienta_validador"
        ):
            if msg.status == "error":
                raise RuntimeError(
                    f"Fallo el subagente: {msg.name}"
                )

            # Los subagentes devuelven JSON.
            resultados[msg.name] = json.loads(msg.content)

    requeridos = {
        "herramienta_clasificador",
        "herramienta_validador"
    }

    if not requeridos.issubset(resultados):
        raise RuntimeError(
            "El Orquestador no ejecuto ambos subagentes."
        )

    return resultados


def preparar_registro(solicitud, resultados):
    """Aplica reglas de decisión verificables en Python."""

    clasificacion = resultados["herramienta_clasificador"]
    validacion = resultados["herramienta_validador"]

    confianza = clasificacion["confianza"]

    if not isinstance(confianza, (int, float)):
        raise ValueError("Confianza no numerica")

    if not 0 <= confianza <= 1:
        raise ValueError("Confianza fuera de rango")

    nombre = solicitud["nombre_estudiante"]
    correo = solicitud["correo_institucional"]
    descripcion = solicitud["descripcion"]

    correo_valido = (
        correo.count("@") == 1
        and bool(correo.split("@")[0])
        and correo.lower().endswith("@upao.edu.pe")
    )

    requiere_revision = (
        validacion["requiere_revision"]
        or not validacion["requisitos_completos"]
        or bool(validacion["requisitos_faltantes"])
        or confianza < UMBRAL
        or clasificacion["tipo_tramite"] == "otro"
        or not nombre.strip()
        or not correo_valido
        or not descripcion.strip()
    )

    datos = {
        "nombre_estudiante": nombre,
        "correo_institucional": correo,
        "descripcion": descripcion,
        "tipo_tramite": clasificacion["tipo_tramite"],
        "prioridad": clasificacion["prioridad"],
        "confianza": confianza
    }

    if requiere_revision:
        datos["requisitos_faltantes"] = validacion[
            "requisitos_faltantes"
        ]

        datos["motivo_revision"] = (
            validacion["motivo_revision"]
            or "Requiere verificacion humana"
        )

        herramienta = "registrar_en_revision"
    else:
        herramienta = "registrar_ticket"

    return herramienta, datos


async def main():
    print("=" * 55)
    print("SISTEMA MULTIAGENTE LANGCHAIN + MCP + SQLITE")
    print("=" * 55)

    agente = crear_orquestador()

    parametros = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVIDOR)]
    )

    casos = [
        {
            "nombre_estudiante": "Pedro Torres Gomez",
            "correo_institucional": "pedro@upao.edu.pe",
            "descripcion": (
                "Solicito una constancia de estudios "
                "para presentarla en una empresa."
            )
        },
        {
            "nombre_estudiante": "",
            "correo_institucional": "prueba@gmail.com",
            "descripcion": "Necesito un documento."
        }
    ]

    async with stdio_client(parametros) as (leer, escribir):
        async with ClientSession(leer, escribir) as sesion:
            await sesion.initialize()

            for numero, solicitud in enumerate(casos, 1):
                print(f"\n{'=' * 55}")
                print(f"CASO {numero}")
                print("=" * 55)

                # Ejecutar agentes sin bloquear la conexión MCP.
                resultados = await asyncio.to_thread(
                    analizar_con_agentes,
                    agente,
                    solicitud
                )

                print("\n[IA] Resultados:")
                print(json.dumps(
                    resultados,
                    indent=2,
                    ensure_ascii=False
                ))

                herramienta, datos = preparar_registro(
                    solicitud,
                    resultados
                )

                print(f"\n[DECISION] {herramienta}")

                respuesta = await sesion.call_tool(
                    herramienta,
                    datos
                )

                registro = extraer_datos_mcp(respuesta)

                print("\n[MCP] Resultado:")
                print(json.dumps(
                    registro,
                    indent=2,
                    ensure_ascii=False
                ))

                if not isinstance(registro, dict):
                    raise RuntimeError(
                        "Respuesta de registro inesperada"
                    )

                if registro.get("duplicado"):
                    print("[OK] Duplicado detectado")
                elif registro.get("ok") is True:
                    print("[OK] Registro creado")
                else:
                    raise RuntimeError(
                        f"Registro rechazado: {registro}"
                    )

            print("\n[SISTEMA] Consultando SQLite...")

            consulta = await sesion.call_tool(
                "consultar_solicitudes",
                {}
            )

            registros = extraer_datos_mcp(consulta)

            if isinstance(registros, dict):
                registros = registros.get("result", [])

            if not isinstance(registros, list):
                raise RuntimeError("Consulta con formato inesperado")

            print(f"Total de solicitudes: {len(registros)}")

            for registro in registros:
                print(
                    f"ID: {registro['id']} | "
                    f"Estado: {registro['estado']}"
                )

    print("\nSISTEMA EJECUTADO CORRECTAMENTE")


if __name__ == "__main__":
    asyncio.run(main())
