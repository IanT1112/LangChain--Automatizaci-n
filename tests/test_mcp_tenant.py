"""Pruebas del servidor MCP multi-tenant (Iteración 2)."""
import pytest

from database import conexion
from mcp_server import servidor

A = "upao-isia"     # umbral 0.80
B = "upao-civil"    # umbral 0.85
TOKEN = "token-de-prueba"


@pytest.fixture
def db_temporal(tmp_path, monkeypatch):
    ruta = tmp_path / "test.db"
    monkeypatch.setattr(conexion, "DB_PATH", ruta)
    monkeypatch.setenv("ADMIN_DEMO_TOKEN", TOKEN)
    conexion.inicializar_db()
    return ruta


def registrar(tenant_id, confianza=0.9, descripcion="No aparece mi nota del parcial", **extra):
    return servidor.registrar_ticket(
        tenant_id=tenant_id,
        nombre_estudiante="Ana Torres",
        correo_institucional="ana@upao.edu.pe",
        descripcion=descripcion,
        tipo_tramite="reclamo_academico",
        prioridad="normal",
        confianza=confianza,
        estudiante_id="alumno-demo",
        **extra,
    )


def en_revision(tenant_id, descripcion="Quiero algo pero no sé qué"):
    return servidor.registrar_en_revision(
        tenant_id=tenant_id,
        nombre_estudiante="Ana Torres",
        correo_institucional="ana@upao.edu.pe",
        descripcion=descripcion,
        tipo_tramite="otro",
        prioridad="normal",
        confianza=0.5,
        requisitos_faltantes=[],
        motivo_revision="Tipo de trámite no identificado",
        estudiante_id="alumno-demo",
    )


def test_tenant_invalido_es_rechazado_por_todas_las_tools(db_temporal):
    assert registrar("escuela-falsa")["ok"] is False
    assert servidor.consultar_solicitudes("escuela-falsa", "alumno-demo")[0]["ok"] is False
    assert servidor.consultar_ticket("escuela-falsa", 1, "alumno-demo")["ok"] is False
    assert servidor.obtener_configuracion_tenant("escuela-falsa")["ok"] is False


def test_umbral_de_confianza_depende_del_tenant(db_temporal):
    # 0.82 supera el umbral de A (0.80) pero no el de B (0.85).
    assert registrar(A, confianza=0.82)["ok"] is True
    rechazo = registrar(B, confianza=0.82)
    assert rechazo["ok"] is False
    assert "registrar_en_revision" in rechazo["que_hacer"]


def test_misma_solicitud_en_dos_tenants_no_es_duplicado(db_temporal):
    a = registrar(A)
    b = registrar(B)
    assert a["ok"] is True and b["ok"] is True
    assert a["id"] != b["id"]
    assert registrar(A)["duplicado"] is True


def test_consultas_mcp_aisladas_por_tenant(db_temporal):
    t = registrar(A)
    assert len(servidor.consultar_solicitudes(A, "alumno-demo")) == 1
    assert servidor.consultar_solicitudes(B, "alumno-demo") == []
    assert servidor.consultar_ticket(A, t["id"], "alumno-demo")["id"] == t["id"]
    assert servidor.consultar_ticket(B, t["id"], "alumno-demo")["ok"] is False


def test_operaciones_admin_exigen_token(db_temporal):
    t = registrar(A)
    assert servidor.actualizar_estado_ticket(A, t["id"], "cerrado", "malo")["ok"] is False
    assert servidor.listar_casos_en_revision(A, "malo")[0]["ok"] is False
    assert servidor.actualizar_estado_ticket(A, t["id"], "cerrado", TOKEN)["ok"] is True
    # Un administrador del tenant B no encuentra el ticket de A.
    assert servidor.actualizar_estado_ticket(B, t["id"], "cerrado", TOKEN)["ok"] is False


def test_flujo_revisor_humano(db_temporal):
    caso = en_revision(A)
    en_revision(B, "Otro caso de la escuela civil")

    cola = servidor.listar_casos_en_revision(A, TOKEN)
    assert [c["id"] for c in cola] == [caso["id"]]

    assert servidor.resolver_revision_ticket(B, caso["id"], "aprobar", "rev-b", TOKEN)["ok"] is False
    resultado = servidor.resolver_revision_ticket(
        A, caso["id"], "aprobar", "Coordinadora ISIA", TOKEN, "Se verificó el caso"
    )
    assert resultado["ok"] is True
    assert resultado["ticket"]["estado"] == "registrado"
    assert servidor.listar_casos_en_revision(A, TOKEN) == []

    notificaciones = conexion.listar_notificaciones("alumno-demo", A)
    assert any(n["tipo"] == "revision_resuelta" for n in notificaciones)
    assert all(n["tenant_id"] == A for n in notificaciones)


def test_llamada_real_por_stdio(db_temporal, monkeypatch):
    """Levanta el servidor MCP como subproceso y llama una tool de verdad."""
    from servicios.mcp_client import llamar_mcp

    monkeypatch.setenv("DB_PATH", str(db_temporal))
    config = llamar_mcp("obtener_configuracion_tenant", {"tenant_id": B})
    assert config["ok"] is True
    assert config["umbral_confianza"] == 0.85

    with pytest.raises(ValueError):
        llamar_mcp("consultar_solicitudes", {"estudiante_id": "x"})  # sin tenant_id
