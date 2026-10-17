
from langchain_core.messages import ToolMessage

from agentes.orquestador_langchain import crear_orquestador


def probar_caso(agente, numero, datos):
    print("\n" + "=" * 55)
    print(f"CASO {numero}")
    print("=" * 55)

    solicitud = f"""
    Nombre del estudiante: {datos['nombre_estudiante']}
    Correo institucional: {datos['correo_institucional']}
    Descripcion: {datos['descripcion']}

    Analiza la solicitud utilizando ambos subagentes.
    No registres ningun ticket.
    """

    resultado = agente.invoke(
        {
            "messages": [
                {"role": "user", "content": solicitud}
            ]
        },
        config={"recursion_limit": 12}
    )

    print("\nHERRAMIENTAS UTILIZADAS:")

    herramientas_usadas = []

    for mensaje in resultado["messages"]:
        for llamada in getattr(mensaje, "tool_calls", []):
            nombre = llamada["name"]
            herramientas_usadas.append(nombre)
            print(f"- {nombre}")

        if isinstance(mensaje, ToolMessage):
            print(f"  Resultado de {mensaje.name} recibido.")

    print("\nRESPUESTA FINAL DEL ORQUESTADOR:")
    print(resultado["messages"][-1].content)

    requeridas = {
        "herramienta_clasificador",
        "herramienta_validador"
    }

    faltantes = requeridas - set(herramientas_usadas)

    if faltantes:
        print("\n[ADVERTENCIA] No se ejecutaron:", faltantes)
    else:
        print("\n[OK] Ambos subagentes fueron ejecutados.")


def main():
    print("=" * 55)
    print("PRUEBA DEL ORQUESTADOR LANGCHAIN")
    print("=" * 55)

    agente = crear_orquestador()

    casos = [
        {
            "nombre_estudiante": "Carlos Ramirez Lopez",
            "correo_institucional": "carlos@upao.edu.pe",
            "descripcion": (
                "Solicito una constancia de estudios "
                "para presentarla en una empresa."
            )
        },
        {
            "nombre_estudiante": "",
            "correo_institucional": "correo@gmail.com",
            "descripcion": "Necesito un documento."
        }
    ]

    for numero, datos in enumerate(casos, start=1):
        probar_caso(agente, numero, datos)


if __name__ == "__main__":
    main()
