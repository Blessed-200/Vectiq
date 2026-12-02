# Sombra individual (R1, R2, R3, R4, R5, R7, R10, R12, R13, R37)

**Qué es.** Diez reglas minadas en la investigación VQD, seguidas **cada una por separado** en papel, con la cuota real que ofrece la casa en el instante en que la regla se cumple. **Nunca envía nada a Telegram** y no toca ST3, ST5 ni ST0. Sirve para comprobar con cuota real si lo que se vio en la cinta se sostiene antes de poner dinero.

**Dónde se ve.** En la página, enlace «Individuales (sombra)» (`sombra.html`), separado de la sección combinada (que es solo ST3 + ST5 + ST0).

**Cómo decide.** Idéntico a la investigación (comprobado repitiendo la cinta del 22/10 al 26/11: 23 mil partidos, las 10 reglas apuestan en el mismo partido, con la misma línea y cuota en el 100 % de los casos):
- Cada partido Masters se evalúa una vez por etapa (antes del 1.er set, tras el 1.º, 2.º…), en el primer instante ejecutable (como máximo 4 puntos jugados del set en curso).
- Dentro de un instante se prueban los rungos de la línea más baja a la más alta, primero Under y luego Over; la primera fila que cumple todas las condiciones de la regla es la apuesta. Una apuesta por partido y regla.
- Varias reglas usan un rating de jugadores propio (`ps_*`): media ponderada (vida media 5 días) de «total final − centro de la escalera al inicio del partido». **No** es el rating de `players.py`; no se mezclan.
- Otras usan el modelo Markov (`markov.py`, mejor de 7) y la forma de la escalera.
- **Importante:** varias reglas también apuestan al Over (R5 ~21 %, R7 ~26 %, R37 ~20 %, R10 ~13 %, R3/R13 ~8 %, R12 ~4 %); R1, R2 y R4 solo Under.

**Aislamiento.** Archivo propio (`sombra.sqlite`, release `ledger`), cada llamada del colector va en `try/except`, y se apaga con `VECTIQ_SOMBRA=0`. Las pruebas (`tests/test_sombra.py`) comprueban que las alertas y el libro de ST0 son idénticos con la sombra encendida, apagada o rota.

**Arranque.** `sombra_seed.json` trae los ratings de jugadores calculados con la cinta hasta el 26/11 09:44 UTC; sin ellos las reglas con rating no dispararían durante días.

**Criterio de revisión (7 días).** Se descarta la regla que quede negativa con volumen suficiente o por debajo de la mitad de su ROI de confirmación. Registro de las carteras: `docs/CARTERAS_VQC.md`.

## Revisión intermedia (02/12, 5,6 días de sombra)

Solo lectura: no se cambió nada en vivo. La decisión formal sigue siendo el 04/12. Libros descargados el 02/12 01:08 UTC; ventana 27/11 09:50 → 02/12 01:02 UTC. Resultado unitario por apuesta (W = cuota−1, L = −1, V = 0).

**Comprobaciones de integridad.** Recalculando W/L con `final_total` y la línea: 0 discrepancias en 1.337 apuestas liquidadas, 0 empates exactos. Los finales coinciden en el 100 % con los de `calibra.sqlite` (1.178 de 1.337 comparables). 20 apuestas anuladas (R3 9, R12 5, R4 4, R1 2): probablemente partidos largos; contadas como pérdida el ROI baja (R3 39,1→28,3; R4 51,7→44,0).

**ROI por regla (unitario, apuestas liquidadas) frente a su confirmación.**

| Regla | n | ROI | Confirm. | Retención | ROI sin alerta real* |
|---|---|---|---|---|---|
| R1 | 66 | +58,3 % | 43,6 | 1,34 | +18 (n 27) |
| R2 | 23 | +39,8 % (IC incluye 0) | 42,5 | 0,94 | −30 (n 9) |
| R3 | 107 | +39,1 % | 43,2 | 0,91 | +16 (n 23) |
| R4 | 75 | +51,7 % | 35,8 | 1,44 | +15 (n 25) |
| R5 | 220 | +28,2 % | 29,7 | 0,95 | +15 (n 65) |
| R7 | 180 | +33,2 % | 28,5 | 1,16 | +19 (n 60) |
| R10 | 126 | +29,6 % | 30,2 | 0,98 | +4 (n 39) |
| R12 | 238 | +19,6 % | 29,5 | 0,66 | +26 (n 51) |
| R13 | 271 | +24,4 % | 29,2 | 0,84 | +20 (n 74) |
| R37 | 31 | +56,2 % | 29,9 | 1,88 | +80 (n 8) |

\* ROI de las apuestas de la regla en partidos donde **no** salió ninguna alerta real (ST3/ST5/ST0). Las 10 reglas están en positivo, ninguna bajo la mitad de su confirmación, y casi todos los días en positivo. Retenciones por encima de la típica (0,68-0,73): la racha del mercado también favorece a las alertas reales (ROI 17-20 % en la ventana), así que no se lee como mejora real de las reglas.

**Solape con alertas reales.** 437 de 646 partidos con apuesta de sombra tuvieron alguna alerta real (59-79 % por regla, mismo lado casi siempre; contrario solo R5 13 %, R7 9 %). El ROI de las apuestas de R1, R2, R3, R4 y R10 es mucho mayor cuando coincide con una alerta real que cuando no (p. ej. R1 84 vs 18; R10 41 vs 4; R2 85 vs −30): gran parte de su rendimiento es la misma señal que ya cobran las alertas. R5, R7, R12 y R13 rinden parecido con y sin alerta real: aportan diversificación genuina (y son las de más volumen).

**Correlación (bloques de 6 h, solo 20 bloques → ruido).** Altas entre reglas: R1-R4 0,74, R1-R10 0,70, R12-R13 0,65, R5-R12 0,61, R5-R13 0,57. R3, R5, R7, R12, R13 casi no correlacionan con ST3 (−0,05 a 0,08). R37-ST5 0,75. Con ST0: R4 0,56, R1 0,41.

**¿Ayuda al tamaño y al drawdown?**
1. *Sumar reglas al trío (aditivo, % de la banca inicial, tope 0,5 por partido repetido, 45 min de retraso de cobro):* la máxima caída no empeora (−8,5 puntos en el trío; −7,9 a −9,0 con cada regla añadida a 0,5 %); mejoran ganancia y ratio ganancia/caída (22,0 → 23-27). Diferencias pequeñas, dentro del ruido de 5,6 días. Mayor mejora de caída: R3 (−7,9), R7 (−8,2), R10 (−8,3). Empeora: R12 (−9,0), 10 reglas a 0,3 % (−9,0). Cartera 2 a 1,15 %: caída −12,9 (más agresiva).
2. *Alertas reales con ≥2 reglas ya disparadas en ese partido y lado cuando salió la alerta:* ROI +50,5 puntos mayor que las alertas sin reglas (IC 95 % por bloques de 6 h [+27,6, +74,6]; n=108 frente a 1.495). Por tramos: 0 reglas +14,4 % (n 1.495), 1 regla +31 % (125), 2 reglas +29,5 % (47), 3+ reglas +92 % (61, acierto 93 %). Solo el 40 % de las coincidencias ya estaban disparadas al salir la alerta (el resto salta después y no sirve para dimensionar; mirarlo con el futuro inflaría el efecto: 0→3+ reglas daba +3 % → +76 %).
3. *Tamaño condicionado probado (solo 3 variantes, a posteriori):* ×0,6/1/1,4/1,8 según 0/1/2/3+ reglas: caída −8,5 → −5,2, ganancia −13 %, ganancia/caída 22 → 31. ×0,8/1/1,2/1,5: caída −6,7, ganancia −5 %. Hipótesis para 04/12, **no** para activar antes: es una combinación de dos señales correlacionadas, el parámetro lo elegí mirando estos mismos días y las reglas solo se conocen en ~40 % de los casos a tiempo.

**Límites.** 5,6 días; reglas correlacionadas (no son 10 evidencias independientes); R2 (n 23) y R37 (n 31) y R1 (n 66) con muy poco volumen; el resultado absoluto de la simulación (todas las alertas a % plano de la banca) es teórico: no refleja topes de la casa, alertas no ejecutadas ni la banca real; solo sirven las comparaciones relativas.

**Veredicto provisional.** Ninguna regla se descarta con estos datos. Más sólidas por volumen y estabilidad: R5, R7, R13, R3. Prometedoras pero con poco volumen o muy solapadas con las alertas: R1, R4, R2, R37, R10. La más floja: R12 (retención 0,66, la menor, y la que más empeora la caída). Decisión formal el 04/12 con el criterio ya escrito.
