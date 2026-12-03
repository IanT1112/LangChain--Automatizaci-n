from agentes.modelo import obtener_modelo


def main():
    print("CONECTANDO CON EL MODELO DE IA...")

    modelo = obtener_modelo()

    respuesta = modelo.invoke(
        "Eres un asistente académico. "
        "Responde únicamente: Conexión exitosa."
    )

    print("RESPUESTA DEL MODELO:")
    print(respuesta.content)


if __name__ == "__main__":
    main()