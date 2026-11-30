# Estudio de jugadores (29/11/2026)

Pregunta: ¿puede una nota por jugador ordenar los partidos de Masters (cuáles terminan largos y cuáles cortos) más allá del error
fijo de la casa? Código reproducible: `tools/research/player_study.py` (pruebas: `tests/test_player_study.py`).

## Datos y método
11 854 partidos de Masters del 6 al 28/11 (ledgers `calibra` + `st2`), 3 % sin marcador final (excluidos). Objetivo: total final − centro
prepartido de la casa. Validación hacia adelante: la nota del día D se ajusta solo con días < D, y los rasgos de entrenamiento son
también «as of». Evaluación: Under en la línea principal prepartido de **todos** los partidos y sobre las apuestas reales de ST0/ST3/ST5.

## Qué se encontró
| Hallazgo | Cifra | Confianza |
|---|---|---|
| El total medio es 104,6 frente a un centro de 108,9; la desviación del total es 21 | −4,3 pts de sesgo | alta |
| Nota de jugadores (rating con memoria larga) predice el residuo | R² fuera de muestra ≈ 0,6 %; con línea y descanso ≈ 1,2 % | media (IC95 del 1,2 %: +0,5…+2,0 %) |
| Escalera de ROI del Under por quintil de nota (6 954 partidos) | **+11,8 % → −8,7 %**, repetida en las dos mitades | alta |
| Apuestas reales: cuartil de nota «larga» | ST3 −3,2 % frente a +15,0 %; ST5 +0,3 % frente a +12,6 %; ST0 +14,0 % frente a +15,9 % | media (ST0 sin señal) |
| La línea de la casa trae poca información propia: con centro < 108,2 el Under rinde −4,9 % (≥ 108,2: +4,8 %) | pendiente 0,35 pts de total por punto de línea | media |
| Calentamiento: primer partido del día / mucho descanso → más puntos | ≈ +1,3 pts, ΔR² 0,15 % (IC apenas > 0) | baja |
| Over | pierde en todos los quintiles, incluso el de totales más largos (−8,4 %) por el margen del 9,3 % | alta |

La nota nueva **no supera todavía al tilt actual** sobre las apuestas reales (mejora de ROI por redistribuir stake con C = 0,5: ST3 +3,3 frente a +3,3,
ST5 +2,6 frente a +1,7, ST0 +1,0 frente a +1,9, intervalos solapados). Con C = 0,8 y piso 0,2 sube ~+0,8 pts en ambas mitades: no basta para cambiar nada en vivo.

## Probado y descartado (no repetir sin un dato nuevo)
- Habilidad relativa por márgenes de los dos primeros sets (partidos igualados → más sets): ΔR² = 0.
- Puntos por set por jugador: ΔR² +0,06 % (ruido).
- Liga, hora del día, nº de partidos previos: ΔR² ≈ 0 una vez dentro rating, línea y descanso.
- Árbol de gradiente con todo: no mejora a la regresión lineal con 23 días.
- Over como estrategia: ver tabla.

## Qué no sabemos (límites)
23 días y un solo régimen; la memoria y el ridge del rating se eligieron mirando este mismo periodo (cuadrícula pequeña, óptimo en el borde: ridge más bajo y
memoria más larga siempre ayudaron); el 3 % censurado cambia el ROI absoluto en ≈ −0,3 pts; el ROI de la tabla es sobre la línea principal, no sobre lo que
apostó cada estrategia.

## Preinscripción para validar con días nuevos
Congelado en este commit. **Holdout: partidos desde el 29/11/2026 10:00 UTC** (después de la instantánea usada). Se evalúa a partir del 04/12 o con ≥ 1 200 apuestas
ST3+ST5, lo que ocurra último:

`python tools/research/player_study.py --ledger-dir <ledgers recién bajados> --eval-from 2026-11-30`

- **H1:** Q1 − Q5 del Under prepartido ≥ +10 pts y el IC95 de Q1 por encima de 0.
- **H2:** ST3+ST5, ROI del cuartil de nota alta ≥ 8 pts por debajo del resto.
- **H3:** Under con centro < 108,2 rinde ≥ 4 pts menos que con ≥ 108,2.
- **H4:** mejora de log-loss de añadir la nota a la probabilidad sin margen de la casa recalibrada con intercepto y pendiente ≥ +0,001 nats con el IC95 por encima de 0 (histórico: +0,0032 [+0,0011; +0,0053]).
- **Decisión:** si H1, H2 y H4 se cumplen, proponer tilt v2 (memoria larga, línea y descanso; C = 0,8, piso 0,2) frente al actual; si H2 falla, no se toca nada. Hasta
  entonces no se cambia ningún stake por esta vía.

## Siguiente fase (datos que faltan)
La cinta guarda cuotas 1x2, hándicap de puntos y marcador por sets de cada partido, pero las tablas actuales no los extraen. Con ellos se puede medir **cierre real del
partido** (quién gana y por cuánto) y probar la hipótesis «parejas igualadas → partidos largos» con la habilidad que ve el mercado, y el CLV de las alertas. Coste: leer ~1,6 GB de cinta
una vez y guardar una tabla `matches` derivada.
