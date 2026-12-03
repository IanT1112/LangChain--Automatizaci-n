"""Genera los BPMN AS-IS y TO-BE en draw.io (.drawio, editable) y PNG.

    .\\.venv\\Scripts\\python.exe -m scripts.generar_bpmn

Salida en docs/bpmn/. El .drawio se abre en https://app.diagrams.net
(Archivo → Abrir) o en draw.io Desktop; desde ahí se puede editar y exportar.
"""
import html
import math
from pathlib import Path

import pypdfium2
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "bpmn"

pdfmetrics.registerFont(TTFont("F", "C:/Windows/Fonts/arial.ttf"))
pdfmetrics.registerFont(TTFont("FB", "C:/Windows/Fonts/arialbd.ttf"))
pdfmetrics.registerFont(TTFont("FI", "C:/Windows/Fonts/ariali.ttf"))

POOL_X, POOL_HEAD, LANE_HEAD = 20, 34, 34
CONT_X = POOL_X + POOL_HEAD + LANE_HEAD + 20
COL_W, ROW_H = 158, 92
TAM = {"task": (128, 62), "gateway": (50, 50), "start": (38, 38), "end": (38, 38), "store": (70, 56), "note": (178, 46)}
TINTA = "#1F2937"


# ------------------------------------------------------------------ modelo
class Diagrama:
    def __init__(self, titulo, pool, lanes, columnas):
        self.titulo, self.pool, self.columnas = titulo, pool, columnas
        self.lanes = lanes  # [(id, nombre, filas, color)]
        self.nodos, self.aristas = {}, []
        y = 70
        self.lane_y = {}
        for lid, _, filas, _ in lanes:
            alto = filas * ROW_H + 30
            self.lane_y[lid] = (y, alto)
            y += alto
        self.alto_pool = y - 70
        self.ancho = CONT_X + columnas * COL_W + 20

    def nodo(self, nid, tipo, lane, col, fila, texto):
        top, alto = self.lane_y[lane]
        filas = next(f for l, _, f, _ in self.lanes if l == lane)
        cx = CONT_X + col * COL_W + COL_W / 2
        cy = top + 15 + ROW_H / 2 + fila * ROW_H if filas > 1 else top + alto / 2
        w, h = TAM[tipo]
        self.nodos[nid] = {"tipo": tipo, "cx": cx, "cy": cy, "w": w, "h": h, "texto": texto}

    def arista(self, a, b, texto="", ruta=None, tipo="seq"):
        self.aristas.append({"a": a, "b": b, "texto": texto, "ruta": ruta, "tipo": tipo})

    # -- geometría
    def lado(self, nid, lado):
        n = self.nodos[nid]
        return {"r": (n["cx"] + n["w"] / 2, n["cy"]), "l": (n["cx"] - n["w"] / 2, n["cy"]),
                "t": (n["cx"], n["cy"] - n["h"] / 2), "b": (n["cx"], n["cy"] + n["h"] / 2)}[lado]

    def trazar(self, e):
        a, b = self.nodos[e["a"]], self.nodos[e["b"]]
        if e["ruta"]:  # ruta manual: (lado_salida, [puntos intermedios], lado_entrada)
            sal, medio, ent = e["ruta"]
            return sal, ent, [self.lado(e["a"], sal), *medio, self.lado(e["b"], ent)]
        ax, ay, bx, by = a["cx"], a["cy"], b["cx"], b["cy"]
        if abs(ay - by) < 1:
            sal, ent = ("r", "l") if bx > ax else ("l", "r")
            return sal, ent, [self.lado(e["a"], sal), self.lado(e["b"], ent)]
        if abs(ax - bx) < 1:
            sal, ent = ("b", "t") if by > ay else ("t", "b")
            return sal, ent, [self.lado(e["a"], sal), self.lado(e["b"], ent)]
        if a["tipo"] == "gateway":
            sal = "b" if by > ay else "t"
            p0 = self.lado(e["a"], sal)
            return sal, "l", [p0, (p0[0], by), self.lado(e["b"], "l")]
        p0, p3 = self.lado(e["a"], "r"), self.lado(e["b"], "l")
        mx = (p0[0] + p3[0]) / 2
        return "r", "l", [p0, (mx, p0[1]), (mx, p3[1]), p3]


# ------------------------------------------------------------------ PNG
def envolver(texto, ancho, size, fuente="F"):
    lineas, actual = [], ""
    for parte in texto.split("\n"):
        actual = ""
        for palabra in parte.split():
            prueba = (actual + " " + palabra).strip()
            if pdfmetrics.stringWidth(prueba, fuente, size) <= ancho:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def texto_centrado(d, cx, cy, texto, ancho, size=8.2, fuente="F", color=TINTA):
    lineas = envolver(texto, ancho, size, fuente)
    alto = len(lineas) * (size + 1.6)
    y = cy + alto / 2 - size
    for linea in lineas:
        d.add(String(cx, y, linea, fontName=fuente, fontSize=size, fillColor=colors.HexColor(color), textAnchor="middle"))
        y -= size + 1.6


def png(dg: Diagrama, nombre):
    H = 70 + dg.alto_pool + 40
    d = Drawing(dg.ancho, H)
    Y = lambda y: H - y  # noqa: E731  (coordenadas de arriba hacia abajo)
    d.add(Rect(0, 0, dg.ancho, H, fillColor=colors.white, strokeColor=None))
    d.add(String(POOL_X, Y(36), dg.titulo, fontName="FB", fontSize=15, fillColor=colors.HexColor("#0B2E4F")))
    # pool y carriles
    d.add(Rect(POOL_X, Y(70 + dg.alto_pool), dg.ancho - POOL_X - 10, dg.alto_pool, fillColor=None,
               strokeColor=colors.HexColor(TINTA), strokeWidth=1.2))
    d.add(Rect(POOL_X, Y(70 + dg.alto_pool), POOL_HEAD, dg.alto_pool, fillColor=colors.HexColor("#E5E7EB"),
               strokeColor=colors.HexColor(TINTA), strokeWidth=1.2))
    _vertical(d, POOL_X + POOL_HEAD / 2, Y(70 + dg.alto_pool / 2), dg.pool, 9.5, "FB")
    for lid, nombre_lane, _, color in dg.lanes:
        top, alto = dg.lane_y[lid]
        d.add(Rect(POOL_X + POOL_HEAD, Y(top + alto), dg.ancho - POOL_X - POOL_HEAD - 10, alto,
                   fillColor=colors.HexColor(color), strokeColor=colors.HexColor(TINTA), strokeWidth=0.8))
        d.add(Rect(POOL_X + POOL_HEAD, Y(top + alto), LANE_HEAD, alto, fillColor=colors.HexColor("#F3F4F6"),
                   strokeColor=colors.HexColor(TINTA), strokeWidth=0.8))
        _vertical(d, POOL_X + POOL_HEAD + LANE_HEAD / 2, Y(top + alto / 2), nombre_lane, 8.5, "FB")
    # aristas
    for e in dg.aristas:
        _, _, pts = dg.trazar(e)
        punteada = e["tipo"] == "assoc"
        col = colors.HexColor("#6B7280" if punteada else TINTA)
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d.add(Line(x1, Y(y1), x2, Y(y2), strokeColor=col, strokeWidth=0.9 if punteada else 1.2,
                       strokeDashArray=[3, 3] if punteada else None))
        if not punteada:
            (x1, y1), (x2, y2) = pts[-2], pts[-1]
            ang = math.atan2(Y(y2) - Y(y1), x2 - x1)
            d.add(Polygon([x2, Y(y2), x2 - 8 * math.cos(ang - .4), Y(y2) - 8 * math.sin(ang - .4),
                           x2 - 8 * math.cos(ang + .4), Y(y2) - 8 * math.sin(ang + .4)], fillColor=col, strokeColor=col))
        if e["texto"]:
            (x1, y1), (x2, y2) = pts[0], pts[1]
            tx, ty = (x1 + x2) / 2, (y1 + y2) / 2
            ancho = pdfmetrics.stringWidth(e["texto"], "FB", 7.6) + 6
            d.add(Rect(tx - ancho / 2, Y(ty) - 3, ancho, 11, fillColor=colors.white, strokeColor=None))
            d.add(String(tx, Y(ty), e["texto"], fontName="FB", fontSize=7.6, fillColor=colors.HexColor("#1D4ED8"), textAnchor="middle"))
    # nodos
    for n in dg.nodos.values():
        cx, cy, w, h = n["cx"], n["cy"], n["w"], n["h"]
        if n["tipo"] == "task":
            d.add(Rect(cx - w / 2, Y(cy + h / 2), w, h, rx=9, ry=9, fillColor=colors.white,
                       strokeColor=colors.HexColor(TINTA), strokeWidth=1.3))
            texto_centrado(d, cx, Y(cy), n["texto"], w - 12)
        elif n["tipo"] == "gateway":
            d.add(Polygon([cx, Y(cy - h / 2), cx + w / 2, Y(cy), cx, Y(cy + h / 2), cx - w / 2, Y(cy)],
                          fillColor=colors.HexColor("#FEF9C3"), strokeColor=colors.HexColor(TINTA), strokeWidth=1.3))
            d.add(String(cx, Y(cy) - 6, "×", fontName="FB", fontSize=20, fillColor=colors.HexColor(TINTA), textAnchor="middle"))
            texto_centrado(d, cx, Y(cy - h / 2 - 16), n["texto"], 150, 7.6, "FB")
        elif n["tipo"] in ("start", "end"):
            ancho_borde = 1.4 if n["tipo"] == "start" else 3.6
            relleno = "#DCFCE7" if n["tipo"] == "start" else "#FEE2E2"
            d.add(Circle(cx, Y(cy), w / 2, fillColor=colors.HexColor(relleno), strokeColor=colors.HexColor(TINTA), strokeWidth=ancho_borde))
            texto_centrado(d, cx, Y(cy + h / 2 + 15), n["texto"], 120, 7.6)
        elif n["tipo"] == "store":
            _almacen(d, cx, Y(cy), w, h)
            texto_centrado(d, cx, Y(cy + h / 2 + 15), n["texto"], 140, 7.4, "FI")
        elif n["tipo"] == "note":
            d.add(Line(cx - w / 2, Y(cy - h / 2), cx - w / 2, Y(cy + h / 2), strokeColor=colors.HexColor("#6B7280"), strokeWidth=1.2))
            d.add(Line(cx - w / 2, Y(cy - h / 2), cx - w / 2 + 10, Y(cy - h / 2), strokeColor=colors.HexColor("#6B7280"), strokeWidth=1.2))
            d.add(Line(cx - w / 2, Y(cy + h / 2), cx - w / 2 + 10, Y(cy + h / 2), strokeColor=colors.HexColor("#6B7280"), strokeWidth=1.2))
            lineas = envolver(n["texto"], w - 10, 7.4, "FI")
            y = Y(cy) + len(lineas) * 9 / 2 - 7
            for linea in lineas:
                d.add(String(cx - w / 2 + 6, y, linea, fontName="FI", fontSize=7.4, fillColor=colors.HexColor("#374151")))
                y -= 9
    SALIDA.mkdir(parents=True, exist_ok=True)
    pdf = SALIDA / f"{nombre}.pdf"
    renderPDF.drawToFile(d, str(pdf))
    pypdfium2.PdfDocument(str(pdf))[0].render(scale=2.2).to_pil().save(SALIDA / f"{nombre}.png")
    pdf.unlink()
    print("generado", SALIDA / f"{nombre}.png")


def _vertical(d, x, y, texto, size, fuente):
    from reportlab.graphics.shapes import Group
    g = Group(String(0, 0, texto, fontName=fuente, fontSize=size, fillColor=colors.HexColor(TINTA), textAnchor="middle"))
    g.transform = (0, 1, -1, 0, x + size / 3, y)
    d.add(g)


def _almacen(d, cx, cy, w, h):
    from reportlab.graphics.shapes import Ellipse
    d.add(Rect(cx - w / 2, cy - h / 2 + 6, w, h - 12, fillColor=colors.HexColor("#F3F4F6"), strokeColor=None))
    d.add(Ellipse(cx, cy - h / 2 + 6, w / 2, 6, fillColor=colors.HexColor("#F3F4F6"), strokeColor=colors.HexColor(TINTA)))
    d.add(Line(cx - w / 2, cy - h / 2 + 6, cx - w / 2, cy + h / 2 - 6, strokeColor=colors.HexColor(TINTA)))
    d.add(Line(cx + w / 2, cy - h / 2 + 6, cx + w / 2, cy + h / 2 - 6, strokeColor=colors.HexColor(TINTA)))
    d.add(Ellipse(cx, cy + h / 2 - 6, w / 2, 6, fillColor=colors.HexColor("#F3F4F6"), strokeColor=colors.HexColor(TINTA)))


# ------------------------------------------------------------------ draw.io
ESTILOS = {
    "task": "rounded=1;whiteSpace=wrap;html=1;arcSize=14;fontSize=11;strokeWidth=1.5;",
    "gateway": "shape=mxgraph.bpmn.gateway2;html=1;verticalLabelPosition=top;labelBackgroundColor=none;verticalAlign=bottom;"
               "align=center;perimeter=rhombusPerimeter;outlineConnect=0;outline=none;symbol=none;gwType=exclusive;"
               "fillColor=#FEF9C3;fontSize=10;fontStyle=1;",
    "start": "shape=mxgraph.bpmn.event;html=1;verticalLabelPosition=bottom;labelBackgroundColor=none;verticalAlign=top;"
             "align=center;perimeter=ellipsePerimeter;outlineConnect=0;aspect=fixed;outline=standard;symbol=general;"
             "fillColor=#DCFCE7;fontSize=10;",
    "end": "shape=mxgraph.bpmn.event;html=1;verticalLabelPosition=bottom;labelBackgroundColor=none;verticalAlign=top;"
           "align=center;perimeter=ellipsePerimeter;outlineConnect=0;aspect=fixed;outline=end;symbol=terminate2;"
           "fillColor=#FEE2E2;fontSize=10;",
    "store": "shape=datastore;whiteSpace=wrap;html=1;verticalLabelPosition=bottom;verticalAlign=top;fontSize=10;fontStyle=2;",
    "note": "html=1;shape=mxgraph.flowchart.annotation_1;align=left;pointerEvents=1;whiteSpace=wrap;fontSize=10;fontStyle=2;spacingLeft=6;",
}
LADO_XY = {"r": (1, 0.5), "l": (0, 0.5), "t": (0.5, 0), "b": (0.5, 1)}


def drawio(dg: Diagrama, nombre):
    celdas = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    esc = lambda s: html.escape(s.replace("\n", " "), quote=True)  # noqa: E731
    celdas.append(f'<mxCell id="pool" value="{esc(dg.pool)}" style="swimlane;html=1;childLayout=stackLayout;'
                  f'resizeParent=1;resizeParentMax=0;horizontal=0;startSize={POOL_HEAD};horizontalStack=0;fontStyle=1;" '
                  f'vertex="1" parent="1"><mxGeometry x="{POOL_X}" y="70" width="{dg.ancho - POOL_X - 10}" '
                  f'height="{dg.alto_pool}" as="geometry"/></mxCell>')
    for lid, nombre_lane, _, color in dg.lanes:
        top, alto = dg.lane_y[lid]
        celdas.append(f'<mxCell id="lane_{lid}" value="{esc(nombre_lane)}" style="swimlane;html=1;startSize={LANE_HEAD};'
                      f'horizontal=0;fillColor={color};swimlaneFillColor={color};fontStyle=1;" vertex="1" parent="pool">'
                      f'<mxGeometry x="{POOL_HEAD}" y="{top - 70}" width="{dg.ancho - POOL_X - 10 - POOL_HEAD}" '
                      f'height="{alto}" as="geometry"/></mxCell>')
    celdas.append(f'<mxCell id="titulo" value="{esc(dg.titulo)}" style="text;html=1;fontSize=18;fontStyle=1;'
                  f'fontColor=#0B2E4F;align=left;" vertex="1" parent="1"><mxGeometry x="{POOL_X}" y="16" width="1200" '
                  f'height="34" as="geometry"/></mxCell>')
    for nid, n in dg.nodos.items():
        celdas.append(f'<mxCell id="{nid}" value="{esc(n["texto"])}" style="{ESTILOS[n["tipo"]]}" vertex="1" parent="1">'
                      f'<mxGeometry x="{n["cx"] - n["w"] / 2:.0f}" y="{n["cy"] - n["h"] / 2:.0f}" width="{n["w"]}" '
                      f'height="{n["h"]}" as="geometry"/></mxCell>')
    for i, e in enumerate(dg.aristas):
        sal, ent, pts = dg.trazar(e)
        (ex, ey), (nx, ny) = LADO_XY[sal], LADO_XY[ent]
        if e["tipo"] == "assoc":
            estilo = "edgeStyle=none;html=1;dashed=1;endArrow=none;strokeColor=#6B7280;"
        else:
            estilo = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;fontSize=10;fontStyle=1;"
                      f"fontColor=#1D4ED8;exitX={ex};exitY={ey};exitDx=0;exitDy=0;entryX={nx};entryY={ny};entryDx=0;entryDy=0;")
        puntos = "".join(f'<mxPoint x="{x:.0f}" y="{y:.0f}"/>' for x, y in pts[1:-1])
        celdas.append(f'<mxCell id="e{i}" value="{esc(e["texto"])}" style="{estilo}" edge="1" parent="1" '
                      f'source="{e["a"]}" target="{e["b"]}"><mxGeometry relative="1" as="geometry">'
                      f'{"<Array as=" + chr(34) + "points" + chr(34) + ">" + puntos + "</Array>" if puntos else ""}'
                      f'</mxGeometry></mxCell>')
    xml = (f'<mxfile host="app.diagrams.net"><diagram name="{esc(nombre)}" id="{nombre}"><mxGraphModel dx="1400" dy="800" '
           f'grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="0" pageScale="1" '
           f'math="0" shadow="0"><root>{"".join(celdas)}</root></mxGraphModel></diagram></mxfile>')
    (SALIDA / f"{nombre}.drawio").write_text(xml, encoding="utf-8")
    print("generado", SALIDA / f"{nombre}.drawio")


# ------------------------------------------------------------------ AS-IS
def as_is():
    dg = Diagrama("BPMN AS-IS · Atender solicitudes y reclamos académicos (proceso actual)",
                  "Escuela de Ingeniería de Sistemas e IA · UPAO",
                  [("E", "Estudiante", 1, "#EFF6FF"), ("S", "Secretaría académica", 2, "#FFFFFF"),
                   ("C", "Coordinación académica", 1, "#F5F3FF")], 11)
    dg.nodo("ini", "start", "E", 0, 0, "Necesita realizar un trámite")
    dg.nodo("t1", "task", "E", 1, 0, "Enviar solicitud por correo o en ventanilla")
    dg.nodo("t2", "task", "S", 2, 0, "Leer la solicitud")
    dg.nodo("t3", "task", "S", 3, 0, "Identificar el tipo de trámite")
    dg.nodo("g1", "gateway", "S", 4, 0, "¿Datos completos?")
    dg.nodo("t4", "task", "S", 5, 0, "Solicitar datos faltantes por correo")
    dg.nodo("t5", "task", "E", 5, 0, "Enviar los datos solicitados")
    dg.nodo("t6", "task", "S", 6, 1, "Registrar el caso en la hoja de control")
    dg.nodo("ds", "store", "S", 6, 0, "Hoja de control (Excel)")
    dg.nodo("g2", "gateway", "S", 7, 1, "¿Requiere decisión de coordinación?")
    dg.nodo("t7", "task", "C", 7, 0, "Evaluar y decidir el caso")
    dg.nodo("t8", "task", "C", 8, 0, "Comunicar la decisión a secretaría")
    dg.nodo("t9", "task", "S", 9, 1, "Responder al estudiante")
    dg.nodo("fin", "end", "E", 10, 0, "Respuesta recibida")
    dg.nodo("n1", "note", "E", 7, 0, "Idas y vueltas por datos faltantes: 2 o 3 correos por caso")
    dg.nodo("n2", "note", "S", 8, 0, "Registro manual, sin código de seguimiento; el estudiante pregunta varias veces por el estado")

    dg.arista("ini", "t1")
    dg.arista("t1", "t2")
    dg.arista("t2", "t3")
    dg.arista("t3", "g1")
    dg.arista("g1", "t4", "No")
    dg.arista("t4", "t5")
    top_e = dg.nodos["t5"]["cy"]
    dg.arista("t5", "t2", ruta=("l", [(dg.nodos["t2"]["cx"], top_e)], "t"))
    ruta_si = [(dg.nodos["g1"]["cx"], dg.nodos["t6"]["cy"])]
    dg.arista("g1", "t6", "Sí", ruta=("b", ruta_si, "l"))
    dg.arista("t6", "g2")
    dg.arista("g2", "t7", "Sí")
    dg.arista("t7", "t8")
    dg.arista("g2", "t9", "No")
    dg.arista("t8", "t9", ruta=("b", [(dg.nodos["t8"]["cx"], dg.nodos["t9"]["cy"] - 0)], "l")) if False else \
        dg.arista("t8", "t9", ruta=("r", [(dg.nodos["t9"]["cx"], dg.nodos["t8"]["cy"])], "b"))
    dg.arista("t9", "fin")
    dg.arista("ds", "t6", tipo="assoc", ruta=("b", [], "t"))
    dg.arista("n1", "t5", tipo="assoc", ruta=("l", [], "r"))
    dg.arista("n2", "ds", tipo="assoc", ruta=("l", [], "r"))
    return dg


# ------------------------------------------------------------------ TO-BE
def to_be():
    dg = Diagrama("BPMN TO-BE · Atender solicitudes y reclamos académicos con el Deep Agent",
                  "Asistente Académico UPAO (multi-tenant)",
                  [("E", "Estudiante", 2, "#EFF6FF"), ("A", "Sistema (Automatizado) · Deep Agent", 3, "#ECFDF5"),
                   ("C", "Coordinación académica (revisor)", 2, "#F5F3FF")], 16)
    dg.nodo("ini", "start", "E", 0, 1, "Necesita un trámite o una consulta")
    dg.nodo("t1", "task", "E", 1, 1, "Escribir la solicitud en el chat")
    dg.nodo("t2", "task", "A", 2, 0, "Orquestador: identificar intención y escribir el plan")
    dg.nodo("g1", "gateway", "A", 3, 0, "¿Intención?")
    dg.nodo("t3", "task", "A", 4, 0, "Subagente Clasificador: tipo, prioridad y confianza")
    dg.nodo("t4", "task", "A", 5, 0, "Subagente Validador: datos mínimos")
    dg.nodo("t5", "task", "A", 6, 0, "Consolidar con reglas del tenant (umbral, frenos)")
    dg.nodo("g2", "gateway", "A", 7, 0, "¿Faltan datos? (máx. 2 rondas)")
    dg.nodo("t6", "task", "E", 7, 1, "Completar los datos (interrupt)")
    dg.nodo("t7", "task", "E", 8, 1, "Revisar el resumen y confirmar (interrupt)")
    dg.nodo("g3", "gateway", "E", 9, 1, "¿Confirma?")
    dg.nodo("fin_c", "end", "E", 10, 0, "Solicitud cancelada")
    dg.nodo("g4", "gateway", "A", 10, 0, "¿Requiere revisión humana?")
    dg.nodo("t8", "task", "A", 11, 0, "Registrar ticket (MCP)")
    dg.nodo("t9", "task", "A", 11, 1, "Registrar en revisión (MCP)")
    dg.nodo("t10", "task", "C", 12, 0, "Revisar el caso en el panel del revisor")
    dg.nodo("g5", "gateway", "C", 13, 0, "¿Aprueba?")
    dg.nodo("t11", "task", "C", 14, 0, "Aprobar y registrar")
    dg.nodo("t12", "task", "C", 14, 1, "Rechazar y cerrar")
    dg.nodo("t13", "task", "A", 15, 0, "Notificar al estudiante")
    dg.nodo("fin", "end", "E", 15, 1, "Ticket con código recibido")
    dg.nodo("t14", "task", "A", 4, 1, "Consultar tickets propios (MCP, filtrado por tenant)")
    dg.nodo("t15", "task", "A", 5, 1, "Subagente Consultor: responder con datos reales")
    dg.nodo("fin_q", "end", "A", 6, 1, "Estado informado")
    dg.nodo("t16", "task", "A", 4, 2, "Informar el alcance del asistente")
    dg.nodo("fin_f", "end", "A", 5, 2, "Orientación entregada")
    dg.nodo("ds", "store", "A", 11, 2, "Base de datos SQLite (tenant_id)")
    dg.nodo("n1", "note", "E", 3, 0, "El tenant lo fija la sesión, no el modelo")
    dg.nodo("n2", "note", "A", 8, 2, "Freno: tras 2 rondas sin datos, el caso va a revisión humana")
    dg.nodo("n3", "note", "C", 12, 1, "Operación protegida con token, validado en el servidor MCP")

    dg.arista("ini", "t1")
    dg.arista("t1", "t2")
    dg.arista("t2", "g1")
    dg.arista("g1", "t3", "trámite")
    dg.arista("g1", "t14", "consulta_estado")
    dg.arista("g1", "t16", "fuera_alcance")
    dg.arista("t14", "t15")
    dg.arista("t15", "fin_q")
    dg.arista("t16", "fin_f")
    dg.arista("t3", "t4")
    dg.arista("t4", "t5")
    dg.arista("t5", "g2")
    dg.arista("g2", "t6", "Sí")
    dg.arista("t6", "t3", ruta=("l", [(dg.nodos["t3"]["cx"], dg.nodos["t6"]["cy"])], "t"))
    dg.arista("g2", "t7", "No", ruta=("r", [(dg.nodos["t7"]["cx"], dg.nodos["g2"]["cy"])], "b"))
    dg.arista("t7", "g3")
    dg.arista("g3", "fin_c", "No", ruta=("t", [(dg.nodos["g3"]["cx"], dg.nodos["fin_c"]["cy"])], "l"))
    dg.arista("g3", "g4", "Sí", ruta=("r", [(dg.nodos["g4"]["cx"], dg.nodos["g3"]["cy"])], "t"))
    dg.arista("g4", "t8", "No")
    dg.arista("g4", "t9", "Sí")
    dg.arista("t9", "t10", ruta=("r", [(dg.nodos["t9"]["cx"] + 79, dg.nodos["t9"]["cy"]),
                                       (dg.nodos["t9"]["cx"] + 79, dg.nodos["t10"]["cy"])], "l"))
    dg.arista("t10", "g5")
    dg.arista("g5", "t11", "Sí")
    dg.arista("g5", "t12", "No")
    dg.arista("t11", "t13", ruta=("r", [(dg.nodos["t13"]["cx"], dg.nodos["t11"]["cy"])], "b"))
    dg.arista("t12", "t13", ruta=("r", [(dg.nodos["t13"]["cx"], dg.nodos["t12"]["cy"])], "b"))
    dg.arista("t8", "t13")
    dg.arista("t13", "fin")
    dg.arista("ds", "t9", tipo="assoc", ruta=("t", [], "b"))
    dg.arista("n1", "t1", tipo="assoc", ruta=("l", [], "r"))
    return dg


if __name__ == "__main__":
    for nombre, constructor in (("bpmn_as_is", as_is), ("bpmn_to_be", to_be)):
        dg = constructor()
        png(dg, nombre)
        drawio(dg, nombre)
