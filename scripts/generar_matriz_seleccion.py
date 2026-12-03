"""Matriz de selección del proceso candidato (actividad A2) en Excel y PNG.

    .\\.venv\\Scripts\\python.exe -m scripts.generar_matriz_seleccion

Puntajes 1 a 3 por criterio (evaluación del equipo; ajústelos si su
evaluación difiere y vuelva a ejecutar).
"""
from pathlib import Path

import pypdfium2
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "evidencias"

CRITERIOS = ["C1 · Volumen suficiente", "C2 · Reglas estables", "C3 · Datos accesibles",
             "C4 · Acceso a la organización", "C5 · Impacto reconocido"]
CANDIDATOS = [
    ("Atender solicitudes y reclamos académicos", "Secretaría académica", (3, 3, 2, 3, 3), "Elegido"),
    ("Gestionar reservas de aulas y laboratorios", "Secretaría / Logística", (2, 3, 3, 2, 2), "Reserva"),
    ("Programar horarios y cambios de sección", "Coordinación académica", (2, 2, 2, 2, 3), "Reserva"),
    ("Emitir constancias y certificados", "Registro académico", (3, 3, 2, 1, 2), "Reserva"),
    ("Gestionar prácticas preprofesionales", "Coordinación de prácticas", (1, 2, 1, 2, 2), "Descartado"),
    ("Atender consultas de admisión", "Oficina de admisión", (3, 2, 2, 1, 2), "Descartado"),
]
ELEGIDO = [
    ("Nombre del proceso (en infinitivo)", "Atender las solicitudes y reclamos académicos de los estudiantes"),
    ("Disparador que lo inicia", "Un estudiante presenta una solicitud, un reclamo o una consulta de estado."),
    ("Resultado verificable con que termina", "Solicitud registrada con código de seguimiento y estado, o derivada a revisión humana."),
    ("Qué queda FUERA del alcance", "Resolver el fondo del trámite (aprobar, emitir documentos, cambiar notas), "
                                    "autenticación institucional, integración con el sistema académico y envío real de correos."),
    ("Argumentación de la elección", "Mayor puntaje (14). Es recurrente, consume tiempo del personal en tareas repetitivas "
                                     "(leer, clasificar, pedir datos, responder consultas de estado), tiene reglas claras y "
                                     "permite medir tiempos, reprocesos y costos."),
]


def recomendacion(total: int) -> str:
    return "Recomendado" if total >= 13 else ("Aceptable" if total >= 11 else "No recomendado")


def excel():
    wb = Workbook()
    ws = wb.active
    ws.title = "Selección del proceso"
    azul, amarillo = PatternFill("solid", fgColor="1F3864"), PatternFill("solid", fgColor="FFFF00")
    borde = Border(*(Side(style="thin", color="BFBFBF"),) * 4)
    ws["A1"] = "SELECCIÓN DEL PROCESO CANDIDATO"
    ws["A1"].font = Font(bold=True, size=13, color="1F3864")
    ws["A2"] = "Actividad A2. Evalúe entre tres y cinco procesos candidatos con los cinco criterios (1 = bajo, 3 = alto)."
    encabezado = ["N.º", "Proceso candidato", "Área / responsable", *CRITERIOS, "Puntaje", "Recomendación", "Decisión del equipo"]
    for c, texto in enumerate(encabezado, start=1):
        celda = ws.cell(row=4, column=c, value=texto)
        celda.font, celda.fill = Font(bold=True, color="FFFFFF"), azul
        celda.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
        celda.border = borde
    for i, (proceso, area, notas, decision) in enumerate(CANDIDATOS, start=5):
        valores = [i - 4, proceso, area, *notas, f"=SUM(D{i}:H{i})",
                   f'=IF(I{i}>=13,"Recomendado",IF(I{i}>=11,"Aceptable","No recomendado"))', decision]
        for c, v in enumerate(valores, start=1):
            celda = ws.cell(row=i, column=c, value=v)
            celda.border = borde
            celda.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if c in (2, 3) else "center")
            if 2 <= c <= 8:
                celda.fill = amarillo
        ws.cell(row=i, column=9).font = Font(bold=True)
    fila = 13
    ws.cell(row=fila - 1, column=1, value="PROCESO ELEGIDO").font = Font(bold=True, size=12, color="1F3864")
    for etiqueta, texto in ELEGIDO:
        ws.cell(row=fila, column=1, value=etiqueta).font = Font(bold=True)
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=2)
        celda = ws.cell(row=fila, column=3, value=texto)
        ws.merge_cells(start_row=fila, start_column=3, end_row=fila, end_column=11)
        celda.fill, celda.alignment = amarillo, Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[fila].height = 32
        fila += 1
    for col, ancho in zip("ABCDEFGHIJK", (5, 38, 24, 11, 11, 11, 13, 11, 9, 15, 16)):
        ws.column_dimensions[col].width = ancho
    ws.row_dimensions[4].height = 42
    ruta = SALIDA / "matriz_seleccion_proceso.xlsx"
    wb.save(ruta)
    print("generado", ruta)


def imagen():
    pdfmetrics.registerFont(TTFont("A", "C:/Windows/Fonts/arial.ttf"))
    pdfmetrics.registerFont(TTFont("AB", "C:/Windows/Fonts/arialbd.ttf"))
    celda = ParagraphStyle("c", fontName="A", fontSize=7.6, leading=9.4)
    cab = ParagraphStyle("h", parent=celda, fontName="AB", fontSize=7.2, leading=8.8, textColor=colors.white, alignment=1)
    titulo = ParagraphStyle("t", fontName="AB", fontSize=12, textColor=colors.HexColor("#1F3864"), leading=15)
    nota = ParagraphStyle("n", fontName="A", fontSize=7.5, textColor=colors.HexColor("#595959"))
    amarillo, azul = colors.HexColor("#FFFF00"), colors.HexColor("#1F3864")

    criterios_img = ["C1<br/>Volumen<br/>suficiente", "C2<br/>Reglas<br/>estables", "C3<br/>Datos<br/>accesibles",
                     "C4<br/>Acceso a la<br/>organización", "C5<br/>Impacto<br/>reconocido"]
    filas = [[Paragraph(t, cab) for t in ["N.º", "Proceso candidato", "Área / responsable", *criterios_img,
                                           "Puntaje", "Recomendación", "Decisión del equipo"]]]
    for i, (proceso, area, notas, decision) in enumerate(CANDIDATOS, start=1):
        total = sum(notas)
        filas.append([str(i), Paragraph(proceso, celda), Paragraph(area, celda), *map(str, notas),
                      Paragraph(f"<b>{total}</b>", celda), recomendacion(total), decision])
    tabla = Table(filas, colWidths=[0.9 * cm, 5.0 * cm, 3.1 * cm] + [2.05 * cm] * 5 + [1.4 * cm, 2.5 * cm, 2.4 * cm], repeatRows=1)
    estilo = [("BACKGROUND", (0, 0), (-1, 0), azul), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BFBFBF")),
              ("BACKGROUND", (1, 1), (7, -1), amarillo), ("FONTNAME", (0, 1), (-1, -1), "A"),
              ("FONTSIZE", (0, 1), (-1, -1), 7.6), ("ALIGN", (3, 1), (-1, -1), "CENTER"),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (10, 1), (10, 1), colors.HexColor("#C6EFCE"))]
    tabla.setStyle(TableStyle(estilo))

    elegido = Table([[Paragraph(f"<b>{e}</b>", celda), Paragraph(t, celda)] for e, t in ELEGIDO],
                    colWidths=[5.2 * cm, 18.6 * cm])
    elegido.setStyle(TableStyle([("BACKGROUND", (1, 0), (1, -1), amarillo), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BFBFBF"))]))
    pdf = SALIDA / "matriz_seleccion_proceso.pdf"
    doc = SimpleDocTemplate(str(pdf), pagesize=landscape(A4), leftMargin=1 * cm, rightMargin=1 * cm,
                            topMargin=1 * cm, bottomMargin=1 * cm)
    doc.build([Paragraph("SELECCIÓN DEL PROCESO CANDIDATO", titulo),
               Paragraph("Actividad A2 · cinco criterios, puntaje de 1 (bajo) a 3 (alto). "
                         "Recomendado ≥ 13 · Aceptable 11–12 · No recomendado ≤ 10.", nota),
               Spacer(1, 8), tabla, Spacer(1, 14), Paragraph("PROCESO ELEGIDO", titulo), Spacer(1, 4), elegido])
    pagina = pypdfium2.PdfDocument(str(pdf))[0]
    imagen_pil = pagina.render(scale=2.4).to_pil()
    # recorta el margen blanco inferior
    gris = imagen_pil.convert("L")
    caja = gris.point(lambda p: 0 if p > 245 else 255).getbbox()
    imagen_pil.crop((0, 0, imagen_pil.width, min(imagen_pil.height, caja[3] + 40))).save(SALIDA / "matriz_seleccion_proceso.png")
    print("generado", SALIDA / "matriz_seleccion_proceso.png")


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    excel()
    imagen()
