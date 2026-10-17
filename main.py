from database.conexion import inicializar_db, listar_solicitudes


def main():
    print("====================================")
    print("GESTION DE SOLICITUDES ACADEMICAS")
    print("====================================")

    inicializar_db()
    print("Base de datos SQLite inicializada correctamente.")

    solicitudes = listar_solicitudes()
    print(f"Solicitudes registradas: {len(solicitudes)}")


if __name__ == "__main__":
    main()
