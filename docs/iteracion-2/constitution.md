# Constitución · Asistente Académico UPAO · Iteración 2

> Versión 2.0 · Amplía la constitución de la Iteración 1.
> Aprobada por: Ian Tapia · Fecha: 02/12/2026

## 1. Propósito

Atender solicitudes, consultas y reclamos académicos de estudiantes mediante un
**Deep Agent** (orquestador + subagentes especialistas) que clasifica, valida y
registra casos, ahora para **varias organizaciones (tenants)** que comparten la
misma plataforma sin compartir datos.

## 2. Principios no negociables

### 2.1 Heredados de la Iteración 1
1. **No inventar datos.** El agente solo usa lo que dijo el estudiante o lo que
   devuelven las herramientas.
2. **Registrar ≠ aprobar.** Registrar un ticket nunca significa que el trámite
   fue aceptado o resuelto.
3. **Confirmación humana antes de escribir.** Ninguna escritura en la base de
   datos ocurre sin que el estudiante confirme el resumen.
4. **Revisión humana de casos dudosos.** Confianza < 0.80, requisitos
   incompletos o tipo "otro" → estado `en_revision`.
5. **Mínimo privilegio.** El estudiante no puede cerrar su propio ticket; el
   cierre es una operación administrativa protegida.
6. **Sin credenciales reales.** El modo demo usa identidades ficticias; nunca
   se piden credenciales del Campus Virtual.

### 2.2 Nuevos en la Iteración 2
7. **Aislamiento por tenant.** Un usuario solo ve datos de su organización.
   Toda tabla con datos de negocio tiene `tenant_id NOT NULL` y toda consulta
   filtra por él.
8. **El tenant no lo decide el LLM.** El `tenant_id` se resuelve en la sesión
   (login) y viaja en el estado del grafo y en cada llamada MCP. Nunca se toma
   del texto del usuario ni de la salida del modelo.
9. **HITL formal.** Las pausas para confirmación y revisión humana se
   implementan con `interrupt()` de LangGraph y se reanudan con
   `Command(resume=...)`, con estado persistido por `thread_id`.
10. **Un subagente, una responsabilidad.** Cada subagente tiene su propio
    prompt, sus propias herramientas y una salida estructurada (Pydantic).
    El orquestador planifica y delega; no clasifica ni valida por sí mismo.
11. **Reglas deterministas sobre el LLM.** Umbrales, requisitos y estados se
    deciden con código verificable, no con la opinión del modelo.
12. **Costos observables.** Cada invocación se traza (LangSmith o
    `usage_metadata`) para poder atribuir tokens y costo por subagente y por
    tenant.
13. **Secretos fuera del código.** API keys y tokens solo en variables de
    entorno o en el gestor de secretos del hosting; nunca en git ni en el video.

## 3. Estándares técnicos

| Tema | Estándar |
|---|---|
| Lenguaje | Python 3.11+ |
| Orquestación | LangGraph `StateGraph` explícito con checkpointer |
| Modelo | `gpt-4.1-mini` (configurable por `OPENAI_MODEL`), temperature 0 |
| Herramientas de negocio | Servidor MCP; toda tool recibe `tenant_id` |
| Persistencia | SQLite en local; PostgreSQL en el despliegue |
| Interfaz | Streamlit |
| Pruebas | pytest; cada criterio de aceptación tiene al menos un test |
| Control de versiones | Un commit por tarea, con el ID de la tarea (`T-2xx`) |

## 4. Fuera de alcance (Iteración 2)

- Autenticación institucional real (SSO de la universidad).
- Envío real de correos (las notificaciones siguen simuladas).
- Integración con el sistema académico oficial de notas.

## 5. Gobernanza

- **Quién aprueba:** el equipo revisa y firma la spec y el plan antes de
  programar. Los cambios a esta constitución requieren acuerdo de todo el
  equipo.
- **Cómo se valida:** `docs/iteracion-2/validacion.md` relaciona cada criterio
  de aceptación con su test y su resultado.
- **Responsable de negocio:** coordinación académica de la escuela (tenant
  piloto `upao-isia`).