
from agentes.clasificador import clasificar_solicitud
from agentes.validador import validar_solicitud


UMBRAL_CONFIANZA = 0.80


def procesar_solicitud(
    nombre_estudiante: str,
    correo_institucional: str,
    descripcion: str
) -> dict:

    print("\n[ORQUESTADOR] Solicitud recibida")

    # PASO 1: Invocar al Subagente Clasificador
    print("[ORQUESTADOR] Invocando al Clasificador...")

    clasificacion = clasificar_solicitud(descripcion)

    print("[CLASIFICADOR] Tipo:", clasificacion["tipo_tramite"])
    print("[CLASIFICADOR] Prioridad:", clasificacion["prioridad"])
    print("[CLASIFICADOR] Confianza:", clasificacion["confianza"])

    # PASO 2: Invocar al Subagente Validador
    print("\n[ORQUESTADOR] Invocando al Validador...")

    validacion = validar_solicitud(
        nombre_estudiante=nombre_estudiante,
        correo_institucional=correo_institucional,
        descripcion=descripcion,
        tipo_tramite=clasificacion["tipo_tramite"],
        confianza=clasificacion["confianza"]
    )

    print(
        "[VALIDADOR] Requiere revisión:",
        validacion["requiere_revision"]
    )

    # PASO 3: Consolidar los resultados
    print("\n[ORQUESTADOR] Consolidando resultados...")

    confianza_baja = (
        clasificacion["confianza"] < UMBRAL_CONFIANZA
    )

    requisitos_incompletos = (
        not validacion["requisitos_completos"]
    )

    tipo_desconocido = (
        clasificacion["tipo_tramite"] == "otro"
    )

    requiere_revision = (
        validacion["requiere_revision"]
        or requisitos_incompletos
        or confianza_baja
        or tipo_desconocido
    )

    motivos = []

    if validacion["motivo_revision"]:
        motivos.append(validacion["motivo_revision"])

    if confianza_baja:
        motivos.append("Confianza de clasificación insuficiente")

    if tipo_desconocido:
        motivos.append("Tipo de trámite no identificado")

    if requisitos_incompletos and not motivos:
        motivos.append("Requisitos incompletos")

    # PASO 4: Decidir la ruta
    estado = "en_revision" if requiere_revision else "registrado"

    print("[ORQUESTADOR] Decisión:", estado)

    # PASO 5: Preparar el registro
    resultado = {
        "nombre_estudiante": nombre_estudiante,
        "correo_institucional": correo_institucional,
        "descripcion": descripcion,
        "tipo_tramite": clasificacion["tipo_tramite"],
        "prioridad": clasificacion["prioridad"],
        "confianza": clasificacion["confianza"],
        "justificacion": clasificacion["justificacion"],
        "requisitos_verificados": validacion["requisitos_verificados"],
        "requisitos_faltantes": validacion["requisitos_faltantes"],
        "requiere_revision": requiere_revision,
        "motivo_revision": "; ".join(motivos),
        "estado": estado
    }

    return resultado
