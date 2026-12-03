"""Fábrica de modelos y medición de tokens por llamada.

- Un modelo por rol (palanca FinOps de la Sesión 13): cada rol puede usar un
  modelo distinto con OPENAI_MODEL_<ROL>; si no se define, usa OPENAI_MODEL.
- Cada invocación devuelve su consumo de tokens para atribuir el costo por
  subagente y por tenant.
"""
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

MODELO_POR_DEFECTO = "gpt-4.1-mini"


def nombre_modelo(rol: str | None = None) -> str:
    if rol:
        especifico = os.getenv(f"OPENAI_MODEL_{rol.upper()}")
        if especifico:
            return especifico
    return os.getenv("OPENAI_MODEL", MODELO_POR_DEFECTO)


def obtener_modelo(rol: str | None = None):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or api_key == "coloca_aqui_tu_api_key":
        raise ValueError("Configura OPENAI_API_KEY en el archivo .env")

    return ChatOpenAI(
        model=nombre_modelo(rol),
        temperature=0,
        api_key=api_key,
        timeout=60,
        max_retries=2,
    )


def _uso(mensaje, nodo: str, rol: str | None) -> dict:
    metadatos = getattr(mensaje, "usage_metadata", None) or {}
    return {
        "nodo": nodo,
        "modelo": nombre_modelo(rol),
        "input_tokens": int(metadatos.get("input_tokens", 0)),
        "output_tokens": int(metadatos.get("output_tokens", 0)),
    }


def invocar_estructurado(esquema, instruccion: str, contenido: str, *, nodo: str, rol: str | None = None):
    """Invoca el modelo con salida estructurada (Pydantic) y mide tokens.

    Devuelve (resultado_dict, uso_dict).
    """
    cadena = obtener_modelo(rol).with_structured_output(
        esquema, method="json_schema", include_raw=True
    )
    respuesta = cadena.invoke([("system", instruccion), ("human", contenido)])
    if respuesta.get("parsing_error") or respuesta.get("parsed") is None:
        raise ValueError(f"Salida inválida del modelo en el nodo {nodo}")
    return respuesta["parsed"].model_dump(), _uso(respuesta["raw"], nodo, rol)


def invocar_texto(instruccion: str, contenido: str, *, nodo: str, rol: str | None = None):
    """Invoca el modelo con salida de texto libre y mide tokens."""
    mensaje = obtener_modelo(rol).invoke([("system", instruccion), ("human", contenido)])
    return str(mensaje.content).strip(), _uso(mensaje, nodo, rol)


def delimitar(etiqueta: str, texto: str) -> str:
    """Delimitación estructural (Sesión 11): el texto del usuario es DATO.

    Se eliminan las etiquetas que el usuario pudiera escribir para cerrar el
    bloque antes de tiempo (inyección por cierre de etiqueta).
    """
    limpio = (texto or "").replace(f"<{etiqueta}>", "").replace(f"</{etiqueta}>", "")
    return f"<{etiqueta}>\n{limpio.strip()}\n</{etiqueta}>"
