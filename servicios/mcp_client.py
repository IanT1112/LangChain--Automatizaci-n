import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


SERVIDOR = Path(__file__).resolve().parent.parent / "mcp_server" / "servidor.py"


def _extraer_resultado(respuesta):
    if getattr(respuesta, "isError", False):
        raise RuntimeError("La herramienta MCP devolvió un error")

    estructura = getattr(respuesta, "structuredContent", None)
    if estructura is not None:
        if isinstance(estructura, dict) and "result" in estructura:
            return estructura["result"]
        return estructura

    resultados = []
    for bloque in getattr(respuesta, "content", []):
        if getattr(bloque, "type", None) != "text":
            continue
        try:
            datos = json.loads(bloque.text)
        except (TypeError, json.JSONDecodeError):
            continue
        resultados.extend(datos if isinstance(datos, list) else [datos])

    if len(resultados) == 1:
        return resultados[0]
    return resultados


async def _llamar(nombre: str, argumentos: dict):
    parametros = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVIDOR)],
        # El subproceso hereda el entorno (DB_PATH, ADMIN_DEMO_TOKEN, etc.).
        env=dict(os.environ),
    )

    async with stdio_client(parametros) as (lectura, escritura):
        async with ClientSession(lectura, escritura) as sesion:
            await sesion.initialize()
            respuesta = await sesion.call_tool(nombre, argumentos)
            return _extraer_resultado(respuesta)


def llamar_mcp(nombre: str, argumentos: dict):
    """Puente síncrono para Streamlit, que ejecuta una sesión MCP aislada.

    ``argumentos`` debe incluir ``tenant_id``: lo pone el código de la
    aplicación a partir de la sesión, nunca el modelo.
    """
    if "tenant_id" not in argumentos:
        raise ValueError("Toda llamada MCP debe incluir tenant_id")
    return asyncio.run(_llamar(nombre, argumentos))
