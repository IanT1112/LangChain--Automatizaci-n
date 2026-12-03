"""Genera los diagramas del proyecto en docs/diagramas/ (PNG y PDF).

    .\\.venv\\Scripts\\python.exe -m scripts.generar_diagramas

1. grafo_deep_agent      · grafo LangGraph real (nodos y aristas leídos del código)
2. componentes           · vista lógica (Sesión 12): componentes e interfaces
3. arquitectura_local    · vista de despliegue de la demo (equipo local)
4. arquitectura_aws      · propuesta de producción en AWS (no desplegada)
Requiere requirements-dev.txt.
"""
import math
import sys
from pathlib import Path

import pypdfium2
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
SALIDA = RAIZ / "docs" / "diagramas"

try:
    pdfmetrics.registerFont(TTFont("F", "C:/Windows/Fonts/arial.ttf"))
    pdfmetrics.registerFont(TTFont("FB", "C:/Windows/Fonts/arialbd.ttf"))
    pdfmetrics.registerFont(TTFont("FI", "C:/Windows/Fonts/ariali.ttf"))
    F, FB, FI = "F", "FB", "FI"
except Exception:  # fuera de Windows
    F, FB, FI = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"

NAVY = colors.HexColor("#0B2E4F")
GRIS = colors.HexColor("#5A6675")
LINEA = colors.HexColor("#1F6FB2")
FONDO = colors.HexColor("#F4F7FB")
# Paleta por categoría (iconografía AWS, Sesión 12)
COMPUTO = colors.HexColor("#ED7100")
ALMACEN = colors.HexColor("#7AA116")
BASEDATOS = colors.HexColor("#C925D1")
RED = colors.HexColor("#8C4FFF")
SEGURIDAD = colors.HexColor("#DD344C")
IA = colors.HexColor("#01A88D")
GOBIERNO = colors.HexColor("#E7157B")
GENERAL = colors.HexColor("#232F3E")


# ------------------------------------------------------------------ primitivas
def texto(d, x, y, s, size=9, font=None, color=NAVY, anchor="middle"):
    d.add(String(x, y, s, fontName=font or F, fontSize=size, fillColor=color, textAnchor=anchor))


def caja(d, cx, cy, w, h, titulo, lineas=(), color=LINEA, relleno=colors.white, size=9.5, estereotipo=None):
    x, y = cx - w / 2, cy - h / 2
    d.add(Rect(x, y, w, h, rx=6, ry=6, fillColor=relleno, strokeColor=color, strokeWidth=1.6))
    d.add(Rect(x, y + h - 5, w, 5, fillColor=color, strokeColor=None))
    top = y + h - 19
    if estereotipo:
        texto(d, cx, top, estereotipo, 7.5, FI, GRIS)
        top -= 12
    texto(d, cx, top, titulo, size, FB)
    for i, linea in enumerate(lineas):
        texto(d, cx, top - 12 - i * 10.5, linea, 7.6, F, GRIS)
    return (x, y, w, h)


def componente(d, cx, cy, w, h, titulo, realizado, lineas=(), color=LINEA):
    x, y, _, _ = caja(d, cx, cy, w, h, titulo, lineas, color, estereotipo="«component»")
    for dy in (h * 0.62, h * 0.42):  # icono UML de componente
        d.add(Rect(x - 6, y + dy, 12, 7, fillColor=colors.white, strokeColor=color, strokeWidth=1.2))
    texto(d, cx, y + 7, realizado, 7.2, FI, color)


def icono_servicio(d, cx, cy, color, sigla, nombre, detalle, w=118):
    d.add(Rect(cx - 19, cy - 2, 38, 38, rx=4, ry=4, fillColor=color, strokeColor=None))
    texto(d, cx, cy + 13, sigla, 10, FB, colors.white)
    texto(d, cx, cy - 14, nombre, 8.2, FB)
    texto(d, cx, cy - 25, detalle, 7.2, F, GRIS)


def frontera(d, x, y, w, h, etiqueta, color=GENERAL):
    d.add(Rect(x, y, w, h, rx=8, ry=8, fillColor=None, strokeColor=color, strokeWidth=1.2, strokeDashArray=[5, 3]))
    texto(d, x + 10, y + h - 15, etiqueta, 8.5, FB, color, "start")


def flecha(d, puntos, color=LINEA, discontinua=False, etiqueta=None, pos=None, ancho=1.3):
    for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]):
        d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=ancho,
                   strokeDashArray=[4, 3] if discontinua else None))
    (x1, y1), (x2, y2) = puntos[-2], puntos[-1]
    a = math.atan2(y2 - y1, x2 - x1)
    p = [x2, y2,
         x2 - 8 * math.cos(a - 0.38), y2 - 8 * math.sin(a - 0.38),
         x2 - 8 * math.cos(a + 0.38), y2 - 8 * math.sin(a + 0.38)]
    d.add(Polygon(p, fillColor=color, strokeColor=color))
    if etiqueta:
        if pos is None:
            i = len(puntos) // 2
            (ax, ay), (bx, by) = puntos[i - 1], puntos[i]
            pos = ((ax + bx) / 2, (ay + by) / 2 + 4)
        ancho_txt = pdfmetrics.stringWidth(etiqueta, F, 7.5) + 6
        d.add(Rect(pos[0] - ancho_txt / 2, pos[1] - 3, ancho_txt, 11, fillColor=colors.white, strokeColor=None))
        texto(d, pos[0], pos[1], etiqueta, 7.5, F, color)


def interfaz(d, x1, y1, x2, y2, nombre, detalle, lado="arriba"):
    """Interfaz provista (piruleta) en el proveedor y requerida en el consumidor."""
    d.add(Line(x1, y1, x2, y2, strokeColor=LINEA, strokeWidth=1.2))
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    d.add(Circle(mx, my, 6, fillColor=colors.white, strokeColor=LINEA, strokeWidth=1.4))
    if lado == "derecha":
        texto(d, mx + 11, my + 2, nombre, 7.6, FB, LINEA, "start")
        texto(d, mx + 11, my - 9, detalle, 7, F, GRIS, "start")
    elif lado == "izquierda":
        texto(d, mx - 11, my + 2, nombre, 7.6, FB, LINEA, "end")
        texto(d, mx - 11, my - 9, detalle, 7, F, GRIS, "end")
    else:
        texto(d, mx, my + 10, nombre, 7.6, FB, LINEA)
        texto(d, mx, my - 16, detalle, 7, F, GRIS)


def guardar(d, nombre):
    SALIDA.mkdir(parents=True, exist_ok=True)
    pdf = SALIDA / f"{nombre}.pdf"
    renderPDF.drawToFile(d, str(pdf))
    pagina = pypdfium2.PdfDocument(str(pdf))[0]
    pagina.render(scale=2.5).to_pil().save(SALIDA / f"{nombre}.png")
    print("generado", SALIDA / f"{nombre}.png")


# ------------------------------------------------------------------ 1. grafo
def diagrama_grafo():
    from agentes.deep_agent import construir_grafo

    grafo = construir_grafo().get_graph()
    W, H = 1000, 720
    d = Drawing(W, H)
    d.add(Rect(0, 0, W, H, fillColor=colors.white, strokeColor=None))
    texto(d, 30, H - 30, "Grafo del Deep Agent (LangGraph StateGraph)", 15, FB, NAVY, "start")
    texto(d, 30, H - 46, "Generado a partir del grafo compilado en agentes/deep_agent.py · aristas discontinuas = condicionales",
          8.5, F, GRIS, "start")

    pos = {
        "__start__": (500, 645), "orquestador": (500, 585),
        "subagente_clasificador": (320, 480), "consultar_tickets": (650, 480), "fuera_alcance": (870, 480),
        "subagente_validador": (320, 395), "subagente_consultor": (650, 395),
        "consolidar": (320, 310), "pedir_datos": (110, 395), "confirmar": (320, 215),
        "registrar": (215, 115), "cancelar": (430, 115), "__end__": (650, 60),
    }
    estilo = {
        "orquestador": (NAVY, "Orquestador", ["planifica: escribe el plan", "y elige la ruta (LLM)"]),
        "subagente_clasificador": (IA, "Subagente Clasificador", ["tipo · prioridad · confianza (LLM)"]),
        "subagente_validador": (IA, "Subagente Validador", ["requisitos mínimos (LLM)"]),
        "subagente_consultor": (IA, "Subagente Consultor", ["responde con datos MCP (LLM)"]),
        "consolidar": (GENERAL, "Consolidar", ["reglas deterministas", "umbral del tenant · frenos"]),
        "pedir_datos": (COMPUTO, "pedir_datos", ["interrupt(): faltan datos", "máx. 2 rondas"]),
        "confirmar": (COMPUTO, "confirmar", ["interrupt(): el estudiante", "confirma (HITL)"]),
        "registrar": (RED, "registrar", ["MCP: registrar_ticket /", "registrar_en_revision"]),
        "cancelar": (GRIS, "cancelar", ["no escribe nada"]),
        "consultar_tickets": (RED, "consultar_tickets", ["MCP: consultar_solicitudes", "(filtrado por tenant)"]),
        "fuera_alcance": (GRIS, "fuera_alcance", ["respuesta fija, sin LLM"]),
    }
    tam = {n: (180, 54) for n in estilo}
    tam["pedir_datos"] = (150, 54)

    def borde(n, hacia):
        x, y = pos[n]
        if n in ("__start__", "__end__"):
            return x, y + (14 if hacia == "arriba" else -14)
        w, h = tam[n]
        return {"arriba": (x, y + h / 2), "abajo": (x, y - h / 2), "izq": (x - w / 2, y), "der": (x + w / 2, y)}[hacia]

    etiquetas = {
        ("orquestador", "subagente_clasificador"): "tramite",
        ("orquestador", "consultar_tickets"): "consulta_estado",
        ("orquestador", "fuera_alcance"): "fuera_alcance",
        ("consolidar", "pedir_datos"): "faltan datos",
        ("consolidar", "confirmar"): "completo o freno",
        ("confirmar", "registrar"): "sí",
        ("confirmar", "cancelar"): "no",
        ("confirmar", "subagente_clasificador"): "corrección",
    }
    rutas = {
        ("pedir_datos", "subagente_clasificador"): [borde("pedir_datos", "arriba"), (110, 480), borde("subagente_clasificador", "izq")],
        ("confirmar", "subagente_clasificador"): [borde("confirmar", "der"), (480, 215), (480, 480), borde("subagente_clasificador", "der")],
        ("consolidar", "pedir_datos"): [borde("consolidar", "izq"), (110, 310), borde("pedir_datos", "abajo")],
        ("orquestador", "subagente_clasificador"): [borde("orquestador", "abajo"), (500, 540), (320, 540), borde("subagente_clasificador", "arriba")],
        ("orquestador", "consultar_tickets"): [borde("orquestador", "abajo"), (500, 540), (650, 540), borde("consultar_tickets", "arriba")],
        ("orquestador", "fuera_alcance"): [borde("orquestador", "der"), (870, 585), borde("fuera_alcance", "arriba")],
        ("confirmar", "registrar"): [borde("confirmar", "abajo"), (320, 165), (215, 165), borde("registrar", "arriba")],
        ("confirmar", "cancelar"): [borde("confirmar", "abajo"), (320, 165), (430, 165), borde("cancelar", "arriba")],
        ("registrar", "__end__"): [borde("registrar", "abajo"), (215, 60), (636, 60)],
        ("cancelar", "__end__"): [borde("cancelar", "abajo"), (430, 60), (636, 60)],
        ("subagente_consultor", "__end__"): [borde("subagente_consultor", "abajo"), borde("__end__", "arriba")],
        ("fuera_alcance", "__end__"): [borde("fuera_alcance", "der"), (985, 480), (985, 60), (664, 60)],
    }
    posiciones_etiqueta = {
        ("orquestador", "subagente_clasificador"): (390, 544),
        ("orquestador", "consultar_tickets"): (590, 544),
        ("orquestador", "fuera_alcance"): (760, 589),
        ("confirmar", "subagente_clasificador"): (480, 350),
        ("consolidar", "pedir_datos"): (180, 314),
        ("confirmar", "registrar"): (265, 169),
        ("confirmar", "cancelar"): (380, 169),
    }
    for arista in grafo.edges:
        clave = (arista.source, arista.target)
        puntos = rutas.get(clave) or [borde(arista.source, "abajo"), borde(arista.target, "arriba")]
        color = COMPUTO if arista.source in ("confirmar", "pedir_datos") else LINEA
        flecha(d, puntos, color, arista.conditional, etiquetas.get(clave), posiciones_etiqueta.get(clave))

    for nodo in grafo.nodes:
        x, y = pos[nodo]
        if nodo in ("__start__", "__end__"):
            d.add(Circle(x, y, 14, fillColor=NAVY, strokeColor=None))
            texto(d, x, y - 3, "START" if nodo == "__start__" else "END", 7, FB, colors.white)
            continue
        color, titulo, lineas = estilo[nodo]
        caja(d, x, y, *tam[nodo], titulo, lineas, color)

    leyenda = [(NAVY, "Orquestador (planifica)"), (IA, "Subagente LLM"), (COMPUTO, "HITL · interrupt()"),
               (RED, "Herramienta MCP"), (GENERAL, "Reglas deterministas")]
    for i, (c, t) in enumerate(leyenda):
        d.add(Rect(760, 300 - i * 18, 11, 11, fillColor=c, strokeColor=None))
        texto(d, 777, 302 - i * 18, t, 8, F, NAVY, "start")
    texto(d, 760, 318, "Leyenda", 9, FB, NAVY, "start")
    texto(d, 760, 196, "Frenos: MAX_ITERACIONES=2 · MAX_CORRECCIONES=4", 7.5, F, GRIS, "start")
    texto(d, 760, 184, "PRESUPUESTO_TOKENS=40 000 · recursion_limit=30", 7.5, F, GRIS, "start")
    texto(d, 760, 172, "Memoria: SqliteSaver, thread = tenant:alumno:chat", 7.5, F, GRIS, "start")
    guardar(d, "grafo_deep_agent")


# ------------------------------------------------------------------ 2. componentes
def diagrama_componentes():
    W, H = 1150, 700
    d = Drawing(W, H)
    d.add(Rect(0, 0, W, H, fillColor=colors.white, strokeColor=None))
    texto(d, 30, H - 30, "Vista de componentes · Asistente Académico UPAO (Iteración 2)", 15, FB, NAVY, "start")
    texto(d, 30, H - 46, "Vista lógica independiente del proveedor: los nombres bajo cada componente se leen como «realizado por».",
          8.5, F, GRIS, "start")
    frontera(d, 840, 545, 290, 105, "PROVEEDOR EXTERNO")
    componente(d, 985, 585, 230, 72, "Motor de razonamiento", "OpenAI API · gpt-4.1-mini", (), IA)
    frontera(d, 20, 40, 1110, 490, "SISTEMA ASISTENTE ACADÉMICO · MULTI-TENANT")

    componente(d, 140, 400, 200, 110, "Portal web", "Streamlit · :8501",
               ["vista Estudiante y Coordinación", "selector de organización"], RED)
    componente(d, 440, 400, 210, 110, "Servicio de conversación", "servicios/chat_service.py",
               ["persiste mensajes, vincula ticket", "atribuye costo por tenant"], COMPUTO)
    componente(d, 760, 400, 230, 120, "Orquestador Deep Agent", "LangGraph StateGraph",
               ["Orquestador + 3 subagentes:", "Clasificador · Validador · Consultor", "plan, memoria, interrupt(), frenos"], IA)
    componente(d, 140, 145, 200, 100, "Registro de operación", "tabla uso_tokens (+ LangSmith opc.)",
               ["tokens y costo por nodo", "y por tenant (FinOps)"], GOBIERNO)
    componente(d, 440, 145, 210, 100, "Memoria del agente", "SqliteSaver · checkpoints.db",
               ["estado del grafo por hilo", "thread = tenant:alumno:chat"], BASEDATOS)
    componente(d, 760, 145, 210, 110, "Servidor de herramientas", "FastMCP · mcp_server/servidor.py",
               ["10 tools; todas exigen tenant_id", "operaciones admin con token"], RED)
    componente(d, 1015, 145, 190, 110, "Almacén de datos", "SQLite · solicitudes.db",
               ["tenants, solicitudes,", "conversaciones, notificaciones,", "uso_tokens"], BASEDATOS)

    interfaz(d, 240, 400, 335, 400, "IConversación", "procesar_mensaje()")
    interfaz(d, 545, 400, 645, 400, "IAgente", "ejecutar_turno()")
    interfaz(d, 875, 430, 870, 549, "IModelo", "HTTPS :443", "izquierda")
    interfaz(d, 760, 340, 760, 200, "IHerramientas", "MCP · stdio", "derecha")
    interfaz(d, 865, 145, 920, 145, "ISQL", "tenant_id = ?")
    interfaz(d, 380, 345, 200, 195, "IUso", "registrar_uso()", "izquierda")
    interfaz(d, 680, 340, 520, 195, "ICheckpoint", "get_state / put", "derecha")

    texto(d, 30, 20, "Límites de confianza: el tenant se fija en la sesión del portal; el servidor MCP revalida tenant y token en cada llamada; "
          "el LLM nunca recibe ni decide el tenant.", 8, F, SEGURIDAD, "start")
    guardar(d, "componentes")


# ------------------------------------------------------------------ 3. despliegue local
def diagrama_local():
    W, H = 1150, 620
    d = Drawing(W, H)
    d.add(Rect(0, 0, W, H, fillColor=colors.white, strokeColor=None))
    texto(d, 30, H - 30, "Vista de despliegue · demostración en equipo local", 15, FB, NAVY, "start")
    texto(d, 30, H - 46, "Dónde corre cada pieza en la versión que se presenta en el video (sin nube propia).", 8.5, F, GRIS, "start")

    for i, (nombre, rol) in enumerate([("Estudiante", "navegador"), ("Coordinación", "revisor · navegador")]):
        y = 420 - i * 150
        d.add(Circle(70, y + 22, 13, fillColor=GENERAL, strokeColor=None))
        d.add(Rect(52, y - 14, 36, 22, rx=10, ry=10, fillColor=GENERAL, strokeColor=None))
        texto(d, 70, y - 30, nombre, 8.5, FB)
        texto(d, 70, y - 41, rol, 7.2, F, GRIS)
        flecha(d, [(100, y), (175, y)], LINEA, etiqueta="HTTP :8501", pos=(138, y + 5))

    frontera(d, 160, 40, 700, 530, "EQUIPO LOCAL · WINDOWS 11 · Python 3.12 + .venv")
    d.add(Rect(180, 250, 440, 285, rx=8, ry=8, fillColor=FONDO, strokeColor=COMPUTO, strokeWidth=1.4))
    texto(d, 195, 518, "Proceso Python · streamlit run frontend/app.py (:8501)", 9, FB, COMPUTO, "start")
    caja(d, 290, 465, 180, 52, "Portal Streamlit", ["frontend/app.py"], RED)
    caja(d, 500, 465, 180, 52, "chat_service", ["servicios/chat_service.py"], COMPUTO)
    caja(d, 400, 375, 380, 62, "Deep Agent · LangGraph", ["orquestador + Clasificador · Validador · Consultor",
                                                            "agentes/deep_agent.py"], IA)
    caja(d, 400, 290, 220, 44, "Cliente MCP (stdio)", ["servicios/mcp_client.py"], RED)
    flecha(d, [(380, 465), (410, 465)])
    flecha(d, [(500, 439), (500, 406)])
    flecha(d, [(400, 344), (400, 312)])

    caja(d, 745, 290, 190, 70, "Servidor MCP", ["subproceso FastMCP (stdio)", "valida tenant_id y token admin"], RED)
    flecha(d, [(510, 290), (650, 290)], etiqueta="MCP stdio", pos=(580, 295))

    icono_servicio(d, 280, 140, BASEDATOS, "DB", "solicitudes.db", "SQLite · datos por tenant_id")
    icono_servicio(d, 470, 140, BASEDATOS, "CK", "checkpoints.db", "SqliteSaver · memoria del grafo")
    icono_servicio(d, 660, 140, SEGURIDAD, "KEY", ".env", "OPENAI_API_KEY · ADMIN_DEMO_TOKEN")
    flecha(d, [(745, 255), (745, 215), (280, 215), (280, 180)], BASEDATOS, etiqueta="SQL", pos=(520, 219))
    flecha(d, [(240, 344), (240, 245), (470, 245), (470, 180)], BASEDATOS, True, "estado del grafo", (355, 249))

    frontera(d, 885, 250, 245, 320, "INTERNET · SERVICIOS EXTERNOS")
    icono_servicio(d, 1005, 470, IA, "AI", "OpenAI API", "gpt-4.1-mini · HTTPS :443")
    icono_servicio(d, 1005, 335, GOBIERNO, "LS", "LangSmith (opcional)", "trazas si LANGSMITH_TRACING")
    flecha(d, [(590, 385), (860, 385), (860, 480), (984, 480)], IA, etiqueta="HTTPS :443 · tokens", pos=(760, 389))

    texto(d, 30, 22, "Seguridad: secretos solo en .env (fuera de git) · tenant fijado en la sesión · el estudiante no puede cerrar ni "
          "aprobar tickets · costo registrado por tenant en uso_tokens.", 8, F, SEGURIDAD, "start")
    guardar(d, "arquitectura_local")


# ------------------------------------------------------------------ 4. propuesta AWS
def diagrama_aws():
    W, H = 1150, 640
    d = Drawing(W, H)
    d.add(Rect(0, 0, W, H, fillColor=colors.white, strokeColor=None))
    texto(d, 30, H - 30, "Vista de arquitectura · propuesta de producción en AWS (no desplegada)", 15, FB, NAVY, "start")
    texto(d, 30, H - 46, "Misma vista lógica con decisiones de proveedor explícitas (Sesión 12). La demo actual corre en local.",
          8.5, F, GRIS, "start")

    d.add(Circle(60, 452, 13, fillColor=GENERAL, strokeColor=None))
    d.add(Rect(42, 416, 36, 22, rx=10, ry=10, fillColor=GENERAL, strokeColor=None))
    texto(d, 60, 400, "Estudiante /", 8.5, FB)
    texto(d, 60, 389, "Coordinación", 8.5, FB)
    frontera(d, 110, 40, 1020, 545, "AWS CLOUD · UNA CUENTA POR ENTORNO")

    fila = 440
    servicios_fila = [
        (190, RED, "CF", "CloudFront + WAF", "CDN · TLS · filtrado"),
        (330, SEGURIDAD, "COG", "Amazon Cognito", "claim tenant_id"),
        (470, COMPUTO, "ECS", "ECS Fargate", "portal Streamlit"),
        (610, RED, "API", "API Gateway", "REST :443 · cuotas"),
    ]
    for x, c, s, n, det in servicios_fila:
        icono_servicio(d, x, fila, c, s, n, det)
    flecha(d, [(85, 452), (168, 455)])
    for (x1, *_), (x2, *_) in zip(servicios_fila, servicios_fila[1:]):
        flecha(d, [(x1 + 22, 455), (x2 - 22, 455)])

    d.add(Rect(680, 340, 300, 190, rx=8, ry=8, fillColor=FONDO, strokeColor=IA, strokeWidth=1.4))
    texto(d, 830, 512, "Bedrock AgentCore Runtime · contenedor ARM64 :8080", 8.5, FB, IA)
    caja(d, 830, 470, 160, 34, "Orquestador Deep Agent", (), NAVY, size=8.5)
    for i, nombre in enumerate(["Clasificador", "Validador", "Consultor"]):
        caja(d, 735 + i * 95, 405, 88, 34, nombre, (), IA, size=8)
        flecha(d, [(830, 453), (735 + i * 95, 422)])
    texto(d, 830, 360, "LangGraph tal cual: no se reescribe la lógica", 7.5, FI, GRIS)
    flecha(d, [(632, 455), (680, 455)])

    icono_servicio(d, 1060, 455, IA, "LLM", "Modelo", "Bedrock o OpenAI")
    flecha(d, [(980, 455), (1038, 455)])

    abajo = [
        (190, COMPUTO, "ECR", "Amazon ECR", "imágenes"),
        (320, RED, "GW", "AgentCore Gateway", "herramientas MCP"),
        (450, BASEDATOS, "AUR", "Aurora Serverless v2", "PostgreSQL · RLS tenant_id"),
        (590, BASEDATOS, "MEM", "AgentCore Memory", "checkpointer del grafo"),
        (730, SEGURIDAD, "SM", "Secrets Manager", "claves por entorno"),
        (870, GOBIERNO, "CW", "Amazon CloudWatch", "log group por tenant"),
        (1010, ALMACEN, "S3", "Amazon S3", "adjuntos y respaldos"),
    ]
    d.add(Line(830, 340, 830, 270, strokeColor=LINEA, strokeWidth=1.2))
    d.add(Line(190, 270, 1010, 270, strokeColor=LINEA, strokeWidth=1.2))
    for x, c, s, n, det in abajo:
        flecha(d, [(x, 270), (x, 220)])
        icono_servicio(d, x, 180, c, s, n, det)

    d.add(Rect(130, 58, 980, 64, rx=6, ry=6, fillColor=colors.HexColor("#FCEFEE"), strokeColor=None))
    texto(d, 145, 104, "Aislamiento multi-tenant en infraestructura (\"si depende del prompt, no hay aislamiento\"):", 8.5, FB, SEGURIDAD, "start")
    texto(d, 145, 90, "Cognito emite el claim tenant_id · AgentCore asume un rol IAM por sesión con condición sobre la etiqueta del tenant ·", 8, F, NAVY, "start")
    texto(d, 145, 77, "Aurora aplica row-level security sobre tenant_id · CloudWatch separa un log group por tenant para atribuir la factura.", 8, F, NAVY, "start")
    texto(d, 145, 64, "Estimación de costo de esta propuesta: ver docs/costos/TCO_ROI_VAN.xlsx (hoja \"Escenario AWS\").", 8, FI, GRIS, "start")
    guardar(d, "arquitectura_aws")


if __name__ == "__main__":
    diagrama_grafo()
    diagrama_componentes()
    diagrama_local()
    diagrama_aws()
    from agentes.deep_agent import exportar_mermaid
    (SALIDA / "grafo_deep_agent.mmd").write_text(exportar_mermaid(), encoding="utf-8")
    print("generado", SALIDA / "grafo_deep_agent.mmd")
