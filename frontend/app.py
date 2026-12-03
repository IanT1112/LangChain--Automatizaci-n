
import sys
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from database.conexion import TENANT_DEFECTO, inicializar_db, listar_tenants, obtener_solicitud, resumen_uso
from database.chat_db import (
    inicializar_chat_db,
    crear_conversacion,
    listar_conversaciones,
    obtener_conversacion,
    listar_mensajes,
    eliminar_conversacion,
)
from agentes import deep_agent
from servicios.chat_service import procesar_mensaje
from servicios.mcp_client import llamar_mcp

# ==========================================
# CONFIGURACION
# ==========================================

st.set_page_config(
    page_title="Asistente Academico | UPAO",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

ESTUDIANTE_DEMO = "alumno_demo_001"
NOMBRE_DEMO = "Ana Torres (demo)"
CORREO_DEMO = "ana.demo@upao.edu.pe"

inicializar_db()
inicializar_chat_db()

# ==========================================
# ESTILOS GENERALES
# ==========================================

st.markdown("""
<style>
    /* Tema claro con contraste legible en todos los controles. */
    :root {
        color-scheme: light;
        --ink: #172b4d;
        --ink-soft: #52627a;
        --muted: #52627a;
        --line: #cbd5e1;
        --surface: #ffffff;
        --canvas: #f5f7fa;
        --navy: #1e3a5f;
        --navy-hover: #294e7a;
        --teal: #0f766e;
    }

    html, body, [class*="css"] {
        font-family: 'Inter', 'Segoe UI', sans-serif;
    }

    .stApp {
        background: var(--canvas);
        color: var(--ink);
    }

    /* Contraste explícito para los componentes nativos de Streamlit */
    .stApp,
    .stApp p,
    .stApp span,
    .stApp label,
    .stApp small,
    .stApp li,
    .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stMarkdownContainer"] p,
    .stApp [data-testid="stMarkdownContainer"] li,
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] small {
        color: var(--ink);
    }

    .stApp [data-testid="stCaptionContainer"],
    .stApp [data-testid="stCaptionContainer"] p,
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: var(--muted) !important;
    }

    .block-container {
        max-width: 920px;
        padding-top: 2.75rem;
        padding-bottom: 5rem;
    }

    /* Barra lateral */
    [data-testid="stSidebar"] {
        background: var(--surface);
        border-right: 1px solid var(--line);
    }

    [data-testid="stSidebar"] > div:first-child {
        padding: 2rem 1.25rem;
    }

    [data-testid="stSidebar"] .stButton button,
    div.stButton > button {
        border-radius: 8px;
        min-height: 42px;
        padding: 0.62rem 0.9rem;
        font-weight: 600;
        transition: background 150ms ease, border-color 150ms ease, color 150ms ease;
    }

    [data-testid="stSidebar"] .stButton button {
        text-align: left;
        justify-content: flex-start;
    }

    [data-testid="stSidebar"] .stButton button[kind="primary"],
    div.stButton > button[kind="primary"] {
        background: var(--navy);
        border: 1px solid var(--navy);
        color: #ffffff;
    }

    [data-testid="stSidebar"] .stButton button[kind="primary"]:hover,
    div.stButton > button[kind="primary"]:hover {
        background: var(--navy-hover);
        border-color: var(--navy-hover);
    }

    [data-testid="stSidebar"] .stButton button[kind="secondary"],
    div.stButton > button[kind="secondary"] {
        background: var(--surface);
        border: 1px solid var(--line);
        color: var(--ink-soft);
    }

    [data-testid="stSidebar"] .stButton button[kind="secondary"]:hover,
    div.stButton > button[kind="secondary"]:hover {
        border-color: var(--line);
        background: #f0f4f8;
        color: var(--navy);
    }

    div.stButton > button[kind="primary"] *,
    [data-testid="stSidebar"] .stButton button[kind="primary"] * {
        color: #ffffff !important;
    }

    div.stButton > button[kind="secondary"] *,
    [data-testid="stSidebar"] .stButton button[kind="secondary"] * {
        color: var(--ink-soft) !important;
    }

    /* Encabezados */
    .app-heading {
        font-size: 1.7rem;
        font-weight: 750;
        letter-spacing: -0.04em;
        color: var(--ink);
        margin-bottom: 0.3rem;
    }

    .app-subheading {
        color: var(--muted);
        font-size: 0.9rem;
        margin-bottom: 1.8rem;
    }

    .sidebar-brand {
        font-size: 1.16rem;
        font-weight: 750;
        letter-spacing: -0.025em;
        color: var(--ink);
    }

    .sidebar-label {
        color: #52627a;
        font-size: 0.69rem;
        font-weight: 750;
        letter-spacing: 0.11em;
        margin: 1.4rem 0 0.65rem;
    }

    .student-card {
        margin-top: 1.25rem;
        padding: 0.85rem 0.9rem;
        border: 1px solid var(--line);
        border-radius: 9px;
        background: #f8fafc;
    }

    .student-card-label {
        color: #52627a;
        font-size: 0.62rem;
        font-weight: 750;
        letter-spacing: 0.08em;
    }

    .student-card-name {
        margin-top: 0.4rem;
        color: var(--ink);
        font-size: 0.84rem;
        font-weight: 700;
    }

    .student-card-email {
        margin-top: 0.15rem;
        color: var(--muted);
        font-size: 0.73rem;
    }

    /* Bienvenida */
    .welcome {
        text-align: center;
        padding: 4.5rem 0 2.4rem;
    }

    .welcome-symbol {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 56px;
        height: 56px;
        margin-bottom: 1.2rem;
        border: 1px solid #cbd8e6;
        border-radius: 16px;
        background: #eaf0f6;
        font-size: 1.8rem;
    }

    .welcome-title {
        font-size: 2.05rem;
        font-weight: 750;
        color: var(--ink);
        letter-spacing: -0.045em;
    }

    .welcome-description {
        max-width: 520px;
        margin: 0.7rem auto 0;
        font-size: 0.95rem;
        line-height: 1.6;
        color: var(--muted);
    }

    /* Tarjetas */
    .suggestion-card {
        min-height: 112px;
        margin-bottom: 0.55rem;
        padding: 1.25rem;
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 10px;
        box-shadow: 0 4px 14px rgba(23, 43, 77, 0.04);
    }

    .suggestion-title {
        font-size: 0.94rem;
        font-weight: 700;
        color: var(--ink);
    }

    .suggestion-description {
        margin-top: 0.45rem;
        color: var(--muted);
        font-size: 0.83rem;
        line-height: 1.5;
    }

    /* Mensajes */
    [data-testid="stChatMessage"] {
        margin-bottom: 0.7rem;
        padding: 0.95rem 1rem;
        border: 1px solid var(--line);
        border-radius: 10px;
        background: var(--surface);
    }

    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] span,
    [data-testid="stChatMessage"] li,
    [data-testid="stChatMessage"] strong {
        color: var(--ink) !important;
    }

    [data-testid="stChatInput"] {
        border: 1px solid #c9d5e2;
        border-radius: 10px;
        background: var(--surface);
    }

    [data-testid="stChatInput"] textarea,
    [data-testid="stChatInput"] input {
        color: var(--ink) !important;
        background: var(--surface) !important;
        -webkit-text-fill-color: var(--ink) !important;
        caret-color: var(--navy) !important;
    }

    [data-testid="stChatInput"] textarea::placeholder,
    [data-testid="stChatInput"] input::placeholder {
        color: #64748b !important;
        opacity: 1 !important;
        -webkit-text-fill-color: #64748b !important;
    }

    /* Indicador de estado */
    .status {
        display: inline-block;
        padding: 0.38rem 0.7rem;
        border: 1px solid #cbd8e6;
        border-radius: 999px;
        background: #eaf0f6;
        color: var(--navy);
        font-size: 0.78rem;
        font-weight: 700;
    }

    .status-wait {
        border-color: #ead8ae;
        background: #fff8e8;
        color: #896719;
    }

    .status-done {
        border-color: #b9ddd1;
        background: #edf9f5;
        color: #146b61;
    }

    /* Separadores y avisos nativos */
    hr {
        border-color: var(--line);
    }

    [data-testid="stAlert"] {
        border: 1px solid #cbd8e6;
        border-radius: 9px;
        background: #eef4f8;
    }

    [data-testid="stAlert"] p,
    [data-testid="stAlert"] span {
        color: var(--ink) !important;
    }

    /* Los controles también deben ser claros si el navegador usa tema oscuro. */
    .stApp h1, .stApp h2, .stApp h3,
    .stApp h4, .stApp h5, .stApp h6 {
        color: var(--ink);
    }

    [data-testid="stHeader"],
    [data-testid="stBottom"],
    [data-testid="stBottomBlockContainer"] {
        background: var(--canvas);
        color: var(--ink);
    }

    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-testid="stChatInput"] > div {
        background: var(--surface) !important;
        color: var(--ink) !important;
        border-color: #94a3b8 !important;
    }

    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea {
        -webkit-text-fill-color: var(--ink);
        caret-color: var(--navy);
    }

    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stTextArea"] textarea::placeholder {
        color: var(--muted);
        opacity: 1;
    }

    [data-testid="stForm"] {
        background: var(--surface);
        border-color: var(--line);
        border-radius: 10px;
    }

    [data-testid="stFormSubmitButton"] button {
        background: var(--navy);
        border: 1px solid var(--navy);
        border-radius: 8px;
        color: #ffffff;
    }

    [data-testid="stFormSubmitButton"] button p,
    [data-testid="stFormSubmitButton"] button span {
        color: #ffffff !important;
    }

    [data-testid="stChatInputSubmitButton"],
    [data-testid="stSidebarCollapseButton"] button,
    [data-testid="stExpandSidebarButton"] button,
    [data-testid="stHeader"] button {
        color: var(--navy) !important;
    }

    [data-testid="stChatInputSubmitButton"]:disabled {
        color: #64748b !important;
        opacity: 0.65;
    }

    .stApp [data-testid="stMarkdownContainer"] code {
        background: #eaf0f6;
        color: #173b65;
        border: 1px solid var(--line);
        border-radius: 4px;
    }

    .stApp [data-testid="stMarkdownContainer"] a {
        color: #1d4ed8;
        text-decoration: underline;
    }

    .stApp button:focus-visible,
    .stApp input:focus-visible,
    .stApp textarea:focus-visible {
        outline: 2px solid #1d4ed8 !important;
        outline-offset: 3px;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-top: 1rem;
        }

        .welcome {
            padding-top: 2rem;
        }

        .welcome-title {
            font-size: 1.6rem;
        }
    }
</style>
""", unsafe_allow_html=True)


# ==========================================
# SESION
# ==========================================

if "chat_actual" not in st.session_state:
    st.session_state.chat_actual = None

if "autenticado" not in st.session_state:
    # Modo demo local: no representa una autenticación institucional real.
    st.session_state.autenticado = True

TENANTS = {t["id"]: t for t in listar_tenants()}
if st.session_state.get("tenant_id") not in TENANTS:
    st.session_state.tenant_id = TENANT_DEFECTO if TENANT_DEFECTO in TENANTS else next(iter(TENANTS))
if "rol" not in st.session_state:
    st.session_state.rol = "Estudiante"


def tenant_actual() -> str:
    # El tenant lo fija la sesión (login demo), nunca el texto del usuario ni el LLM.
    return st.session_state.tenant_id


def cambiar_contexto():
    st.session_state.chat_actual = None


# ==========================================
# FUNCIONES DEL CHAT
# ==========================================

def nueva_conversacion():
    chat_id = crear_conversacion(ESTUDIANTE_DEMO, tenant_actual())
    st.session_state.chat_actual = chat_id
    return chat_id


def estado_visual(estado):
    opciones = {
        "pendiente": "○ Pendiente",
        "en_espera": "◷ En espera",
        "en_atencion": "◷ En atención",
        "atendido": "✓ Atendido",
        "cerrado": "✓ Atendido",
    }
    return opciones.get(estado, "○ Pendiente")


def estado_css(estado):
    opciones = {
        "pendiente": "status",
        "en_espera": "status status-wait",
        "en_atencion": "status status-wait",
        "atendido": "status status-done",
        "cerrado": "status status-done",
    }
    return opciones.get(estado, "status")


def enviar_mensaje(chat_id, entrada):
    return procesar_mensaje(
        chat_id=chat_id,
        estudiante_id=ESTUDIANTE_DEMO,
        nombre_estudiante=NOMBRE_DEMO,
        correo_institucional=CORREO_DEMO,
        entrada=entrada,
        tenant_id=tenant_actual(),
    )


ICONOS_TAREA = {"hecha": "✅", "en_curso": "⏳", "pendiente": "⬜", "omitida": "➖"}


def mostrar_traza(chat_id):
    """Muestra cómo trabajó el Deep Agent: plan, memoria y consumo."""
    traza = deep_agent.obtener_traza(deep_agent.obtener_grafo(), tenant_actual(), ESTUDIANTE_DEMO, chat_id)
    if not traza["plan"]:
        return
    with st.expander("🔎 Cómo trabajó el Deep Agent (plan, memoria y costo)"):
        col_plan, col_uso = st.columns([0.55, 0.45], gap="medium")
        with col_plan:
            st.markdown(f"**Intención detectada por el orquestador:** `{traza['intencion']}`")
            st.markdown("**Plan (vive en el estado del grafo):**")
            for tarea in traza["plan"]:
                st.markdown(f"{ICONOS_TAREA.get(tarea['estado'], '⬜')} {tarea['contenido']}  \n"
                            f"<span style='color:#64748b;font-size:0.8rem'>{tarea['estado']}</span>",
                            unsafe_allow_html=True)
        with col_uso:
            from agentes.costos import costo_usd
            usos = traza["uso"]
            entrada = sum(u["input_tokens"] for u in usos)
            salida = sum(u["output_tokens"] for u in usos)
            costo = sum(costo_usd(u["modelo"], u["input_tokens"], u["output_tokens"]) for u in usos)
            st.markdown("**Consumo de esta conversación:**")
            st.metric("Llamadas al modelo", len(usos))
            st.metric("Tokens entrada / salida", f"{entrada:,} / {salida:,}")
            st.metric("Costo estimado (USD)", f"${costo:.5f}")
        st.markdown("**Memoria del agente (archivos virtuales):**")
        for nombre, contenido in traza["archivos"].items():
            st.caption(f"📄 {nombre}")
            st.code(contenido, language="json" if nombre.endswith(".json") else None)


def iniciar_con_ejemplo(texto):
    chat_id = nueva_conversacion()
    enviar_mensaje(chat_id, texto)
    st.rerun()


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand">'
        '🎓 Asistente Académico'
        '</div>',
        unsafe_allow_html=True,
    )

    st.caption("Portal estudiantil · Prototipo · Iteración 2")

    st.selectbox(
        "Organización (tenant)",
        options=list(TENANTS),
        format_func=lambda t: TENANTS[t]["nombre"],
        key="tenant_id",
        on_change=cambiar_contexto,
        help="Cada organización tiene sus datos aislados y su propio umbral de confianza.",
    )
    st.radio(
        "Ingresar como",
        options=["Estudiante", "Coordinación (revisor)"],
        key="rol",
        horizontal=True,
        on_change=cambiar_contexto,
    )
    st.caption(f"Umbral de confianza de esta organización: **{TENANTS[tenant_actual()]['umbral_confianza']:.2f}**")

    st.markdown(
        '<div class="student-card">'
        '<div class="student-card-label">IDENTIDAD DE DEMOSTRACIÓN</div>'
        f'<div class="student-card-name">{NOMBRE_DEMO}</div>'
        f'<div class="student-card-email">{CORREO_DEMO}</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.write("")

    if st.button(
        "＋ Nueva solicitud",
        type="primary",
        width="stretch",
    ):
        nueva_conversacion()
        st.rerun()

    st.markdown(
        '<div class="sidebar-label">HISTORIAL</div>',
        unsafe_allow_html=True,
    )

    conversaciones = listar_conversaciones(
        ESTUDIANTE_DEMO, tenant_actual()
    )

    if not conversaciones:
        st.caption("Aún no tienes solicitudes.")

    for conversacion in conversaciones:
        chat_id = conversacion["id"]
        estado = estado_visual(conversacion["estado"])
        titulo = conversacion["titulo"]

        seleccionada = (
            st.session_state.chat_actual == chat_id
        )

        columna_chat, columna_eliminar = st.columns([0.84, 0.16], gap="small")

        with columna_chat:
            if st.button(
                f"{estado}  ·  {titulo}",
                key=f"historial_{chat_id}",
                width="stretch",
                type="primary" if seleccionada else "secondary",
            ):
                st.session_state.chat_actual = chat_id
                st.rerun()

        with columna_eliminar:
            if st.button(
                "🗑",
                key=f"eliminar_{chat_id}",
                help="Eliminar esta conversación",
                width="stretch",
            ):
                eliminar_conversacion(chat_id, ESTUDIANTE_DEMO, tenant_actual())
                if st.session_state.chat_actual == chat_id:
                    st.session_state.chat_actual = None
                st.rerun()

    st.divider()

    st.caption("○ Pendiente")
    st.caption("◷ En espera")
    st.caption("✓ Atendido")

    st.divider()
    st.caption("Modo de demostración local")
    st.caption("Sin inicio de sesión institucional")

    if st.button("Cerrar sesión", width="stretch"):
        st.session_state.autenticado = False
        st.session_state.chat_actual = None
        st.rerun()


if not st.session_state.autenticado:
    st.markdown(
        '<div class="welcome">'
        '<div class="welcome-title">Sesión cerrada</div>'
        '<div class="welcome-description">'
        'La autenticación institucional todavía no está configurada. '
        'Puedes continuar únicamente en el modo demo local.'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    if st.button("Ingresar en modo demo", type="primary"):
        st.session_state.autenticado = True
        st.rerun()
    st.stop()


# ==========================================
# ENCABEZADO PRINCIPAL
# ==========================================

st.markdown(
    '<div class="app-heading">'
    'Asistente Académico'
    '</div>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="app-subheading">'
    'Un espacio para tus solicitudes, consultas y reclamos.'
    '</div>',
    unsafe_allow_html=True,
)

chat_id = st.session_state.chat_actual


# ==========================================
# PANEL DE COORDINACIÓN (revisor humano, tickets y costos)
# ==========================================

def panel_coordinacion():
    tenant = tenant_actual()
    st.markdown(f"### Panel de coordinación · {TENANTS[tenant]['nombre']}")
    clave = st.text_input(
        "Clave de coordinación (ADMIN_DEMO_TOKEN del .env)",
        type="password",
        key=f"clave_admin_{tenant}",
    )
    if not clave:
        st.info("Ingresa la clave de coordinación para operar. Las herramientas MCP la validan en el servidor.")
        return

    tab_rev, tab_tickets, tab_costos, tab_agente = st.tabs(
        ["🧑‍⚖️ Revisión humana", "🎫 Tickets", "💰 Costos (FinOps)", "🧠 Deep Agent"]
    )

    with tab_rev:
        casos = llamar_mcp("listar_casos_en_revision", {"tenant_id": tenant, "clave_admin": clave})
        casos = casos if isinstance(casos, list) else [casos]
        if casos and casos[0].get("ok") is False:
            st.error(casos[0]["error"])
        elif not casos:
            st.success("No hay casos pendientes de revisión en esta organización.")
        for caso in casos:
            if caso.get("ok") is False:
                continue
            with st.expander(f"{caso['codigo_ticket']} · {caso['tipo_tramite']} · confianza {caso['confianza']:.2f}"):
                st.markdown(f"**Estudiante:** {caso['nombre_estudiante']} ({caso['correo_institucional']})")
                st.markdown(f"**Motivo de revisión:** {caso.get('motivo_revision') or '-'}")
                st.markdown(f"**Datos faltantes:** {caso.get('requisitos_faltantes')}")
                st.text_area("Descripción", caso["descripcion"], disabled=True, key=f"desc_{caso['id']}")
                with st.form(f"revision_{caso['id']}"):
                    revisor = st.text_input("Revisor", value="Coordinación académica")
                    comentario = st.text_area("Comentario de la revisión")
                    c1, c2 = st.columns(2)
                    aprobar = c1.form_submit_button("✅ Aprobar y registrar", type="primary")
                    rechazar = c2.form_submit_button("❌ Rechazar y cerrar")
                if aprobar or rechazar:
                    r = llamar_mcp("resolver_revision_ticket", {
                        "tenant_id": tenant, "solicitud_id": caso["id"],
                        "decision": "aprobar" if aprobar else "rechazar",
                        "revisor": revisor, "clave_admin": clave, "comentario": comentario,
                    })
                    if r.get("ok"):
                        st.success("Revisión registrada.")
                        st.rerun()
                    else:
                        st.error(r.get("error"))

    with tab_tickets:
        tickets = llamar_mcp("consultar_solicitudes", {"tenant_id": tenant, "clave_admin": clave})
        tickets = [t for t in (tickets if isinstance(tickets, list) else [tickets]) if t.get("id")]
        if not tickets:
            st.caption("Sin tickets en esta organización.")
        else:
            st.dataframe(
                [{k: t.get(k) for k in ("codigo_ticket", "tipo_tramite", "prioridad", "confianza", "estado",
                                        "estado_atencion", "decision_revision", "calificacion", "fecha_registro")}
                 for t in tickets],
                width="stretch", hide_index=True,
            )
            with st.form("cambiar_estado"):
                c1, c2 = st.columns(2)
                elegido = c1.selectbox("Ticket", tickets, format_func=lambda t: f"{t['codigo_ticket']} · {t['estado_atencion']}")
                nuevo = c2.selectbox("Nuevo estado de atención", ["en_atencion", "atendido", "cerrado"])
                if st.form_submit_button("Actualizar estado"):
                    r = llamar_mcp("actualizar_estado_ticket", {
                        "tenant_id": tenant, "solicitud_id": elegido["id"],
                        "estado_atencion": nuevo, "clave_admin": clave,
                    })
                    st.success("Estado actualizado.") if r.get("ok") else st.error(r.get("error"))
                    if r.get("ok"):
                        st.rerun()

    with tab_costos:
        resumen = resumen_uso(tenant)
        total = resumen["total"]
        st.caption("Consumo real medido en cada llamada al modelo y atribuido a esta organización (etiquetado por tenant).")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Invocaciones", total["invocaciones"])
        m2.metric("Costo total (USD)", f"${total['costo_usd']:.4f}")
        m3.metric("Costo por invocación", f"${total['costo_por_invocacion']:.5f}")
        m4.metric("Tokens prom. entrada / salida",
                  f"{total['tokens_entrada_por_invocacion']:.0f} / {total['tokens_salida_por_invocacion']:.0f}")
        if resumen["por_nodo"]:
            st.markdown("**Desglose por nodo del Deep Agent**")
            st.dataframe(resumen["por_nodo"], width="stretch", hide_index=True)

    with tab_agente:
        st.markdown("**Grafo del Deep Agent** (generado desde el código con LangGraph)")
        imagen = RAIZ / "docs" / "diagramas" / "grafo_deep_agent.png"
        if imagen.exists():
            st.image(str(imagen))
        st.code(deep_agent.exportar_mermaid(), language="text")
        st.markdown("**Frenos configurados**")
        st.markdown(
            f"- Máximo de rondas pidiendo datos: `{deep_agent.MAX_ITERACIONES}`\n"
            f"- Máximo de correcciones: `{deep_agent.MAX_CORRECCIONES}`\n"
            f"- Presupuesto de tokens por turno: `{deep_agent.PRESUPUESTO_TOKENS:,}`\n"
            f"- recursion_limit: `{deep_agent.RECURSION_LIMIT}`"
        )


if st.session_state.rol == "Coordinación (revisor)":
    panel_coordinacion()
    st.stop()


# ==========================================
# PANTALLA DE BIENVENIDA
# ==========================================

if chat_id is None:
    st.markdown("""
    <div class="welcome">
        <div class="welcome-symbol">🎓</div>
        <div class="welcome-title">
            ¿En qué puedo ayudarte?
        </div>
        <div class="welcome-description">
            Describe tu solicitud o reclamo académico
            y te ayudaremos a iniciar el proceso.
        </div>
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns(2, gap="medium")

    with col1:
        st.markdown("""
        <div class="suggestion-card">
            <div class="suggestion-title">
                Reclamar una nota
            </div>
            <div class="suggestion-description">
                Reporta errores o inconvenientes
                con una calificación.
            </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "Iniciar reclamo",
            width="stretch",
        ):
            iniciar_con_ejemplo(
                "Quiero presentar un reclamo "
                "por una nota académica."
            )

    with col2:
        st.markdown("""
        <div class="suggestion-card">
            <div class="suggestion-title">
                Solicitar un documento
            </div>
            <div class="suggestion-description">
                Solicita constancias, certificados
                u otros documentos académicos.
            </div>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "Solicitar documento",
            width="stretch",
        ):
            iniciar_con_ejemplo(
                "Quiero solicitar una constancia "
                "de estudios."
            )

    st.write("")
    st.info(
        "Versión de demostración. "
        "No ingreses información personal real."
    )

    if st.button(
        "Iniciar conversación",
        type="primary",
    ):
        nueva_conversacion()
        st.rerun()


# ==========================================
# CONVERSACION ACTIVA
# ==========================================

else:
    conversacion = obtener_conversacion(
        chat_id,
        ESTUDIANTE_DEMO,
        tenant_actual(),
    )

    if conversacion is None:
        st.error("Esta conversación no está disponible.")
        st.session_state.chat_actual = None
        st.stop()

    ticket = (
        obtener_solicitud(conversacion["solicitud_id"], ESTUDIANTE_DEMO, tenant_actual())
        if conversacion.get("solicitud_id") else None
    )
    estado = ticket.get("estado_atencion", conversacion["estado"]) if ticket else conversacion["estado"]

    st.markdown(
        f'<span class="{estado_css(estado)}">'
        f'{estado_visual(estado)}'
        '</span>',
        unsafe_allow_html=True,
    )

    st.write("")
    st.divider()

    mensajes = listar_mensajes(
        chat_id,
        ESTUDIANTE_DEMO,
        tenant_actual(),
    )

    if not mensajes:
        with st.chat_message("assistant"):
            st.markdown(
                "**Hola, bienvenido al asistente académico.**"
            )
            st.write(
                "Cuéntame qué ocurrió o qué trámite "
                "necesitas realizar. Estoy aquí para ayudarte."
            )

    for mensaje in mensajes:
        with st.chat_message(mensaje["rol"]):
            st.markdown(mensaje["contenido"])

    mostrar_traza(chat_id)

    if ticket and ticket.get("estado_atencion") in {"atendido", "cerrado"} and ticket.get("calificacion") is None:
        st.markdown("### Calificar atención")
        st.caption("Esta opción solo está disponible porque el caso ya fue cerrado.")
        with st.form(f"calificar_{ticket['id']}"):
            estrellas = st.select_slider("Calificación", options=[1, 2, 3, 4, 5], value=5)
            comentario = st.text_area("Comentario opcional", max_chars=500)
            enviar_calificacion = st.form_submit_button("Guardar calificación")

        if enviar_calificacion:
            resultado_calificacion = llamar_mcp(
                "registrar_calificacion_ticket",
                {
                    "tenant_id": tenant_actual(),
                    "solicitud_id": ticket["id"],
                    "estudiante_id": ESTUDIANTE_DEMO,
                    "calificacion": estrellas,
                    "comentario": comentario,
                },
            )
            if resultado_calificacion.get("ok"):
                st.success("Gracias por calificar la atención recibida.")
                st.rerun()
            else:
                st.error(resultado_calificacion.get("error", "No se pudo guardar la calificación."))

    entrada = st.chat_input(
        "Escribe tu reclamo o solicitud..."
    )

    if entrada and entrada.strip():
        with st.spinner("Analizando tu solicitud..."):
            try:
                enviar_mensaje(chat_id, entrada.strip())
            except Exception as error:
                st.error(
                    "No se pudo procesar el mensaje. "
                    "Revisa la configuración local del modelo y MCP."
                )
                st.caption(str(error))
            else:
                st.rerun()
