"""Tarifas por modelo y cálculo de costo por invocación (Sesión 13).

Las tarifas cambian: verifíquelas en la página oficial de precios de OpenAI
y, si difieren, ajústelas aquí o con PRECIO_ENTRADA_1M / PRECIO_SALIDA_1M.
Valores en USD por millón de tokens (entrada, salida).
"""
import os

TARIFAS_USD_1M = {
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1-nano": (0.10, 0.40),
    "gpt-4.1": (2.00, 8.00),
    "gpt-4o-mini": (0.15, 0.60),
}


def tarifa(modelo: str) -> tuple[float, float]:
    entrada, salida = os.getenv("PRECIO_ENTRADA_1M"), os.getenv("PRECIO_SALIDA_1M")
    if entrada and salida:
        return float(entrada), float(salida)
    for nombre, valores in TARIFAS_USD_1M.items():
        if modelo.startswith(nombre):
            return valores
    return TARIFAS_USD_1M["gpt-4.1-mini"]


def costo_usd(modelo: str, input_tokens: int, output_tokens: int) -> float:
    entrada, salida = tarifa(modelo)
    return input_tokens / 1_000_000 * entrada + output_tokens / 1_000_000 * salida
