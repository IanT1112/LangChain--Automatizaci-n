
import json

from agentes.validador import validar_solicitud


def main():
    print("SUBAGENTE VALIDADOR")
    print("====================")

    # Caso 1: Solicitud completa
    print("\nCASO 1: SOLICITUD COMPLETA")

    resultado1 = validar_solicitud(
        nombre_estudiante="Carlos Ramirez Lopez",
        correo_institucional="carlos@upao.edu.pe",
        descripcion="Solicito una constancia de estudios para un trámite laboral.",
        tipo_tramite="constancia_estudios",
        confianza=0.95
    )

    print(json.dumps(
        resultado1,
        indent=2,
        ensure_ascii=False
    ))

    # Caso 2: Solicitud incompleta
    print("\nCASO 2: SOLICITUD INCOMPLETA")

    resultado2 = validar_solicitud(
        nombre_estudiante="",
        correo_institucional="correo@gmail.com",
        descripcion="Necesito un documento.",
        tipo_tramite="otro",
        confianza=0.40
    )

    print(json.dumps(
        resultado2,
        indent=2,
        ensure_ascii=False
    ))


if __name__ == "__main__":
    main()
