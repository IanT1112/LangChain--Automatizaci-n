import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    servidor = Path(__file__).resolve().parent / "mcp_server" / "servidor.py"

    parametros = StdioServerParameters(
        command=sys.executable,
        args=[str(servidor)]
    )

    async with stdio_client(parametros) as (lectura, escritura):
        async with ClientSession(lectura, escritura) as sesion:
            await sesion.initialize()

            herramientas = await sesion.list_tools()

            print("SERVIDOR MCP CONECTADO")
            print("======================")

            for herramienta in herramientas.tools:
                print(f"Herramienta: {herramienta.name}")

            resultado = await sesion.call_tool(
                "registrar_ticket",
                {
                    "nombre_estudiante": "Estudiante de Prueba",
                    "correo_institucional": "prueba@upao.edu.pe",
                    "descripcion": "Solicito una constancia de estudios para un trámite.",
                    "tipo_tramite": "constancia_estudios",
                    "prioridad": "normal",
                    "confianza": 0.95
                }
            )

            print("\nRESULTADO DEL REGISTRO")
            for bloque in resultado.content:
                if bloque.type == "text":
                    print(bloque.text)

            consulta = await sesion.call_tool(
                "consultar_solicitudes",
                {}
            )

            print("\nSOLICITUDES EN BASE DE DATOS")
            for bloque in consulta.content:
                if bloque.type == "text":
                    print(bloque.text)


if __name__ == "__main__":
    asyncio.run(main())
