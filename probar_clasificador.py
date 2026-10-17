
import json

from agentes.clasificador import clasificar_solicitud


def main():
    descripcion = (
        "Necesito una constancia de estudios "
        "para presentarla en una empresa."
    )

    print("SUBAGENTE CLASIFICADOR")
    print("======================")
    print(f"Solicitud: {descripcion}")

    resultado = clasificar_solicitud(descripcion)

    print("\nRESULTADO DE LA CLASIFICACION:")
    print(json.dumps(resultado, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
