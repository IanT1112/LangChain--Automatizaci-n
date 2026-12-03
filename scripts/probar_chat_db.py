
from database.conexion import inicializar_db
from database.chat_db import (
    inicializar_chat_db,
    crear_conversacion,
    guardar_mensaje,
    listar_conversaciones,
    listar_mensajes
)


def main():
    inicializar_db()
    inicializar_chat_db()

    estudiante = "alumno_demo_001"

    chat_id = crear_conversacion(estudiante)

    guardar_mensaje(
        chat_id,
        estudiante,
        "user",
        "Quiero reclamar porque no aparece mi nota."
    )

    guardar_mensaje(
        chat_id,
        estudiante,
        "assistant",
        "He recibido tu mensaje de demostracion."
    )

    print("CHAT CREADO:", chat_id)

    print("\nCONVERSACIONES:")
    for chat in listar_conversaciones(estudiante):
        print(chat["titulo"], "|", chat["estado"])

    print("\nMENSAJES:")
    for mensaje in listar_mensajes(chat_id, estudiante):
        print(mensaje["rol"], ":", mensaje["contenido"])

    # Comprobar que otro estudiante no pueda consultar el chat.
    ajenos = listar_mensajes(chat_id, "otro_alumno")
    assert ajenos == []

    print("\nPrueba de aislamiento basico: OK")
    print("Base de datos de conversaciones: OK")


if __name__ == "__main__":
    main()
