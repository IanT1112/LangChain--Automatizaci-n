"""Configuración común de pruebas: sin trazas a LangSmith (usan modelos falsos)."""
import os

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
