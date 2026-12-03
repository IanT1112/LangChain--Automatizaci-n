# Resumen del modelo de costos (Sesión 13)

Valores calculados con los supuestos de `TCO_ROI_VAN.xlsx` (hoja *Supuestos*). El costo del modelo es **medido**; volúmenes, tiempos y costo por hora son **supuestos a validar** con la escuela.

## Costo por invocación (medido)

- Trámite (orquestador + clasificador + validador): **US$ 0.00114**
- Consulta de estado (orquestador + consultor): **US$ 0.00052**
- Costo anual del modelo para el tenant piloto: **US$ 6.84**

## TCO a tres años

| Capa | Año 1 | Año 2 | Año 3 |
|---|---|---|---|
| Implementación (única) | US$ 2,855 | - | - |
| Plataforma y modelo | US$ 247 | US$ 247 | US$ 247 |
| Operación continua | US$ 714 | US$ 714 | US$ 714 |
| **Total** | **US$ 3,816** | **US$ 961** | **US$ 961** |

TCO a tres años: **US$ 5,738**. La plataforma (modelo + hosting) es el 13% del total; el resto es trabajo de personas.

## Beneficio y retorno (tenant piloto, recuperación 50%)

- Beneficio bruto: US$ 5,417 / año · beneficio neto: **US$ 2,708 / año**
- ROI año 1: **-29.0%** · ROI año 2: **181.9%**
- Recuperación: **19.6 meses** · VAN 3 años (12%): **US$ 1,342**

## Sensibilidad (factor de recuperación)

| Escenario | Beneficio neto | ROI año 1 | ROI año 2 | Recuperación | VAN 3 años |
|---|---|---|---|---|---|
| Conservador 30% | US$ 1,625 | -57.4% | 69.1% | 51.6 meses | US$ -1,260 |
| Base 50% | US$ 2,708 | -29.0% | 181.9% | 19.6 meses | US$ 1,342 |
| Optimista 65% | US$ 3,521 | -7.7% | 266.4% | 13.4 meses | US$ 3,294 |

## Escalado multi-tenant (justificación de la Iteración 2)

| Tenants | Beneficio neto | ROI año 1 | Recuperación | VAN 3 años |
|---|---|---|---|---|
| 1 | US$ 2,708 | -29.0% | 19.6 meses | US$ 1,342 |
| 2 | US$ 5,417 | 31.4% | 8.3 meses | US$ 7,204 |
| 3 | US$ 8,125 | 83.5% | 5.4 meses | US$ 13,065 |
| 4 | US$ 10,833 | 128.9% | 4.0 meses | US$ 18,927 |
| 5 | US$ 13,542 | 168.7% | 3.2 meses | US$ 24,788 |

## Escenario AWS (propuesta, no desplegada)

Factura mensual estimada: **US$ 52.67** (≈ US$ 632 / año) frente a US$ 20.57 / mes del escenario de producción ligera. Valores aproximados: confirmar en AWS Pricing Calculator.

## Conclusión honesta

Con una sola escuela, el año 1 no se paga: carga toda la implementación y el beneficio depende de que el tiempo liberado se reasigne de verdad. La inferencia es casi irrelevante en la factura (centavos por día); el proyecto se juega en las horas de personas. Por eso la Iteración 2 apuesta por el multi-tenant: cada escuela nueva aporta su beneficio con un costo marginal pequeño.
