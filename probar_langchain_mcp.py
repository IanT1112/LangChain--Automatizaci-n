
import asyncio
import sys
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient


RAIZ = Path(__file__).resolve().parent
SERVIDOR = RAIZ / "mcp_server" / "servidor.py"


async def main():
    print("CONECTANDO LANGCHAIN CON MCP")
    print("=" * 40)

    cliente = MultiServerMCPClient({
        "solicitudes_academicas": {
            "command": sys.executable,
            "args": [str(SERVIDOR)],
            "transport": "stdio"
        }
    })

    herramientas = await cliente.get_tools()

    print("\nHERRAMIENTAS DESCUBIERTAS:")

    for herramienta in herramientas:
        print(f"- {herramienta.name}")

    print(f"\nTotal: {len(herramientas)} herramientas")

    print("\nConexion LangChain-MCP correcta.")


if __name__ == "__main__":
    asyncio.run(main())
