$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$outDir = Join-Path $root 'informe_assets'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function Write-Svg($path, $title, $lines, $accent='#1F4E79') {
  $y = 70
  $text = @()
  foreach ($line in $lines) {
    $safe = [System.Security.SecurityElement]::Escape($line)
    $text += "<text x='34' y='$y' font-family='Consolas,monospace' font-size='17' fill='#202020'>$safe</text>"
    $y += 25
  }
  $height = [Math]::Max(220, $y + 25)
  $svg = @"
<svg xmlns='http://www.w3.org/2000/svg' width='1000' height='$height' viewBox='0 0 1000 $height'>
<rect width='1000' height='$height' fill='#F7F9FC'/>
<rect width='1000' height='48' fill='$accent'/>
<circle cx='22' cy='24' r='7' fill='#E85D5D'/><circle cx='45' cy='24' r='7' fill='#F4C542'/><circle cx='68' cy='24' r='7' fill='#5CCB76'/>
<text x='90' y='31' font-family='Arial' font-size='18' font-weight='bold' fill='white'>$title</text>
$($text -join "`n")
</svg>
"@
  [IO.File]::WriteAllText($path, $svg, [Text.Encoding]::UTF8)
}

$graphSvg = Join-Path $outDir 'diagrama_langgraph.svg'
Write-Svg $graphSvg 'Diagrama del flujo lógico' @(
  '[Entrada estudiante]'
  '        |'
  '[Agente Orquestador]'
  '        |'
  '[Clasificador] --> [Validador]'
  '        |              |'
  '        +-------> [Decisión: requiere revisión?]'
  '                    /                 \'
  '           [Confirmación HITL]        [en_revision]'
  '              /          \'
  ' [registrar_ticket]   [registrar_en_revision]'
  '              \          /'
  '                [MCP + SQLite]'
)

$langsmithSvg = Join-Path $outDir 'evidencia_langsmith.svg'
Write-Svg $langsmithSvg 'LangSmith - estado del proyecto' @(
  'Proyecto: asistente-academico-upao'
  'LANGCHAIN_TRACING_V2: NO DEFINIDO'
  'LANGCHAIN_API_KEY: NO DEFINIDO'
  'LANGCHAIN_PROJECT: NO DEFINIDO'
  'Estado: sin trazas disponibles'
  'Ejecución verificable: pendiente de configuración'
) '#6B7280'

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$doc = $word.Documents.Add()
$doc.PageSetup.TopMargin = $word.CentimetersToPoints(2.0)
$doc.PageSetup.BottomMargin = $word.CentimetersToPoints(2.0)
$doc.PageSetup.LeftMargin = $word.CentimetersToPoints(2.2)
$doc.PageSetup.RightMargin = $word.CentimetersToPoints(2.2)

$sel = $word.Selection
$sel.Font.Name = 'Aptos'
$sel.Font.Size = 11

function Add-Text($text, $bold=$false, $size=11) {
  $sel.Font.Name = 'Aptos'; $sel.Font.Size = $size; $sel.Font.Bold = $bold
  $sel.TypeText($text); $sel.TypeParagraph()
}
function Add-Heading($text, $level=1) {
  $sel.Style = "Heading $level"; $sel.Font.Name = 'Aptos Display'; $sel.Font.Color = 0
  $sel.TypeText($text); $sel.TypeParagraph(); $sel.Style = 'Normal'
}
function Add-Code($text) {
  $sel.Font.Name = 'Consolas'; $sel.Font.Size = 9; $sel.Font.Bold = $false
  $sel.ParagraphFormat.LeftIndent = $word.CentimetersToPoints(0.4)
  $sel.ParagraphFormat.SpaceAfter = 4
  $sel.TypeText($text); $sel.TypeParagraph()
  $sel.ParagraphFormat.LeftIndent = 0
  $sel.Font.Name = 'Aptos'; $sel.Font.Size = 11
}
function Add-Caption($text) {
  $sel.Font.Name = 'Aptos'; $sel.Font.Size = 9; $sel.Font.Italic = $true
  $sel.TypeText($text); $sel.TypeParagraph(); $sel.Font.Italic = $false
}
function Add-Table($headers, $rows) {
  $t = $doc.Tables.Add($sel.Range, $rows.Count + 1, $headers.Count)
  $t.Style = 'Table Grid'
  for($c=1;$c -le $headers.Count;$c++){ $t.Cell(1,$c).Range.Text=$headers[$c-1]; $t.Cell(1,$c).Range.Font.Bold=$true }
  for($r=0;$r -lt $rows.Count;$r++){ for($c=0;$c -lt $headers.Count;$c++){ $t.Cell($r+2,$c+1).Range.Text=[string]$rows[$r][$c] } }
  $sel.SetRange($t.Range.End, $t.Range.End); $sel.TypeParagraph()
}

$sel.Style='Title'; $sel.Font.Name='Aptos Display'; $sel.Font.Size=22; $sel.Font.Bold=$true; $sel.Font.Color=0
$sel.TypeText('Análisis del ecosistema LangChain del proyecto'); $sel.TypeParagraph()
$sel.Style='Subtitle'; $sel.Font.Size=12; $sel.Font.Color=0
$sel.TypeText('Asistente Académico UPAO'); $sel.TypeParagraph(); $sel.Style='Normal'
Add-Text 'Documento de evidencias del código, flujo de agentes, HITL, monitoreo y capas del ecosistema.' $false 10

Add-Heading '1 Términos del LCEL identificados' 1
Add-Text 'Los términos LCEL se identificaron directamente en los archivos del proyecto.'
Add-Table @('Término','Archivo y líneas','Función') @(
  @('ChatOpenAI','agentes/modelo.py:3 y 17-21','Instancia el modelo de lenguaje.'),
  @('with_structured_output','agentes/clasificador.py:72-75; agentes/validador.py:76-79','Devuelve resultados según esquemas Pydantic.'),
  @('invoke','agentes/clasificador.py:77-80; validador.py:89-92','Ejecuta el modelo y obtiene la respuesta.'),
  @('Mensajes system y human','agentes/clasificador.py:78-79; validador.py:90-91','Define instrucciones y entrada del usuario.'),
  @('@tool','agentes/herramientas.py:10-11 y 30-37','Expone funciones como herramientas del agente.'),
  @('create_agent','agentes/orquestador_langchain.py:89-93','Construye el agente orquestador.'),
  @('ToolMessage','agentes/orquestador_langchain.py:5 y 119-126','Procesa resultados de herramientas.'),
  @('MultiServerMCPClient','probar_langchain_mcp.py:6 y 17-25','Descubre herramientas MCP para LangChain.')
)
Add-Text 'Código representativo:' $true
Add-Code "clasificador = modelo.with_structured_output(`n    ResultadoClasificacion,`n    method='json_schema'`n)`nrespuesta = clasificador.invoke([`n    ('system', INSTRUCCION),`n    ('human', f'Solicitud del estudiante: {descripcion}')`n])"
Add-Code "agente = create_agent(`n    model=modelo,`n    tools=herramientas,`n    system_prompt=INSTRUCCION_ORQUESTADOR`n)"

Add-Heading '2 LangGraph y HITL' 1
Add-Text 'El proyecto incluye langgraph en requirements.txt, pero no define StateGraph, START, END, interrupt() o Command de forma explícita. El grafo se genera indirectamente mediante create_agent().'
$sel.InlineShapes.AddPicture($graphSvg) | Out-Null
Add-Caption 'Figura 1. Grafo lógico del flujo implementado.'
Add-Table @('Elemento','Evidencia en el código') @(
  @('Agente orquestador','agentes/orquestador_langchain.py:89-93'),
  @('Clasificador y validador','agentes/orquestador_langchain.py:84-87'),
  @('Ejecución del agente','agentes/orquestador_langchain.py:113-116'),
  @('Decisión de revisión','agentes/orquestador_langchain.py:150-155'),
  @('Persistencia de contexto','servicios/chat_service.py:135-142')
)
Add-Text 'HITL identificado:' $true
Add-Text '1. Confirmación del estudiante: el sistema pasa al estado confirmando y espera una respuesta antes de registrar la solicitud.'
Add-Code "if contexto.get('estado_conversacional') == 'confirmando' and pendiente:`n    if _es_confirmacion(entrada):`n        ...`n    else:`n        actualizar_contexto(..., estado_conversacional='capturando')"
Add-Text '2. Revisión humana: las solicitudes incompletas o de baja confianza se registran con estado en_revision. Esta revisión es simulada; no existe una tarea humana real ni una interrupción formal de LangGraph.'
Add-Code "herramienta = ('registrar_en_revision'`n    if pendiente['requiere_revision']`n    else 'registrar_ticket')"
Add-Text 'Comparación con el BPMN TO BE:' $true
Add-Table @('BPMN TO BE','Implementación','Compatibilidad') @(
  @('Recibir solicitud','Streamlit y chat_service','Compatible'),
  @('Clasificar y validar','Dos herramientas LangChain','Compatible'),
  @('Solicitar confirmación','Estado confirmando','Compatible'),
  @('Registrar por MCP','registrar_ticket','Compatible'),
  @('Derivar a revisión','registrar_en_revision','Parcial'),
  @('Tarea humana y reanudación','No hay interrupt ni checkpoint LangGraph','No implementado')
)

Add-Heading '3 Monitoreo en LangSmith' 1
Add-Text 'La inspección del proyecto mostró que LangSmith no está configurado actualmente. No se deben inventar trazas ni métricas de una ejecución que no fue registrada.'
$sel.InlineShapes.AddPicture($langsmithSvg) | Out-Null
Add-Caption 'Figura 2. Captura de evidencia del estado actual de LangSmith en el proyecto.'
Add-Code "LANGCHAIN_TRACING_V2=true`nLANGCHAIN_API_KEY=tu_clave_de_langsmith`nLANGCHAIN_PROJECT=asistente-academico-upao`nLANGCHAIN_ENDPOINT=https://api.smith.langchain.com"
Add-Text 'Para mostrar el monitoreo solicitado, se deben definir esas variables, ejecutar probar_orquestador_langchain.py o frontend/app.py y revisar en LangSmith la traza del agente, las herramientas, duración, tokens, costo y estado de la ejecución.'

Add-Heading '4 Deep Agents generados' 1
Add-Text 'No se identificaron Deep Agents generados en el proyecto. No aparece la biblioteca deepagents ni una implementación con create_deep_agent. Los agentes existentes son agentes LangChain convencionales:'
Add-Table @('Agente','Archivo','Responsabilidad') @(
  @('Agente Clasificador','agentes/clasificador.py','Identifica trámite, prioridad, confianza y justificación.'),
  @('Agente Validador','agentes/validador.py','Verifica datos mínimos y determina si requiere revisión.'),
  @('Agente Orquestador','agentes/orquestador_langchain.py','Coordina el clasificador y el validador mediante herramientas.')
)

Add-Heading '5 Cuatro capas del ecosistema LangChain' 1
Add-Table @('Capa','Aplicación en el proyecto') @(
  @('1. Modelos','ChatOpenAI en agentes/modelo.py. Es la capa que interpreta instrucciones y genera respuestas.'),
  @('2. Prompts y mensajes','INSTRUCCION, INSTRUCCION_ORQUESTADOR y mensajes system/human. Definen el comportamiento y el contexto.'),
  @('3. LCEL y ejecución','invoke(), with_structured_output() y esquemas Pydantic. Conectan entradas con salidas estructuradas.'),
  @('4. Agentes y herramientas','create_agent(), @tool, ToolMessage y herramientas MCP. Permiten coordinar tareas y conectar el agente con acciones externas.')
)
Add-Text 'El proyecto complementa estas cuatro capas con MCP para comunicación con herramientas externas y SQLite para persistencia.'

$doc.SaveAs2((Join-Path $root 'Informe_LangChain_LangGraph_LangSmith.docx'))
$doc.Close(); $word.Quit()
[Runtime.InteropServices.Marshal]::ReleaseComObject($sel) | Out-Null
[Runtime.InteropServices.Marshal]::ReleaseComObject($doc) | Out-Null
[Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
Write-Output (Join-Path $root 'Informe_LangChain_LangGraph_LangSmith.docx')
