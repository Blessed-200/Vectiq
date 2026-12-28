# Fase 1 — Causas de misses ST0

**Veredicto: BLOCKED_INCONCLUSIVE**

La fase 1 no puede decidir: falta precisión de muestra o hay buckets sin cotización/CLV reconstruible. No se autoriza modelar aún.

Ventana Cuba: 2026-11-23 a 2026-12-21 (29 días completos). Universo observado: 12,784 partidos; cinta emparejada: 12,590; ST0 emparejadas: 4,407.

Ganadoras de la línea objetivo: 6,286; capturadas por ST0: 2,235; omitidas: 4,051.

El EV se calcula sobre **todas** las omitidas de cada causa (ganadoras y perdedoras). Calcularlo solo en las ganadoras daría 100% de acierto por construcción.

| Bucket | N omitidas | Ganadoras omitidas | Cuota media | Under real | EV | IC95% EV (bootstrap por día) | CLV medio |
|---|---:|---:|---:|---:|---:|---:|---:|
| B1_precio_bajo | 4189 (4189 con precio) | 2043 | +2.022 | +48.771% | -1.379% | [-4.164%, +1.091%] | +0.003 pp |
| B2_rating_filtro | 2088 (2088 con precio) | 980 | +2.151 | +46.935% | +0.937% | [-3.408%, +5.335%] | +0.067 pp |
| B3_sin_linea | 123 (0 con precio) | 57 | — | — | — | [—, —] | — pp |
| B4_timing | 1892 (0 con precio) | 931 | — | — | — | [—, —] | — pp |
| B5_otro | 85 (85 con precio) | 40 | +2.150 | +47.059% | +1.167% | [-22.673%, +25.331%] | +0.073 pp |

## Diagnóstico

Replay ST0: 3349/3369 señales reconstruidas coincidieron con el ledger por línea y cuota (tolerancia $0.03). Las diferencias entre el replay y el ledger se reportan como diagnóstico; no se reclasifican silenciosamente.

El CLV de los misses es contrafactual, no precio ejecutado: primera cotización prepartido disponible frente a la última del mismo peldaño.

## Veredicto sobre el rediseño

Buckets con evidencia de oportunidad (EV > 0 y límite inferior IC95% > 0): ninguno.
No iniciar Fase 2: el criterio preregistrado no se ha cumplido.

## Clasificaciones B5

- había señal elegible pero falta el registro ST0: 85

## Siguiente comando ejecutable

```bash
PYTHONPATH=src python -m pytest -q
```
