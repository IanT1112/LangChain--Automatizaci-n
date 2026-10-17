import json

from agentes.orquestador import procesar_solicitud


def main():
    print("====================================")
    print("PRUEBA DEL AGENTE ORQUESTADOR")
    print("====================================")

    print("\nCASO 1: SOLICITUD COMPLETA")

    resultado1 = procesar_solicitud(
        nombre_estudiante="Carlos Ramirez Lopez",
        correo_institucional="carlos@upao.edu.pe",
        descripcion=(
            "Solicito una constancia de estudios "
            "para presentarla en una empresa."
        )
    )

    print("\nRESULTADO FINAL:")
    print(json.dumps(
        resultado1,
        indent=2,
        ensure_ascii=False
    ))

    print("\n" + "=" * 40)
    print("CASO 2: SOLICITUD INCOMPLETA")

    resultado2 = procesar_solicitud(
        nombre_estudiante="",
        correo_institucional="correo@gmail.com",
        descripcion="Necesito un documento."
    )

    print("\nRESULTADO FINAL:")
    print(json.dumps(
        resultado2,
        indent=2,
        ensure_ascii=False
    ))


if __name__ == "__main__":
    main()
