"""Genera docs/costos/TCO_ROI_VAN.xlsx (Sesión 13) con fórmulas vivas.

    .\\.venv\\Scripts\\python.exe -m scripts.generar_hoja_costos

El costo por invocación sale de la suite de evaluación (docs/evaluacion/
resultados_suite.json): son tokens MEDIDOS con el modelo real. Los volúmenes,
tiempos y tarifas por hora son SUPUESTOS que deben validarse con la escuela;
están todos en la hoja "Supuestos" y el resto del libro se recalcula solo.
También escribe docs/costos/resumen_costos.md con los valores calculados.
"""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "costos"

AZUL = "0B2E4F"
CELESTE = "EEF3F8"
NARANJA = "FFF3E0"
VERDE = "E8F5EE"
borde = Border(*(Side(style="thin", color="D5DEE8"),) * 4)


def medido():
    datos = json.loads((RAIZ / "docs" / "evaluacion" / "resultados_suite.json").read_text(encoding="utf-8"))
    nodos = datos["costo"]["por_nodo"]
    prom = {n: v["costo_usd"] / v["llamadas"] for n, v in nodos.items()}
    tramites = [c for c in datos["casos"] if c["intencion"] == "tramite"]
    extra = sum(1 for c in tramites if c["decision"] == "pedir_datos") / max(len(tramites), 1)
    return {
        "costo_inv_tramite": prom["orquestador"] + prom["subagente_clasificador"] + prom["subagente_validador"],
        "costo_inv_reintento": prom["subagente_clasificador"] + prom["subagente_validador"],
        "costo_inv_consulta": prom["orquestador"] + prom["subagente_consultor"],
        "proporcion_pedir_datos": extra,
        "nodos": nodos,
        "modelo": datos["costo"]["modelo"],
        "casos": len(datos["casos"]),
    }


M = medido()

# (nombre, valor, unidad, fuente, tipo)  tipo: medido | supuesto | tarifa
SUPUESTOS = [
    ("VOLUMEN (tenant piloto: UPAO · Ingeniería de Sistemas e IA)", None, None, None, None),
    ("meses_activos", 10, "meses/año", "Dos semestres más periodos de baja carga. Validar con la escuela.", "supuesto"),
    ("solicitudes_mes", 400, "solicitudes/mes", "Trámites y reclamos que hoy llegan a secretaría. Validar con registros.", "supuesto"),
    ("consultas_mes", 200, "consultas/mes", "Preguntas de \"¿cómo va mi trámite?\" por correo o ventanilla.", "supuesto"),
    ("proporcion_pedir_datos", round(M["proporcion_pedir_datos"], 3), "fracción",
     f"MEDIDO: trámites de la suite que requirieron una ronda extra de datos ({M['casos']} casos).", "medido"),
    ("COSTO DEL MODELO (medido con la suite)", None, None, None, None),
    ("costo_inv_tramite", round(M["costo_inv_tramite"], 6), "USD/invocación",
     f"MEDIDO: orquestador + clasificador + validador con {M['modelo']}.", "medido"),
    ("costo_inv_reintento", round(M["costo_inv_reintento"], 6), "USD/invocación",
     "MEDIDO: clasificador + validador al completar datos.", "medido"),
    ("costo_inv_consulta", round(M["costo_inv_consulta"], 6), "USD/invocación",
     "MEDIDO: orquestador + consultor.", "medido"),
    ("tarifa_entrada_1M", 0.40, "USD/1M tokens", "Tarifa de gpt-4.1-mini usada en el cálculo. Verificar precio vigente.", "tarifa"),
    ("tarifa_salida_1M", 1.60, "USD/1M tokens", "Tarifa de gpt-4.1-mini usada en el cálculo. Verificar precio vigente.", "tarifa"),
    ("INFRAESTRUCTURA", None, None, None, None),
    ("hosting_mes", 20, "USD/mes", "Producción ligera: VPS o contenedor + respaldo. La demo local cuesta 0.", "supuesto"),
    ("PERSONAS", None, None, None, None),
    ("costo_hora_admin", 6.5, "USD/hora", "Personal administrativo: ~S/ 2 800 + 30% cargas / 160 h ÷ 3.7 S/USD.", "supuesto"),
    ("costo_hora_dev", 8.0, "USD/hora", "Desarrollador junior / practicante de ingeniería.", "supuesto"),
    ("IMPLEMENTACIÓN (única)", None, None, None, None),
    ("horas_desarrollo", 300, "horas", "Horas del equipo en las iteraciones 1 y 2 (reemplazar por las registradas).", "supuesto"),
    ("horas_curacion", 40, "horas", "Catálogo de trámites y requisitos con secretaría (costo oculto: datos).", "supuesto"),
    ("horas_cambio", 30, "horas", "Capacitación y gestión del cambio (costo oculto).", "supuesto"),
    ("horas_onboarding_tenant", 10, "horas", "Alta de una escuela nueva: configuración y capacitación.", "supuesto"),
    ("OPERACIÓN (mensual)", None, None, None, None),
    ("h_mantenimiento", 4, "horas/mes", "Ajuste de prompts y reglas cuando cambia el negocio (desarrollador).", "supuesto"),
    ("h_revision_muestral", 3, "horas/mes", "Revisión humana muestral de salidas críticas (administrativo).", "supuesto"),
    ("h_finops", 1, "horas/mes", "Revisión de consumo por tenant y control de deriva (desarrollador).", "supuesto"),
    ("BENEFICIO", None, None, None, None),
    ("min_ahorro_solicitud", 8, "minutos", "AS-IS ~12 min (leer, clasificar, pedir datos, registrar) vs TO-BE ~4 min. Cronometrar 10 casos.", "supuesto"),
    ("min_consulta", 5, "minutos", "Tiempo que hoy toma responder una consulta de estado.", "supuesto"),
    ("tasa_retrabajo", 0.10, "fracción", "Solicitudes hoy mal derivadas o incompletas que se reprocesan.", "supuesto"),
    ("min_retrabajo", 20, "minutos", "Tiempo de reproceso por caso mal derivado.", "supuesto"),
    ("recuperacion", 0.50, "fracción", "Factor de recuperación efectiva (Sesión 13): solo la mitad de la hora liberada se reasigna.", "supuesto"),
    ("tasa_descuento", 0.12, "fracción", "Tasa para el VAN (Sesión 13).", "supuesto"),
]


def estilo_encabezado(ws, fila, columnas):
    for c in range(1, columnas + 1):
        celda = ws.cell(row=fila, column=c)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=AZUL)
        celda.alignment = Alignment(vertical="center", wrap_text=True)
        celda.border = borde


def titulo(ws, texto, subtitulo):
    ws["A1"] = texto
    ws["A1"].font = Font(bold=True, size=14, color=AZUL)
    ws["A2"] = subtitulo
    ws["A2"].font = Font(italic=True, color="5A6675")


def fila_tabla(ws, fila, valores, formato=None, negrita=False, relleno=None):
    for c, v in enumerate(valores, start=1):
        celda = ws.cell(row=fila, column=c, value=v)
        celda.border = borde
        celda.alignment = Alignment(vertical="top", wrap_text=True)
        if negrita:
            celda.font = Font(bold=True)
        if relleno:
            celda.fill = PatternFill("solid", fgColor=relleno)
        if formato and c > 1 and c - 2 < len(formato) and formato[c - 2]:
            celda.number_format = formato[c - 2]


def construir():
    wb = Workbook()

    # ---------------------------------------------------------------- Supuestos
    ws = wb.active
    ws.title = "Supuestos"
    titulo(ws, "Supuestos del modelo de costos · Asistente Académico UPAO",
           "Celdas verdes = MEDIDO con el sistema · naranjas = SUPUESTO a validar · azules = tarifa. Cambie aquí y el libro se recalcula.")
    for col, ancho in zip("ABCD", (30, 14, 18, 95)):
        ws.column_dimensions[col].width = ancho
    fila = 4
    fila_tabla(ws, fila, ["Parámetro", "Valor", "Unidad", "Fuente / justificación"])
    estilo_encabezado(ws, fila, 4)
    for nombre, valor, unidad, fuente, tipo in SUPUESTOS:
        fila += 1
        if valor is None:
            ws.cell(row=fila, column=1, value=nombre).font = Font(bold=True, color=AZUL)
            continue
        relleno = {"medido": VERDE, "supuesto": NARANJA, "tarifa": CELESTE}[tipo]
        formato = "0.0%" if unidad == "fracción" else ("0.000000" if "invocación" in unidad else None)
        fila_tabla(ws, fila, [nombre, valor, unidad, fuente], [formato], relleno=None)
        ws.cell(row=fila, column=2).fill = PatternFill("solid", fgColor=relleno)
        wb.defined_names[nombre] = DefinedName(nombre, attr_text=f"Supuestos!$B${fila}")

    # ---------------------------------------------------------------- Costo por invocación
    ws = wb.create_sheet("Costo por invocación")
    titulo(ws, "Costo por invocación, línea por línea (medido)",
           f"Fuente: suite de {M['casos']} casos con {M['modelo']} · método: tokens × tarifa (Sesión 13).")
    for col, ancho in zip("ABCDEF", (28, 12, 18, 18, 22, 40)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Nodo", "Llamadas", "Tokens entrada prom.", "Tokens salida prom.", "Costo prom. (USD)", "Rol"])
    estilo_encabezado(ws, 4, 6)
    roles = {"orquestador": "Planifica y enruta (toda invocación)", "subagente_clasificador": "Tipo, prioridad, confianza",
             "subagente_validador": "Requisitos mínimos", "subagente_consultor": "Respuesta de estado con datos MCP"}
    f = 5
    for nodo, v in M["nodos"].items():
        fila_tabla(ws, f, [nodo, v["llamadas"], round(v["input_tokens"] / v["llamadas"]), round(v["output_tokens"] / v["llamadas"]),
                           f"=C{f}/1000000*tarifa_entrada_1M+D{f}/1000000*tarifa_salida_1M", roles.get(nodo, "")],
                   [None, "#,##0", "#,##0", "$0.00000"])
        f += 1
    f += 1
    fila_tabla(ws, f, ["Invocación de trámite", None, None, None, "=costo_inv_tramite", "orquestador + clasificador + validador"],
               [None, None, None, "$0.00000"], negrita=True, relleno=CELESTE)
    fila_tabla(ws, f + 1, ["Invocación de consulta", None, None, None, "=costo_inv_consulta", "orquestador + consultor"],
               [None, None, None, "$0.00000"], negrita=True, relleno=CELESTE)
    fila_tabla(ws, f + 2, ["Invocaciones LLM al año", None, None, None,
                           "=(solicitudes_mes*(1+proporcion_pedir_datos)+consultas_mes)*meses_activos", "trámites + reintentos + consultas"],
               [None, None, None, "#,##0"])
    fila_tabla(ws, f + 3, ["Costo anual del modelo (USD)", None, None, None,
                           "=(solicitudes_mes*(costo_inv_tramite+proporcion_pedir_datos*costo_inv_reintento)+consultas_mes*costo_inv_consulta)*meses_activos",
                           "La inferencia es barata con un modelo pequeño"], [None, None, None, "$#,##0.00"], negrita=True)
    wb.defined_names["llm_anual"] = DefinedName("llm_anual", attr_text=f"'Costo por invocación'!$E${f + 3}")

    # ---------------------------------------------------------------- TCO
    ws = wb.create_sheet("TCO 3 años")
    titulo(ws, "Costo total de propiedad a tres años (tres capas)", "Implementación (única) + plataforma y modelo + operación continua.")
    for col, ancho in zip("ABCDEF", (34, 46, 14, 14, 14, 14)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Capa / partida", "Cálculo", "Año 1", "Año 2", "Año 3", "Total 3 años"])
    estilo_encabezado(ws, 4, 6)
    usd = [None, "$#,##0", "$#,##0", "$#,##0", "$#,##0"]
    filas = [
        ("Implementación · desarrollo", "horas_desarrollo × costo_hora_dev", "=horas_desarrollo*costo_hora_dev", 0, 0),
        ("Implementación · curación de datos", "horas_curacion × costo_hora_admin", "=horas_curacion*costo_hora_admin", 0, 0),
        ("Implementación · gestión del cambio", "horas_cambio × costo_hora_admin", "=horas_cambio*costo_hora_admin", 0, 0),
        ("Plataforma · modelo (LLM)", "tokens medidos × tarifa × volumen", "=llm_anual", "=llm_anual", "=llm_anual"),
        ("Plataforma · hosting y datos", "hosting_mes × 12", "=hosting_mes*12", "=hosting_mes*12", "=hosting_mes*12"),
        ("Operación · mantenimiento", "h_mantenimiento × 12 × costo_hora_dev", "=h_mantenimiento*12*costo_hora_dev",
         "=h_mantenimiento*12*costo_hora_dev", "=h_mantenimiento*12*costo_hora_dev"),
        ("Operación · revisión humana muestral", "h_revision_muestral × 12 × costo_hora_admin", "=h_revision_muestral*12*costo_hora_admin",
         "=h_revision_muestral*12*costo_hora_admin", "=h_revision_muestral*12*costo_hora_admin"),
        ("Operación · FinOps", "h_finops × 12 × costo_hora_dev", "=h_finops*12*costo_hora_dev", "=h_finops*12*costo_hora_dev",
         "=h_finops*12*costo_hora_dev"),
    ]
    for i, (n, calc, a1, a2, a3) in enumerate(filas, start=5):
        fila_tabla(ws, i, [n, calc, a1, a2, a3, f"=SUM(C{i}:E{i})"], usd)
    t = 5 + len(filas)
    fila_tabla(ws, t, ["TOTAL", "", f"=SUM(C5:C{t - 1})", f"=SUM(D5:D{t - 1})", f"=SUM(E5:E{t - 1})", f"=SUM(F5:F{t - 1})"],
               usd, negrita=True, relleno=CELESTE)
    fila_tabla(ws, t + 2, ["Implementación (única)", "", "=SUM(C5:C7)"], usd, negrita=True)
    fila_tabla(ws, t + 3, ["Costo recurrente anual", "plataforma + operación", "=SUM(C8:C12)"], usd, negrita=True)
    fila_tabla(ws, t + 4, ["Participación de la plataforma en el TCO", "", f"=(SUM(F8:F9))/F{t}"], [None, "0.0%"])
    for nombre, celda in (("tco_anio1", f"$C${t}"), ("tco_total", f"$F${t}"), ("implementacion", f"$C${t + 2}"),
                          ("recurrente", f"$C${t + 3}")):
        wb.defined_names[nombre] = DefinedName(nombre, attr_text=f"'TCO 3 años'!{celda}")
    # gráfico apilado por capa
    ws["H4"], ws["I4"], ws["J4"], ws["K4"] = "Capa", "Año 1", "Año 2", "Año 3"
    for j, (capa, rango) in enumerate((("Implementación", "5:7"), ("Plataforma", "8:9"), ("Operación", "10:12")), start=5):
        a, b = rango.split(":")
        ws.cell(row=j, column=8, value=capa)
        for k, col in enumerate("CDE"):
            ws.cell(row=j, column=9 + k, value=f"=SUM({col}{a}:{col}{b})").number_format = "$#,##0"
    grafico = BarChart()
    grafico.type, grafico.grouping, grafico.overlap = "col", "stacked", 100
    grafico.title, grafico.y_axis.title = "TCO por año y capa (USD)", "USD"
    grafico.add_data(Reference(ws, min_col=8, max_col=11, min_row=5, max_row=7), from_rows=True, titles_from_data=True)
    grafico.set_categories(Reference(ws, min_col=9, max_col=11, min_row=4))
    grafico.height, grafico.width = 8, 16
    ws.add_chart(grafico, "B20")

    # ---------------------------------------------------------------- Beneficio
    ws = wb.create_sheet("Beneficio")
    titulo(ws, "Beneficio en la escuela, valorizado", "Solo beneficio financiero directo; lo estratégico va aparte y no entra al ROI.")
    for col, ancho in zip("ABC", (42, 64, 16)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Partida", "Cálculo", "USD / año"])
    estilo_encabezado(ws, 4, 3)
    partidas = [
        ("Tiempo liberado en atención de solicitudes", "solicitudes × meses × min_ahorro/60 × costo_hora_admin",
         "=solicitudes_mes*meses_activos*min_ahorro_solicitud/60*costo_hora_admin"),
        ("Consultas de estado autoatendidas", "consultas × meses × min_consulta/60 × costo_hora_admin",
         "=consultas_mes*meses_activos*min_consulta/60*costo_hora_admin"),
        ("Menos retrabajo y mala derivación", "solicitudes × meses × tasa_retrabajo × min_retrabajo/60 × costo_hora_admin",
         "=solicitudes_mes*meses_activos*tasa_retrabajo*min_retrabajo/60*costo_hora_admin"),
    ]
    for i, (n, c, v) in enumerate(partidas, start=5):
        fila_tabla(ws, i, [n, c, v], [None, "$#,##0"])
    fila_tabla(ws, 8, ["Beneficio bruto", "suma", "=SUM(C5:C7)"], [None, "$#,##0"], negrita=True)
    fila_tabla(ws, 9, ["Factor de recuperación efectiva", "supuesto conservador", "=recuperacion"], [None, "0%"])
    fila_tabla(ws, 10, ["Beneficio neto anual", "bruto × recuperación", "=C8*C9"], [None, "$#,##0"], negrita=True, relleno=CELESTE)
    wb.defined_names["beneficio_bruto"] = DefinedName("beneficio_bruto", attr_text="Beneficio!$C$8")
    wb.defined_names["beneficio_neto"] = DefinedName("beneficio_neto", attr_text="Beneficio!$C$10")
    ws["A13"] = "Beneficio estratégico (se declara, no se suma al ROI)"
    ws["A13"].font = Font(bold=True, color=AZUL)
    for i, texto in enumerate([
        "Atención 24/7 y respuesta inmediata del estado del trámite.",
        "Trazabilidad completa: cada caso con plan, decisión y revisor registrados.",
        "Datos para detectar trámites problemáticos y mejorar procesos.",
        "Escalabilidad: nuevas escuelas como tenants sin aumentar planilla en la misma proporción.",
    ], start=14):
        ws.cell(row=i, column=1, value="• " + texto)

    # ---------------------------------------------------------------- ROI y VAN
    ws = wb.create_sheet("ROI y VAN")
    titulo(ws, "ROI, periodo de recuperación y VAN", "Fórmulas de la Sesión 13: (Beneficio − Costo)/Costo · Costo/Beneficio mensual · Σ Flujo/(1+i)^n")
    for col, ancho in zip("ABC", (44, 62, 16)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Indicador", "Fórmula", "Resultado"])
    estilo_encabezado(ws, 4, 3)
    indicadores = [
        ("ROI año 1", "(beneficio neto − TCO año 1) / TCO año 1", "=(beneficio_neto-tco_anio1)/tco_anio1", "0.0%"),
        ("ROI año 2 (régimen)", "(beneficio neto − recurrente) / recurrente", "=(beneficio_neto-recurrente)/recurrente", "0.0%"),
        ("ROI acumulado a 3 años", "(3 × beneficio neto − TCO 3 años) / TCO 3 años", "=(3*beneficio_neto-tco_total)/tco_total", "0.0%"),
        ("Flujo neto anual (años 1 a 3)", "beneficio neto − recurrente", "=beneficio_neto-recurrente", "$#,##0"),
        ("Periodo de recuperación (meses)", "implementación / flujo neto mensual", "=IF(C8>0,implementacion/(C8/12),\"no recupera\")", "0.0"),
        ("VAN a 3 años (12%)", "−implementación + VNA(i; flujo1..3)", "=-implementacion+NPV(tasa_descuento,C8,C8,C8)", "$#,##0"),
    ]
    for i, (n, fml, v, fmt) in enumerate(indicadores, start=5):
        fila_tabla(ws, i, [n, fml, v], [None, fmt], negrita=i in (5, 9, 10))
    ws["A13"] = "Lectura: con un solo tenant el año 1 carga toda la implementación. La rentabilidad depende de la reasignación"
    ws["A14"] = "real del tiempo liberado y del número de escuelas atendidas (ver hojas Sensibilidad y Escalado)."
    for c in ("A13", "A14"):
        ws[c].font = Font(italic=True, color="5A6675")

    # ---------------------------------------------------------------- Sensibilidad
    ws = wb.create_sheet("Sensibilidad")
    titulo(ws, "Análisis de sensibilidad: ¿y si el supuesto falla?", "Se varía la variable más incierta: cuánto del tiempo liberado se reasigna de verdad.")
    for col, ancho in zip("ABCDEFG", (18, 14, 16, 14, 14, 16, 16)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Escenario", "Recuperación", "Beneficio neto", "ROI año 1", "ROI año 2", "Recuperación (meses)", "VAN 3 años"])
    estilo_encabezado(ws, 4, 7)
    for i, (nombre, r) in enumerate((("Conservador", 0.30), ("Base", 0.50), ("Optimista", 0.65)), start=5):
        fila_tabla(ws, i, [nombre, r, f"=beneficio_bruto*B{i}", f"=(C{i}-tco_anio1)/tco_anio1", f"=(C{i}-recurrente)/recurrente",
                           f"=IF(C{i}-recurrente>0,implementacion/((C{i}-recurrente)/12),\"no recupera\")",
                           f"=-implementacion+NPV(tasa_descuento,C{i}-recurrente,C{i}-recurrente,C{i}-recurrente)"],
                   ["0%", "$#,##0", "0.0%", "0.0%", "0.0", "$#,##0"], relleno=CELESTE if nombre == "Base" else None)
    grafico = BarChart()
    grafico.title, grafico.y_axis.title = "ROI por escenario", "ROI"
    grafico.add_data(Reference(ws, min_col=4, max_col=5, min_row=4, max_row=7), titles_from_data=True)
    grafico.set_categories(Reference(ws, min_col=1, min_row=5, max_row=7))
    grafico.y_axis.number_format = "0%"
    grafico.height, grafico.width = 8, 16
    ws.add_chart(grafico, "A10")

    # ---------------------------------------------------------------- Escalado multi-tenant
    ws = wb.create_sheet("Escalado por tenants")
    titulo(ws, "Por qué la Iteración 2 (multi-tenant) cambia la rentabilidad",
           "Cada escuela nueva suma su beneficio; la implementación se hace una vez y solo se agrega onboarding y revisión.")
    for col, ancho in zip("ABCDEFG", (12, 16, 16, 16, 14, 18, 16)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Tenants", "Implementación", "Recurrente anual", "Beneficio neto", "ROI año 1", "Recuperación (meses)", "VAN 3 años"])
    estilo_encabezado(ws, 4, 7)
    for i, n in enumerate(range(1, 6), start=5):
        fila_tabla(ws, i, [n, f"=implementacion+(A{i}-1)*horas_onboarding_tenant*costo_hora_admin",
                           f"=recurrente+(A{i}-1)*(llm_anual+h_revision_muestral*12*costo_hora_admin)",
                           f"=A{i}*beneficio_neto", f"=(D{i}-(B{i}+C{i}))/(B{i}+C{i})",
                           f"=IF(D{i}-C{i}>0,B{i}/((D{i}-C{i})/12),\"no recupera\")",
                           f"=-B{i}+NPV(tasa_descuento,D{i}-C{i},D{i}-C{i},D{i}-C{i})"],
                   ["$#,##0", "$#,##0", "$#,##0", "0.0%", "0.0", "$#,##0"])
    ws["A11"] = "Supuesto: cada escuela tiene un volumen similar al piloto; el hosting se comparte (un runtime, datos separados)."
    ws["A11"].font = Font(italic=True, color="5A6675")

    # ---------------------------------------------------------------- Escenario AWS
    ws = wb.create_sheet("Escenario AWS")
    titulo(ws, "Factura mensual estimada de la propuesta AWS (diagrama arquitectura_aws.png)",
           "Valores APROXIMADOS de lista para carga baja; confirmar en AWS Pricing Calculator antes de exponer.")
    for col, ancho in zip("ABCD", (30, 52, 14, 30)):
        ws.column_dimensions[col].width = ancho
    fila_tabla(ws, 4, ["Servicio", "Supuesto de dimensionamiento", "USD / mes", "Nota"])
    estilo_encabezado(ws, 4, 4)
    servicios = [
        ("CloudFront + WAF", "1 web ACL + 1 regla, tráfico bajo", 6.5, "WAF cobra por ACL y regla"),
        ("Amazon Cognito", "< 10 000 usuarios activos/mes", 0.0, "dentro del nivel gratuito"),
        ("ECS Fargate (portal)", "0.25 vCPU / 0.5 GB, 24×7", 9.0, ""),
        ("API Gateway REST", "~10 000 llamadas/mes", 0.1, ""),
        ("Bedrock AgentCore Runtime", "cobra solo mientras procesa", 5.0, "estimación; verificar tarifa"),
        ("Aurora Serverless v2", "0.5 ACU mínimo con pausa fuera de horario", 25.0, "palanca FinOps: pausa automática"),
        ("AgentCore Memory", "checkpointer, bajo volumen", 2.0, "estimación; verificar tarifa"),
        ("Amazon ECR", "2 imágenes", 0.2, ""),
        ("Secrets Manager", "2 secretos", 0.8, ""),
        ("CloudWatch", "logs y métricas por tenant", 3.0, ""),
        ("Amazon S3", "adjuntos y respaldos", 0.5, ""),
    ]
    for i, (s, d, v, n) in enumerate(servicios, start=5):
        fila_tabla(ws, i, [s, d, v, n], [None, "$#,##0.00"])
    f = 5 + len(servicios)
    fila_tabla(ws, f, ["Modelo (LLM)", "mismo consumo medido", "=llm_anual/12", "igual que el escenario base"], [None, "$#,##0.00"])
    fila_tabla(ws, f + 1, ["TOTAL MENSUAL", "", f"=SUM(C5:C{f})", ""], [None, "$#,##0.00"], negrita=True, relleno=CELESTE)
    fila_tabla(ws, f + 2, ["TOTAL ANUAL (plataforma AWS)", "", f"=C{f + 1}*12", "comparar con hosting_mes × 12 + llm_anual"],
               [None, "$#,##0"], negrita=True)

    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta = SALIDA / "TCO_ROI_VAN.xlsx"
    wb.save(ruta)
    print("generado", ruta)
    return servicios


def calcular():
    """Replica en Python las fórmulas del libro para el resumen en Markdown."""
    v = {n: val for n, val, *_ in SUPUESTOS if val is not None}
    llm = (v["solicitudes_mes"] * (v["costo_inv_tramite"] + v["proporcion_pedir_datos"] * v["costo_inv_reintento"])
           + v["consultas_mes"] * v["costo_inv_consulta"]) * v["meses_activos"]
    impl = v["horas_desarrollo"] * v["costo_hora_dev"] + (v["horas_curacion"] + v["horas_cambio"]) * v["costo_hora_admin"]
    oper = (v["h_mantenimiento"] * v["costo_hora_dev"] + v["h_revision_muestral"] * v["costo_hora_admin"]
            + v["h_finops"] * v["costo_hora_dev"]) * 12
    rec = llm + v["hosting_mes"] * 12 + oper
    tco1, tco3 = impl + rec, impl + 3 * rec
    bruto = v["costo_hora_admin"] / 60 * v["meses_activos"] * (
        v["solicitudes_mes"] * v["min_ahorro_solicitud"] + v["consultas_mes"] * v["min_consulta"]
        + v["solicitudes_mes"] * v["tasa_retrabajo"] * v["min_retrabajo"])
    i = v["tasa_descuento"]

    def indicadores(neto, impl_=impl, rec_=rec):
        flujo = neto - rec_
        return {
            "neto": neto, "roi1": (neto - (impl_ + rec_)) / (impl_ + rec_), "roi2": flujo / rec_,
            "payback": impl_ / (flujo / 12) if flujo > 0 else None,
            "van": -impl_ + sum(flujo / (1 + i) ** n for n in (1, 2, 3)),
        }

    base = indicadores(bruto * v["recuperacion"])
    sens = {r: indicadores(bruto * r) for r in (0.30, 0.50, 0.65)}
    escalado = {}
    for n in range(1, 6):
        impl_n = impl + (n - 1) * v["horas_onboarding_tenant"] * v["costo_hora_admin"]
        rec_n = rec + (n - 1) * (llm + v["h_revision_muestral"] * 12 * v["costo_hora_admin"])
        escalado[n] = indicadores(n * bruto * v["recuperacion"], impl_n, rec_n)
    return {"v": v, "llm": llm, "impl": impl, "oper": oper, "rec": rec, "tco1": tco1, "tco3": tco3,
            "bruto": bruto, "base": base, "sens": sens, "escalado": escalado}


def resumen(r, servicios):
    def usd(x, d=0):
        return f"US$ {x:,.{d}f}"

    def meses(x):
        return "no recupera" if x is None else f"{x:.1f} meses"

    aws_mes = sum(s[2] for s in servicios) + r["llm"] / 12
    lineas = [
        "# Resumen del modelo de costos (Sesión 13)",
        "",
        "Valores calculados con los supuestos de `TCO_ROI_VAN.xlsx` (hoja *Supuestos*). El costo del modelo es **medido**; "
        "volúmenes, tiempos y costo por hora son **supuestos a validar** con la escuela.",
        "",
        "## Costo por invocación (medido)",
        "",
        f"- Trámite (orquestador + clasificador + validador): **{usd(r['v']['costo_inv_tramite'], 5)}**",
        f"- Consulta de estado (orquestador + consultor): **{usd(r['v']['costo_inv_consulta'], 5)}**",
        f"- Costo anual del modelo para el tenant piloto: **{usd(r['llm'], 2)}**",
        "",
        "## TCO a tres años",
        "",
        "| Capa | Año 1 | Año 2 | Año 3 |",
        "|---|---|---|---|",
        f"| Implementación (única) | {usd(r['impl'])} | - | - |",
        f"| Plataforma y modelo | {usd(r['llm'] + r['v']['hosting_mes'] * 12)} | {usd(r['llm'] + r['v']['hosting_mes'] * 12)} | {usd(r['llm'] + r['v']['hosting_mes'] * 12)} |",
        f"| Operación continua | {usd(r['oper'])} | {usd(r['oper'])} | {usd(r['oper'])} |",
        f"| **Total** | **{usd(r['tco1'])}** | **{usd(r['rec'])}** | **{usd(r['rec'])}** |",
        "",
        f"TCO a tres años: **{usd(r['tco3'])}**. La plataforma (modelo + hosting) es el "
        f"{100 * 3 * (r['llm'] + r['v']['hosting_mes'] * 12) / r['tco3']:.0f}% del total; el resto es trabajo de personas.",
        "",
        "## Beneficio y retorno (tenant piloto, recuperación 50%)",
        "",
        f"- Beneficio bruto: {usd(r['bruto'])} / año · beneficio neto: **{usd(r['base']['neto'])} / año**",
        f"- ROI año 1: **{100 * r['base']['roi1']:.1f}%** · ROI año 2: **{100 * r['base']['roi2']:.1f}%**",
        f"- Recuperación: **{meses(r['base']['payback'])}** · VAN 3 años (12%): **{usd(r['base']['van'])}**",
        "",
        "## Sensibilidad (factor de recuperación)",
        "",
        "| Escenario | Beneficio neto | ROI año 1 | ROI año 2 | Recuperación | VAN 3 años |",
        "|---|---|---|---|---|---|",
    ]
    for nombre, rr in (("Conservador 30%", 0.30), ("Base 50%", 0.50), ("Optimista 65%", 0.65)):
        s = r["sens"][rr]
        lineas.append(f"| {nombre} | {usd(s['neto'])} | {100 * s['roi1']:.1f}% | {100 * s['roi2']:.1f}% | {meses(s['payback'])} | {usd(s['van'])} |")
    lineas += [
        "",
        "## Escalado multi-tenant (justificación de la Iteración 2)",
        "",
        "| Tenants | Beneficio neto | ROI año 1 | Recuperación | VAN 3 años |",
        "|---|---|---|---|---|",
    ]
    for n, s in r["escalado"].items():
        lineas.append(f"| {n} | {usd(s['neto'])} | {100 * s['roi1']:.1f}% | {meses(s['payback'])} | {usd(s['van'])} |")
    lineas += [
        "",
        "## Escenario AWS (propuesta, no desplegada)",
        "",
        f"Factura mensual estimada: **{usd(aws_mes, 2)}** (≈ {usd(aws_mes * 12)} / año) frente a "
        f"{usd(r['v']['hosting_mes'] + r['llm'] / 12, 2)} / mes del escenario de producción ligera. "
        "Valores aproximados: confirmar en AWS Pricing Calculator.",
        "",
        "## Conclusión honesta",
        "",
        "Con una sola escuela, el año 1 no se paga: carga toda la implementación y el beneficio depende de que el "
        "tiempo liberado se reasigne de verdad. La inferencia es casi irrelevante en la factura (centavos por día); "
        "el proyecto se juega en las horas de personas. Por eso la Iteración 2 apuesta por el multi-tenant: cada "
        "escuela nueva aporta su beneficio con un costo marginal pequeño.",
    ]
    (SALIDA / "resumen_costos.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    servicios = construir()
    resumen(calcular(), servicios)
