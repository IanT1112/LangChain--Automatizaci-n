"""Pruebas de aislamiento multi-tenant y de la cola de revisión humana (Iteración 2)."""
import sqlite3

import pytest

from database import conexion
from database import chat_db

A = "upao-isia"
B = "upao-civil"


@pytest.fixture
def db_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(conexion, "DB_PATH", tmp_path / "test.db")
    conexion.inicializar_db()
    chat_db.inicializar_chat_db()
    return tmp_path / "test.db"


def ticket(tenant_id, clave, **cambios):
    datos = {
        "nombre_estudiante": "Ana Torres",
        "correo_institucional": "ana@upao.edu.pe",
        "descripcion": "No aparece mi nota del examen parcial.",
        "tipo_tramite": "reclamo_academico",
        "prioridad": "normal",
        "confianza": 0.92,
        "requisitos_faltantes": "[]",
        "requiere_revision": False,
        "motivo_revision": None,
        "estado": "registrado",
        "clave_idempotencia": clave,
        "estudiante_id": "alumno-demo",
        "tenant_id": tenant_id,
    }
    datos.update(cambios)
    return conexion.registrar_solicitud(datos)


def test_existen_dos_tenants_iniciales(db_temporal):
    ids = {t["id"] for t in conexion.listar_tenants()}
    assert {A, B} <= ids


def test_tenant_inexistente_es_rechazado(db_temporal):
    with pytest.raises(PermissionError):
        ticket("escuela-falsa", "c1")
    with pytest.raises(PermissionError):
        chat_db.crear_conversacion("alumno-demo", "escuela-falsa")


def test_ticket_de_a_no_es_visible_desde_b(db_temporal):
    t = ticket(A, "clave-a")

    # Mismo estudiante_id y mismo id de ticket, pero otra organización.
    assert conexion.obtener_solicitud(t["id"], "alumno-demo", A) is not None
    assert conexion.obtener_solicitud(t["id"], "alumno-demo", B) is None
    assert conexion.listar_solicitudes_estudiante("alumno-demo", B) == []
    assert conexion.listar_solicitudes(B) == []
    assert len(conexion.listar_solicitudes(A)) == 1


def test_b_no_puede_modificar_ni_calificar_ticket_de_a(db_temporal):
    t = ticket(A, "clave-a")

    assert conexion.actualizar_estado_atencion(
        t["id"], "cerrado", administrativo=True, tenant_id=B
    ) is None
    assert conexion.obtener_solicitud(t["id"], tenant_id=A)["estado_atencion"] == "en_espera"

    with pytest.raises(PermissionError):
        conexion.registrar_calificacion(t["id"], "alumno-demo", 5, tenant_id=B)


def test_conversacion_aislada_por_tenant(db_temporal):
    chat_a = chat_db.crear_conversacion("alumno-demo", A)
    chat_db.guardar_mensaje(chat_a, "alumno-demo", "user", "Hola", A)

    assert chat_db.listar_conversaciones("alumno-demo", B) == []
    assert chat_db.listar_mensajes(chat_a, "alumno-demo", B) == []
    with pytest.raises(PermissionError):
        chat_db.guardar_mensaje(chat_a, "alumno-demo", "user", "Intrusión", B)
    with pytest.raises(PermissionError):
        chat_db.eliminar_conversacion(chat_a, "alumno-demo", B)


def test_cola_de_revision_por_tenant(db_temporal):
    caso = ticket(A, "rev-a", estado="en_revision", requiere_revision=True,
                  motivo_revision="Confianza insuficiente")
    ticket(B, "rev-b", estado="en_revision", requiere_revision=True)

    cola_a = conexion.listar_en_revision(A)
    assert [c["id"] for c in cola_a] == [caso["id"]]

    # Un revisor de B no puede resolver un caso de A.
    with pytest.raises(PermissionError):
        conexion.resolver_revision(caso["id"], B, "aprobar", "revisor-b")

    aprobado = conexion.resolver_revision(caso["id"], A, "aprobar", "coordinadora", "Datos verificados")
    assert aprobado["estado"] == "registrado"
    assert aprobado["decision_revision"] == "aprobado"
    assert conexion.listar_en_revision(A) == []

    with pytest.raises(ValueError):
        conexion.resolver_revision(caso["id"], A, "rechazar", "coordinadora")


def test_rechazo_cierra_el_ticket(db_temporal):
    caso = ticket(A, "rev-x", estado="en_revision", requiere_revision=True)
    rechazado = conexion.resolver_revision(caso["id"], A, "rechazar", "coordinadora", "No procede")
    assert rechazado["decision_revision"] == "rechazado"
    assert rechazado["estado_atencion"] == "cerrado"


def test_migracion_de_base_antigua_asigna_tenant_por_defecto(tmp_path, monkeypatch):
    """Una base de la Iteración 1 (sin tenant_id) se migra sin perder datos."""
    ruta = tmp_path / "antigua.db"
    with sqlite3.connect(ruta) as db:
        db.execute("""
            CREATE TABLE solicitudes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre_estudiante TEXT NOT NULL, correo_institucional TEXT NOT NULL,
                descripcion TEXT NOT NULL, tipo_tramite TEXT NOT NULL,
                prioridad TEXT NOT NULL, confianza REAL NOT NULL,
                requisitos_faltantes TEXT NOT NULL DEFAULT '[]',
                requiere_revision INTEGER NOT NULL, motivo_revision TEXT,
                estado TEXT NOT NULL, clave_idempotencia TEXT NOT NULL UNIQUE,
                fecha_registro TEXT NOT NULL
            )
        """)
        db.execute("""
            INSERT INTO solicitudes VALUES
            (1, 'Ana', 'ana@upao.edu.pe', 'desc', 'otro', 'normal', 0.5, '[]', 1, NULL,
             'en_revision', 'k1', '2026-01-01')
        """)

    monkeypatch.setattr(conexion, "DB_PATH", ruta)
    conexion.inicializar_db()
    conexion.inicializar_db()  # idempotente

    fila = conexion.obtener_solicitud(1, tenant_id=conexion.TENANT_DEFECTO)
    assert fila is not None
    assert fila["tenant_id"] == conexion.TENANT_DEFECTO