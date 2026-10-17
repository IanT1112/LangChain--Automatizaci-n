# Asistente Académico UPAO — Prototipo

Prototipo de mesa de ayuda académica con interfaz conversacional en Streamlit, agentes LangChain, herramientas MCP y persistencia SQLite.

## Qué resuelve

Permite que un estudiante presente solicitudes, consultas y reclamos en lenguaje natural. El sistema conserva el contexto de cada conversación, clasifica la intención, valida datos mínimos, solicita confirmación y registra el caso mediante MCP. El registro de un ticket no significa que el caso esté resuelto.

## Arquitectura

```text
Streamlit
  -> servicios.chat_service
  -> Agente Orquestador LangChain
  -> Clasificador + Validador
  -> MCP (stdio)
  -> SQLite
```

- `agentes/`: modelo, Clasificador, Validador y Orquestador.
- `database/`: conexión, migraciones compatibles y persistencia de chats/tickets.
- `mcp_server/`: registro, consulta, calificación y operación administrativa protegida.
- `servicios/`: flujo conversacional y cliente MCP para Streamlit.
- `frontend/app.py`: interfaz ChatGPT-like en modo claro.

## Instalación en Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Configura `OPENAI_API_KEY` en `.env`. No uses credenciales del Campus Virtual. El prototipo no implementa autenticación institucional real; la interfaz identifica claramente el modo demo y utiliza una identidad ficticia.

## Ejecución

```powershell
.\.venv\Scripts\streamlit.exe run frontend\app.py
```

La base `database/solicitudes.db` se conserva y se migra automáticamente cuando se agregan columnas nuevas. No se recrea ni se elimina.

## Flujo de demostración

1. Crea una nueva solicitud.
2. Escribe un reclamo, por ejemplo: `No aparece mi nota del examen parcial de Machine Learning`.
3. Completa la información solicitada si el Validador detecta faltantes.
4. Revisa el resumen y confirma con `sí`.
5. Verifica el código `T-000X` y el estado `En espera`.

Las notificaciones se registran como simuladas en SQLite. No se envían correos reales.

## Seguridad y límites

- El modo demo no prueba matrícula ni identidad institucional.
- Las conversaciones y tickets se consultan con el identificador del propietario.
- La escritura requiere validaciones deterministas y confirmación explícita.
- La confianza del LLM es una estimación, no una probabilidad calibrada.
- El cierre de tickets pertenece a una operación administrativa protegida por `ADMIN_DEMO_TOKEN`; el estudiante no puede marcar su caso como resuelto.
- Para producción se requiere un proveedor de identidad institucional, autorización de las fuentes oficiales y configuración segura de notificaciones.

## Pruebas

Con el entorno virtual activo:

```powershell
pytest -q
python probar_chat_db.py
python probar_sistema_final.py
```

Los scripts que ejecutan el modelo requieren `OPENAI_API_KEY`. Las pruebas de persistencia y aislamiento no necesitan exponer datos personales reales.

## Guion técnico para la demostración

Explica el problema AS-IS, el proceso TO-BE, el Orquestador, los subagentes, MCP, SQLite, la interfaz conversacional, un reclamo completo, un caso derivado a revisión humana y las limitaciones del prototipo. La publicación del video en YouTube y su entrega en Canvas quedan fuera de este proyecto.
