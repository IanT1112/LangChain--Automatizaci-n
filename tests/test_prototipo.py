import json

import pytest

from database import conexion
from database import chat_db


@pytest.fixture
def db_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(conexion, "DB_PATH", tmp_path / "test.db")
    conexion.inicializar_db()
    chat_db.inicializar_chat_db()
    return tmp_path / "test.db"


def datos_ticket(**cambios):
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
        "clave_idempotencia": "clave-demo",
        "estudiante_id": "alumno-demo",
    }
    datos.update(cambios)
    return datos


def test_migracion_idempotencia_y_aislamiento(db_temporal):
    primero = conexion.registrar_solicitud(datos_ticket())
    segundo = conexion.registrar_solicitud(datos_ticket())

    assert primero["ok"] is True
    assert primero["codigo_ticket"] == "T-0001"
    assert segundo["duplicado"] is True
    assert segundo["id"] == primero["id"]
    assert conexion.listar_solicitudes_estudiante("otro-alumno") == []


def test_calificacion_solo_ticket_cerrado(db_temporal):
    ticket = conexion.registrar_solicitud(datos_ticket())

    with pytest.raises(ValueError):
        conexion.registrar_calificacion(ticket["id"], "alumno-demo", 5)

    conexion.actualizar_estado_atencion(
        ticket["id"], "cerrado", administrativo=True
    )
    actualizado = conexion.registrar_calificacion(
        ticket["id"], "alumno-demo", 5, "Atención clara"
    )

    assert actualizado["calificacion"] == 5
    with pytest.raises(ValueError):
        conexion.registrar_calificacion(ticket["id"], "alumno-demo", 4)


def test_conversacion_no_se_expone_a_otro_estudiante(db_temporal):
    chat_id = chat_db.crear_conversacion("alumno-demo")
    chat_db.guardar_mensaje(chat_id, "alumno-demo", "user", "Mi solicitud")

    assert chat_db.listar_mensajes(chat_id, "alumno-demo")
    assert chat_db.listar_mensajes(chat_id, "otro-alumno") == []
    with pytest.raises(PermissionError):
        chat_db.guardar_mensaje(chat_id, "otro-alumno", "user", "Intrusión")


def test_contexto_pendiente_es_json(db_temporal):
    chat_id = chat_db.crear_conversacion("alumno-demo")
    chat_db.actualizar_contexto(
        chat_id,
        "alumno-demo",
        estado_conversacional="confirmando",
        analisis_pendiente={"tipo_tramite": "reclamo_academico"},
    )
    contexto = chat_db.obtener_contexto(chat_id, "alumno-demo")
    assert contexto["estado_conversacional"] == "confirmando"
    assert contexto["analisis_pendiente"]["tipo_tramite"] == "reclamo_academico"
