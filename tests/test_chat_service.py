"""Integración chat_service + Deep Agent + persistencia + costos (sin LLM real)."""
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agentes import deep_agent
from database import chat_db, conexion
from servicios import chat_service
from tests.test_deep_agent import fijar

A, B = "upao-isia", "upao-civil"


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(conexion, "DB_PATH", tmp_path / "test.db")
    conexion.inicializar_db()
    chat_db.inicializar_chat_db()

    def mcp_real_en_proceso(nombre, argumentos):
        # Llama las tools del servidor MCP en el mismo proceso (sin subproceso).
        from mcp_server import servidor
        return getattr(servidor, nombre)(**argumentos)

    monkeypatch.setattr(deep_agent.mcp_client, "llamar_mcp", mcp_real_en_proceso)
    return deep_agent.construir_grafo(InMemorySaver())


def enviar(grafo, chat_id, texto, tenant=A):
    return chat_service.procesar_mensaje(
        chat_id, "alumno", "Ana Torres", "ana@upao.edu.pe", texto, tenant_id=tenant, grafo=grafo
    )


def test_flujo_completo_registra_vincula_y_cobra_por_tenant(entorno, monkeypatch):
    fijar(monkeypatch)
    chat_id = chat_db.crear_conversacion("alumno", A)

    r1 = enviar(entorno, chat_id, "No aparece mi nota del parcial de Machine Learning")
    assert r1["esperando"] == "confirmacion"
    r2 = enviar(entorno, chat_id, "sí")
    assert r2["resultado"] == "registrado"

    conversacion = chat_db.obtener_conversacion(chat_id, "alumno", A)
    assert conversacion["solicitud_id"] is not None
    assert conexion.obtener_solicitud(conversacion["solicitud_id"], "alumno", A)["tenant_id"] == A
    assert len(chat_db.listar_mensajes(chat_id, "alumno", A)) == 4

    uso_a = conexion.resumen_uso(A)["total"]
    assert uso_a["invocaciones"] == 1           # el turno "sí" no llama al LLM
    assert uso_a["costo_usd"] > 0
    assert conexion.resumen_uso(B)["total"]["invocaciones"] == 0


def test_conversacion_de_otro_tenant_es_rechazada(entorno, monkeypatch):
    fijar(monkeypatch)
    chat_id = chat_db.crear_conversacion("alumno", A)
    with pytest.raises(PermissionError):
        enviar(entorno, chat_id, "hola", tenant=B)


def test_caso_dudoso_llega_a_la_cola_del_revisor(entorno, monkeypatch):
    fijar(monkeypatch, confianza=0.5, tipo="otro")
    chat_id = chat_db.crear_conversacion("alumno", A)
    enviar(entorno, chat_id, "Necesito algo raro")
    r = enviar(entorno, chat_id, "sí")
    assert r["resultado"] == "en_revision"
    cola = conexion.listar_en_revision(A)
    assert len(cola) == 1 and cola[0]["conversacion_id"] == chat_id
    assert conexion.listar_en_revision(B) == []
