# Asistente Académico UPAO · Deep Agent multi-tenant

Mesa de ayuda académica con interfaz conversacional (Streamlit), un **Deep Agent en LangGraph** (orquestador + subagentes), herramientas **MCP** y persistencia SQLite **aislada por organización (tenant)**.

El estudiante presenta solicitudes, consultas y reclamos en lenguaje natural. El orquestador planifica, delega en subagentes, pide los datos faltantes, solicita confirmación explícita y registra el caso vía MCP. Los casos dudosos pasan a una cola de **revisión humana** de la coordinación. Registrar un ticket no significa que esté aprobado ni resuelto.

## Iteraciones

| Iteración | Qué se construyó |
|---|---|
| 1 | Prototipo: Streamlit + orquestador LangChain (`create_agent`) con Clasificador y Validador, MCP y SQLite. Se conserva en `agentes/orquestador_langchain.py` como línea base. |
| 2 | **Deep Agent** con `StateGraph` explícito, plan y memoria en el estado, 3 subagentes, `interrupt()` para HITL, frenos, **multi-tenant** en datos/MCP/UI, panel del revisor, registro de tokens y costo por tenant, suite de evaluación 60/25/15, diagramas y hoja TCO/ROI/VAN. |

## Arquitectura

```text
Streamlit (selector de tenant · vista Estudiante / Coordinación)
  -> servicios/chat_service.py      persiste mensajes, vincula ticket, registra costo
  -> agentes/deep_agent.py          LangGraph StateGraph + SqliteSaver
       orquestador (plan) -> subagente_clasificador -> subagente_validador -> consolidar
                          -> pedir_datos [interrupt] / confirmar [interrupt] -> registrar (MCP)
                          -> consultar_tickets (MCP) -> subagente_consultor
                          -> fuera_alcance
  -> servicios/mcp_client.py        MCP stdio (toda llamada exige tenant_id)
  -> mcp_server/servidor.py         10 tools; valida tenant y token admin
  -> database/                      SQLite: tenants, solicitudes, conversaciones, uso_tokens
```

Diagramas en `docs/diagramas/`: grafo del Deep Agent, componentes, despliegue local y propuesta AWS.

### Los cuatro pilares del Deep Agent (Sesión 11)

| Pilar | Implementación |
|---|---|
| Planificación | El orquestador escribe `plan` en el estado; cada nodo marca su tarea (pendiente → en_curso → hecha). |
| Subagentes | Clasificador, Validador y Consultor: instrucción propia, contexto limpio, salida estructurada. |
| Memoria | `archivos` (sistema de archivos virtual: clasificacion.json, validacion.json, decision.json…) + checkpointer SqliteSaver por hilo `tenant:alumno:chat`. |
| Instrucciones | Seis bloques por agente (rol, alcance con lo que queda FUERA, reglas, herramientas/delimitación, formato con ejemplos, criterio de detención). El texto del usuario va entre etiquetas y se declara como DATO. |

**Frenos:** `MAX_ITERACIONES=2` rondas pidiendo datos, `MAX_CORRECCIONES=4`, `PRESUPUESTO_TOKENS=40 000` por turno, `recursion_limit=30`. Si el caso no converge se deriva a revisión humana (política de terminación).

### Multi-tenant

- Tabla `tenants` con configuración propia (dominio de correo, umbral de confianza: `upao-isia` 0.80, `upao-civil` 0.85).
- `tenant_id NOT NULL` en todas las tablas de negocio; toda consulta filtra por él.
- El tenant lo fija la sesión (selector en la UI), viaja en el estado del grafo y en cada llamada MCP. **Nunca lo decide el LLM** ni se toma del texto del usuario; `llamar_mcp` rechaza llamadas sin `tenant_id`.
- El costo de cada llamada al modelo se guarda en `uso_tokens` con su tenant (FinOps: la factura se atribuye, no se estima).

## Instalación (Windows PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env   # luego completa OPENAI_API_KEY y ADMIN_DEMO_TOKEN
```

## Ejecución

```powershell
.\.venv\Scripts\streamlit.exe run frontend\app.py
```

La base `database/solicitudes.db` se migra automáticamente (no se borra). La memoria del grafo se guarda en `database/checkpoints.db`.

## Pruebas y evaluación

```powershell
.\.venv\Scripts\python.exe -m pytest -q                   # 34 pruebas, sin gastar tokens
.\.venv\Scripts\python.exe -m scripts.evaluar_suite        # suite 60/25/15 con el modelo real (~US$ 0.03)
```

Resultados de la suite en `docs/evaluacion/resultados_suite.md`.

## Documentación generada

```powershell
python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.generar_diagramas    # docs/diagramas/*.png
.\.venv\Scripts\python.exe -m scripts.generar_hoja_costos  # docs/costos/TCO_ROI_VAN.xlsx
```

## Seguridad y límites

- Modo demo: identidad ficticia; no hay autenticación institucional real (SSO fuera de alcance).
- Ninguna escritura sin confirmación explícita del estudiante (`interrupt()`).
- El estudiante no puede aprobar ni cerrar casos: lo hace la coordinación con `ADMIN_DEMO_TOKEN`, validado en el servidor MCP.
- La confianza del LLM es una estimación, no una probabilidad calibrada; las decisiones finales usan reglas deterministas.
- Notificaciones simuladas en SQLite; no se envían correos.
- La demo corre en local. La arquitectura de producción en AWS está documentada como propuesta (`docs/diagramas/arquitectura_aws.png`), no desplegada.
