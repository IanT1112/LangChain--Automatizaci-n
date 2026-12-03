
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agentes.orquestador import procesar_solicitud


# ==========================================
# CONFIGURACION
# ==========================================

RAIZ = Path(__file__).resolve().parent
SERVIDOR = RAIZ / "mcp_server" / "servidor.py"


# ==========================================
# INTERPRETAR RESPUESTAS MCP
# ==========================================

def extraer_datos_mcp(respuesta):
    """
    Convierte una respuesta MCP en datos de Python.

    Soporta contenido estructurado y bloques
    de texto con JSON.
    """

    if respuesta.isError:
        raise RuntimeError(
            "La herramienta MCP devolvio un error."
        )

    estructura = getattr(
        respuesta, "structuredContent", None
    )

    if isinstance(estructura, dict):
        if "result" in estructura:
            return estructura["result"]

        if "solicitudes" in estructura:
            return estructura["solicitudes"]

        return estructura

    if isinstance(estructura, list):
        return estructura

    resultados = []

    for bloque in respuesta.content:
        if bloque.type != "text":
            continue

        try:
            datos = json.loads(bloque.text)
        except json.JSONDecodeError:
            continue

        if isinstance(datos, list):
            resultados.extend(datos)

        elif isinstance(datos, dict):
            if isinstance(datos.get("result"), list):
                resultados.extend(datos["result"])
            else:
                resultados.append(datos)

    if len(resultados) == 1:
        return resultados[0]

    return resultados


# ==========================================
# REGISTRAR SOLICITUD MEDIANTE MCP
# ==========================================

async def ejecutar_registro(sesion, resultado):
    """
    Ejecuta la herramienta MCP correspondiente
    segun la decision del Orquestador.
    """

    datos = {
        "nombre_estudiante": resultado["nombre_estudiante"],
        "correo_institucional": resultado["correo_institucional"],
        "descripcion": resultado["descripcion"],
        "tipo_tramite": resultado["tipo_tramite"],
        "prioridad": resultado["prioridad"],
        "confianza": resultado["confianza"]
    }

    if resultado["requiere_revision"]:
        herramienta = "registrar_en_revision"

        datos["requisitos_faltantes"] = resultado[
            "requisitos_faltantes"
        ]

        datos["motivo_revision"] = resultado[
            "motivo_revision"
        ]

    else:
        herramienta = "registrar_ticket"

    print(f"\n[MCP] Ejecutando: {herramienta}")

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
            "Formato inesperado de respuesta de registro."
        )

    if registro.get("duplicado"):
        print(
            f"[IDEMPOTENCIA] La solicitud ya existe. "
            f"ID: {registro.get('id')}"
        )

    elif registro.get("ok") is True:
        print(
            f"[MCP] Solicitud registrada correctamente. "
            f"ID: {registro.get('id')}"
        )

    else:
        print(
            "[MCP] No se pudo registrar la solicitud: "
            f"{registro.get('error', 'Error desconocido')}"
        )

    return registro


# ==========================================
# CONSULTAR SOLICITUDES
# ==========================================

async def consultar_registros(sesion):
    """
    Consulta las solicitudes mediante MCP
    y muestra los registros de SQLite.
    """

    print("\n" + "=" * 50)
    print("CONSULTANDO SOLICITUDES EN SQLITE")
    print("=" * 50)

    respuesta = await sesion.call_tool(
        "consultar_solicitudes",
        {}
    )

    datos = extraer_datos_mcp(respuesta)

    if isinstance(datos, dict):
        if "id" in datos:
            registros = [datos]
        elif isinstance(datos.get("result"), list):
            registros = datos["result"]
        elif isinstance(datos.get("solicitudes"), list):
            registros = datos["solicitudes"]
        else:
            raise RuntimeError(
                f"Formato de consulta no reconocido: {datos}"
            )

    elif isinstance(datos, list):
        registros = datos

    else:
        raise RuntimeError(
            f"Tipo de respuesta inesperado: {type(datos).__name__}"
        )

    registros = [
        registro
        for registro in registros
        if isinstance(registro, dict) and "id" in registro
    ]

    print(f"\nTotal de solicitudes: {len(registros)}")

    for registro in registros:
        print(
            f"Ticket {registro['id']} | "
            f"{registro.get('tipo_tramite', 'sin_tipo')} | "
            f"{registro.get('estado', 'sin_estado')}"
        )

    return registros


# ==========================================
# EJECUCION PRINCIPAL
# ==========================================

async def main():

    print("=" * 50)
    print("SISTEMA MULTIAGENTE DE SOLICITUDES ACADEMICAS")
    print("=" * 50)

    parametros = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVIDOR)]
    )

    async with stdio_client(parametros) as (leer, escribir):
        async with ClientSession(leer, escribir) as sesion:

            await sesion.initialize()

            print("\n[MCP] Servidor conectado correctamente")

            # ----------------------------------
            # CASOS DE PRUEBA
            # ----------------------------------

            casos = [
                {
                    "nombre_estudiante": "Maria Lopez Garcia",
                    "correo_institucional": "maria@upao.edu.pe",
                    "descripcion": (
                        "Solicito un certificado de estudios "
                        "para presentar en una empresa."
                    )
                },
                {
                    "nombre_estudiante": "",
                    "correo_institucional": "estudiante@gmail.com",
                    "descripcion": "Necesito un documento."
                }
            ]

            # ----------------------------------
            # PROCESAR CADA SOLICITUD
            # ----------------------------------

            for numero, caso in enumerate(casos, start=1):

                print("\n" + "=" * 50)
                print(f"CASO {numero}")
                print("=" * 50)

                resultado = procesar_solicitud(**caso)

                print("\n[ORQUESTADOR] Estado decidido:")
                print(resultado["estado"])

                await ejecutar_registro(
                    sesion,
                    resultado
                )

            # ----------------------------------
            # CONSULTAR BASE DE DATOS
            # ----------------------------------

            await consultar_registros(sesion)

            print("\n" + "=" * 50)
            print("INTEGRACION FINALIZADA")
            print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
