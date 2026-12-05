# Sombra individual (R1, R2, R3, R4, R5, R7, R10, R12, R13, R37)

**Qué es.** Diez reglas minadas en la investigación VQD, seguidas **cada una por separado** en papel, con la cuota real que ofrece la casa en el instante en que la regla se cumple. **Las reglas por separado nunca envían nada a Telegram** y no tocan ST3, ST5 ni ST0 (desde el 03/12 existe además la *conjunta*, abajo, que sí avisa cuando una regla coincide con otra estrategia). Sirve para comprobar con cuota real si lo que se vio en la cinta se sostiene antes de poner dinero.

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


## Revisión del 03/12 (6,3 días de sombra) y conjunta (`stc`)

Libros del 03/12 14:16 UTC; 1.825 apuestas liquidadas, 0 incoherencias W/L; 28 anuladas (V) y 6 abiertas. Fases: «A» = 27/11 → 02/12 01:02 UTC (la revisión del 02/12) y «B» = lo que llegó después (ciego nuevo, ~1,5 días). Scripts: `tools/research/conjunta_03_12/`.

**ROI por regla y fase (unitario).**

| Regla | n | ROI todo | IC95 días | Conf. | Ciego 24 h | ROI A | ROI B (n) | Racha − obs / p95 | Caída u | Días + |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | 94 | +53,4 | 31…78 | 43,6 | 58,3 | 58,3 | +42,0 (28) | 3 / 5 | −3,8 | 7/7 |
| R2 | 38 | +44,3 | 14…76 | 42,5 | 39,8 | 39,8 | +51,2 (15) | 4 / 5 | −4,0 | 6/7 |
| R3 | 148 | +37,0 | 22…53 | 43,2 | 39,1 | 39,1 | +31,4 (41) | 4 / 7 | −6,8 | 7/7 |
| R4 | 104 | +52,5 | 40…66 | 35,8 | 51,7 | 51,7 | +54,4 (29) | 3 / 5 | −4,8 | 7/7 |
| R5 | 287 | +21,2 | 12…30 | 29,7 | 28,2 | 28,2 | **−1,4 (67)** | 6 / 9 | −7,8 | 6/7 |
| R7 | 251 | +28,1 | 20…35 | 28,5 | 33,2 | 33,2 | +15,4 (71) | 6 / 8 | −7,9 | 7/8 |
| R10 | 185 | +26,0 | 16…39 | 30,2 | 29,6 | 29,6 | +18,2 (59) | 5 / 8 | −6,0 | 7/7 |
| R12 | 313 | +14,6 | 7…21 | 29,5 | 19,6 | 19,6 | **−1,3 (75)** | 8 / 10 | −8,7 | 6/7 |
| R13 | 351 | +22,0 | 15…32 | 29,2 | 24,4 | 24,0 | +15,2 (79) | 5 / 9 | −9,2 | 8/8 |
| R37 | 54 | +52,1 | 38…64 | 29,9 | 56,2 | 56,2 | +46,4 (23) | 3 / 5 | −3,0 | 7/7 |

(Racha p95 = racha de pérdidas que se superaría solo el 5 % de las veces con ese acierto y ese n, por simulación.) Ninguna racha observada supera ese p95 (la de R12, 8 seguidas, es la más cercana). Ninguna regla ha tenido más de 1 día negativo en 7.

**Lo que cambió en B.** R5 (−1,4 %) y R12 (−1,3 %) cayeron a cero; están bajo la mitad de su ROI de confirmación solo en B, no en el total (R5 +21,2 frente a 29,7; R12 +14,6 frente a 29,5). Fue un día malo general: el 02/12 ST3 +8 %, ST5 0 %, ST0 +20 %; ST5 real en B +1,1 % (antes +19). Las ligas débiles en B fueron Polonia (+1 %), Super League (−3 %) y España (−47 %, n 16); Rusia +27 %. Las etapas de R5/R12 con set 2 y 3 fueron las negativas. Con 1,5 días y 67-75 apuestas es ruido compatible, pero no lo ignoro: ambas reciben el peso más bajo en la conjunta y se revisan el 04/12 con el criterio de siempre.

**Calibración.** El acierto supera al implícito de la cuota en todas las reglas en A (+9 a +27 puntos); en B persiste en todas salvo R5 (−0,6) y R12 (−1,1).

**Solape con alertas reales y confluencia.** Apuestas de sombra con alerta real ya emitida: +32,0 % (1.278); sin alerta real en el partido: +17,5 % (519); incrementales (primera regla de cada partido sin alerta real): 281 partidos, +10,6 %. Dentro de las reglas, el ROI crece con el número de estrategias que coinciden (c = la propia apuesta + las otras estrategias, reales o reglas, en el mismo partido y lado hasta 60 s después): c=1 +6,3 % (n 266) | c=2 +24,2 (393) | c=3 +28,4 (381) | c=4 +36,1 (407) | c≥5 +37,1 (378). Por fase A/B: c=1 +7,7/+2,8; c=2 +27,0/+15,8; c=3 +30,2/+24,0; c≥4 +41/+22..24. Las alertas reales siguen la misma escalera (c=1 +13,2; c=2 +23,7; c=3 +24,8; c=4 +51; c≥5 +60,7). Una regla sola casi no vale; respaldada, sí. Entre reglas, a igual c≥2 sí difieren (permutación p = 0,03): R1 +67, R4 +56, R37 +54, R2 +48, R7 +39, R3 +37, R10 +36, R13 +24, R5 +21, R12 +16 (c=1: no difieren, p = 0,53).

**Conjunta (activa desde el 03/12).** Alerta 🟤 por Telegram a los usuarios cuando una apuesta de sombra tiene c ≥ 2 al abrirse (🟡 ya es el PREPÁRATE). Las reglas que califican juntas en el mismo partido y lado salen en UNA alerta: línea y cuota de la regla de mayor peso, stake = suma de los stakes (probado el 03/12: misma ganancia extra, 193 frente a 191, e idéntica caída, con 142 alertas al día en lugar de 247 y racha de pérdidas de la conjunta de 11 en lugar de 14). Stake de cada regla = 0,4 % de la banca × peso (R1 1,47 · R4 1,33 · R37 1,19 · R2 1,08 · R7 1,06 · R3 1,01 · R10 0,98 · R13 0,72 · R5 0,65 · R12 0,52: ROI con c≥2 encogido hacia la media con n/(n+55)). Sin ajuste por jugadores ni tope por partido repetido (como en la simulación que la dimensionó); el freno de cartera sí aplica. Pausa propia (calibrada, ver abajo): ROI de las últimas 500 alertas < −5 % o pérdida del día > 10 % de la banca. Interruptor: `VECTIQ_STC=0` (o quitar `stc` de `VECTIQ_ALERTS`); base `VECTIQ_STC_PCT`. Las alertas reales no cambian.
- *Simulación (aditiva, % banca, cobro 45 min):* trío 243,6 → trío + conjunta (pesos, 0,5 %) +239 de ganancia extra con caída −8,5 → −12,0 en 6,3 días; ROI de la exposición añadida +36 % (A +39; B +27). Pesos ajustados solo con A, probados en B: ROI incremental +25,6 % frente a +21,5 % con pesos planos. Una sola alerta por partido perdía el 60 % de la ganancia; tope de 1 % por partido también (−35 % de ganancia por −15 % de caída).
- *Riesgo a 30 días (remuestreo de bloques de 6 h, con rebaja prudente: reglas −32 % de ROI y −3 puntos por apuesta, reales −3 puntos):* trío solo: caída mediana 13,7 %, cola del 5 % 16,9 %, ganancia 924; trío + conjunta a 0,4 %: 15,0 % / 16,7 % / 1.486 (+61 %). A 0,5 % la cola sube a 18,2 %.
- *Validación del código:* repetida sobre los libros reales, `conjunta.py` da 1.560 apuestas con c≥2 liquidadas (simulación 1.559) y ROI 31,5 % (31,4 %).
- *Límites:* 6,3 días; pesos y umbral c≥2 elegidos mirando estos mismos datos (solo dos parámetros; el peso fue validado A→B); las reglas están correlacionadas; el rendimiento absoluto en % de banca es teórico (supone jugar todas a la cuota registrada: topes de la casa, latencia y alertas no ejecutadas lo reducen). Cada alerta lleva «mín» = cuota − 0,05.
- *Revisión formal el 04/12:* con las alertas que la conjunta envíe desde su arranque (tabla `conj` de sombra.sqlite; resultado por join con `bets`): mantener si el ROI por alerta es ≥ 0 con IC95 por días, y comparar con la simulación; reducir pesos de R5/R12 a 0 si siguen en cero.

### Prueba de la configuración de la conjunta (03/12, tras la pregunta «¿las 10 por ponerlas?»)
Volumen: alertas reales (ST3+ST5+ST0) ~370 al día (días completos 325–434); la conjunta añade ~246 al día (216–286): ~59 en partidos sin alerta real (23 partidos distintos al día, ROI +27 %) y ~187 en partidos que ya tienen alerta real (ROI +35 %). Total ~615 al día (+66 %). El ROI de las reglas con respaldo no prueba que «las R sean mejores que las ST»: ST3 +18,4 %, ST5 +15,1 %, ST0 +18,7 %; las reglas solas +6,3 %; y las propias ST rinden +29,4 % cuando una regla coincide frente a +13,2 % cuando no. Parte de la ventaja es «partido bueno» que todas detectan.

Subconjuntos y pesos, deja-un-día-fuera (7 días; pesos/subconjunto elegidos con los otros 6 y aplicados al día omitido; base 0,4 %; ganancia extra y caída de la cartera trío + conjunta; trío solo: ganancia 247,7, caída −8,5, ganancia/caída 29,1):

| Política | Alertas | Ganancia extra | ROI extra | Caída cartera | Gan/caída |
|---|---|---|---|---|---|
| 10 reglas planas | 1.557 | 195 | +31,4 % | −12,4 | 35,9 |
| **10 reglas con pesos encogidos (en vivo)** | 1.557 | **219** | +35,2 % | −11,8 | **39,5** |
| mejores 3 por ROI de entrenamiento | 210 | 47 | +56,5 % | −8,5 | 34,7 |
| mejores 5 | 403 | 74 | +46,0 % | −9,6 | 33,5 |
| mejores 7 | 705 | 126 | +44,8 % | −10,2 | 36,7 |
| pesos optimizados (búsqueda por coordenadas, gan/caída) | 1.225 | 230 | +36,5 % | −13,6 | 35,1 |
| solo c ≥ 3, planas | 1.166 | 158 | +33,9 % | −11,3 | 36,1 |

Los pesos encogidos son los mejores fuera de muestra: elegir un subconjunto o optimizar los pesos no mejora y sobreajusta (la optimización añade caída). En muestra, el mejor subconjunto a posteriori (R1,R2,R3,R4,R7,R10,R13,R37; sin R5 ni R12) da gan/caída 40,0, igual que los pesos en vivo (~40), pero esa elección sale de mirar los mismos días. Ningún subconjunto dio a la vez más ganancia y menos caída que las 10 con pesos. Rachas de la corriente de la conjunta (en vivo, 7 días, 1.557 alertas): acierto 61 %, ROI +31,4 %, peor racha de pérdidas 14 alertas (varias en el mismo partido), mejor de aciertos 19, 0 días negativos; correlación diaria con el trío 0,66.

Frenos: el de cartera (`_book_brake`, caída de banca) y los de ST3 (KILL 150 alertas < −8 %, pausa a 30 % de caída) existían antes y se aplican igual. La pausa propia de la conjunta la escribí con un criterio de «3 sigma» sin probarla (100 alertas < −5 %, día −6 %): al probarla con remuestreo de bloques de 6 h se activaba en el 100 % de los meses simulados incluso con un borde real de +20 %, y estuvo a 0,1 punto de saltar con los datos reales (mínimo del ROI móvil −4,9 %). Corregida y calibrada: ventana de 300 alertas consolidadas < −5 % (falsa pausa 0 % con borde +20 %, 26 % con +10 %; detecta borde cero en una mediana de ~520 alertas ≈ 3,7 días) y tope diario 10 % de la banca (falsa pausa ≤ 1 % al día con borde +10..20 %, 6 % con borde cero, 28 % con −10 %). Es una calibración con 5 días de datos agrupados; revisar el 04/12.

Volumen por regla (6 días completos, apuestas en papel al día → alertas de la conjunta al día, antes de agrupar): R1 14,5→11,2 · R2 5,8→5,7 · R3 23,3→21,3 · R4 16,2→14,7 · R5 46,0→41,0 · R7 39,5→28,0 · R10 29,5→22,2 · R12 50,0→47,8 · R13 55,5→47,2 · R37 8,2→7,3; total 288→246 (quedan solo en papel 42). Agrupadas por partido-lado-instante: 142 al día. Las ST: 373 al día (ST0 216, ST3 102, ST5 55). Partidos distintos: la conjunta añade solo ~21 partidos nuevos al día (126 en 6 días: 1.774 → 1.900); casi todo es más dinero en partidos que ya tienen alerta.
Rachas de pérdidas seguidas (7 días, orden de aparición): ST3 6, ST5 6, ST0 8; trío mezclado 12 por alerta (10 partidos); conjunta sola 14 por alerta (6 partidos) → 11 con la agrupación; trío + conjunta 23 por alerta pero 10 partidos seguidos, igual que el trío solo.
Prueba de que las reglas son las minadas: la cinta del 22/10 al 26/11 reproduce las 10 reglas con la misma línea y cuota en el 100 % de los casos (ver arriba); los umbrales están en `RULES` de `signals/sombra.py`.

## Revisión del 04/12: el retroceso de la noche del 03/12 y la prueba del reparto de stakes

**Qué se vio.** La curva de ST3+ST5+ST0 (1 u por alerta) llegó a +72.4 u a las 02:28 UTC (22:28 Cuba) y cerró el día en +50.7 u (la página muestra +47.7 u con las abiertas aún sin liquidar). El dueño lo vio como retroceso «fuera de lo común» y sospechó de la conjunta.

**Qué pasó (datos reales del ledger, scripts c19–c23):**
* Pico 72.4 u → valle 50.7 u: caída de 21.8 u en 117 alertas (acierto 38.5 %, ROI −18.6 %). ST0 −15.1 u, ST3 −6.1, ST5 −0.6.
* El pico fue suerte alta: las primeras 238 alertas del día acertaron 61 % (ROI +30 % frente al ~+14 % normal). El día terminó en la media: ROI +14 %.
* **La conjunta no lo causó**: envió su primera alerta a las 06:00 UTC, 3.5 h después del pico. Antes de existir ella, las ST ya habían perdido 12.0 u (58 alertas, 38 % de acierto); con ella viva, 9.8 u (59 alertas, 39 %). Mismo comportamiento. El ritmo de alertas ST no cambió (la conjunta no puede bloquear alertas ST: se calcula después y es otro tipo).
* Es normal en tamaño: caída intradía máxima de los 31 días con datos = −25.3 u (26/11); −21.2 u (21/11); esta, −21.8 u; mediana ≈ −12 u. Tres de 31 días caen más de 21 u (≈10 %; un modelo de apuestas independientes daría 3 %: las caídas vienen agrupadas, cosa ya contada en el bootstrap de bloques). La ventana peor de 117 alertas en 31 días es −24.2 u.
* No hay patrón horario: el ROI histórico de las horas 03–09 UTC es +2 % a +27 % (todas positivas).
* **El freno de cartera funcionó como está diseñado**: la caída de la cartera simulada pasó del 20 % (el freno mide solo ST3/ST5/ST0 a stakes completos, sin tope por partido repetido) y a las 09:19 UTC bajó todos los stakes ×0.5 (por eso la alerta de la conjunta mostró 0.2 % en vez de 0.4 %). Se libera al recuperar hasta 10 %.

**Conjunta en vivo (las primeras 4 h):** 25 alertas enviadas, 18 liquidadas: 6 ganadas (33 %), ROI −27 %, −2.5 % de banca (caída 3.3 %). No es evidencia de nada: 18 alertas de 15 partidos, IC95 del ROI ≈ ±48 puntos, y cayeron en la misma racha mala de las ST (en esa ventana las ST hicieron ROI −16.5 %; la conjunta comparte partidos con las ST por construcción, correlación diaria 0.5–0.6 medida). Se verificó alerta por alerta que resultado y coincidencias (c) son correctos (c21). Su pausa propia exige 300 alertas con ROI < −5 % o un día de −10 % de banca; no se tocó. Revisión formal: sección A2 de `PLAN_04_12.md`.
Detalle a vigilar: las filas de c ≥ 4 son sobre todo R5/R7/R12/R13 apiladas en el mismo partido con líneas tardías (p. ej. «menos de 62.5–71.5»); en el análisis eran positivas, pero comparten partido y por eso pesan como un solo resultado.

**Infraestructura:** 6 de 65 despliegues de Pages desde el 01/12 fallaron con «Fetching artifact metadata failed» (error de GitHub, el siguiente despliegue sale bien); no tiene relación con las alertas.

### Reparto de stakes entre patas (ST3, ST5, ST0, conjunta) — resultado: se deja como está
* **Por cuota dentro de cada pata** (31 días, 7 912 alertas; c24): stake plano vs ∝1/(cuota−1) («misma ganancia al acertar») vs ∝(cuota−1). Diferencia en ganancia y caída < 2 % en las tres patas: las cuotas de cada pata están en un rango muy estrecho (ST3 1.9–2.3, ST0 2.1–2.3, ST5 1.6–1.9). No hay nada que ganar; se mantiene plano. (ROI por tramo de cuota: ST5 +7.7 % a 1.6–1.8 vs +17.1 % a 1.8–1.9, n=627/847, dentro del ruido.)
* **Multiplicadores por pata** (rejilla sobre bloques de 6 h con recorte prudente, c25–c26): el cociente ganancia/cola de caída casi no se mueve al cambiar una pata (ST0 ×1.5: +8 %; ST5 ×0.5: +7 %; ST3 ×1.25: −2 %). Al optimizar en una mitad de los días y probar en la otra, el «óptimo» salió PEOR que lo actual (gan 591 vs 813 y 350 vs 519): lo que se ve en muestra es ruido. Con la conjunta (solo 7 días de historia, c18) pasa lo mismo: mejoras de ~10 % con la misma cola que no resisten validación.
* **Decisión**: ST3 0.7 %, ST5 1.0 %, ST0 0.65 %, conjunta 0.4 % × peso. Sin cambios. Lo único con señal repetida en ambos tests es que ST5 es la pata más débil (más tiempo bajo el agua, ROI más bajo) y ST0 la más eficiente; reevaluar con más días en la revisión de ST (sección B del plan). Subir todo junto es escala (más ganancia y más caída en proporción), no optimización; el freno de cartera ya lo gestiona.
* **Atribución de la peor caída conjunta de la sombra** (30/11 05:35–06:16 UTC, c17): conjunta −3.56, ST0 −4.46, ST3 −2.1, ST5 −1.0 (% de banca). Las lagunas más largas son de ST5 (41 h) y ST3 (22 h); ST0 6.8 h, conjunta 9.3 h, todo junto 4.9 h: juntar patas acorta las lagunas.

## Revisión regla por regla del 05/12 (dueño pidió: ¿cuáles valen?, ¿se solapan?, ¿qué aporta la conjunta?)
Datos: 2233 apuestas liquidadas de las 10 reglas desde 27/11. "Ciego" = posterior al estudio (≥ 03/12 10:00 UTC): 500 apuestas, acierto 57 %, ROI +19.1 % (±9.1), +95 u.

| Regla | Todo (n / ROI) | 04/12 (n / ROI) | Ciego (n / ROI) |
|---|---|---|---|
| R1 | 102 / +53 % | 4 / +50 % | 15 / +64 % |
| R4 | 124 / +49 % | 11 / +24 % | 27 / +44 % |
| R13 | 432 / +24 % | 35 / +34 % | 98 / +35 % |
| R5 | 353 / +22 % | 30 / +35 % | 77 / +20 % |
| R12 | 390 / +17 % | 37 / +56 % (acierto 73 %) | 90 / +17 % |
| R10 | 224 / +22 % | 20 / 0 % | 47 / +14 % |
| R7 | 327 / +22 % | 37 / +8 % | 89 / −2 % |
| R3 | 183 / +28 % | 14 / −11 % | 43 / −1 % |
| R2 | 40 / +48 % | 1 | 5 |
| R37 | 58 / +45 % | 3 / −33 % | 9 / −6 % |
Ninguna regla se puede descartar con 40–90 apuestas ciegas (IC95 ≈ ±19 pts). R7 y R3 son las dudosas (ciego ≈ 0). El 73 % de R12 es de un día; su ROI largo es +17 %.

Escalera por nº de señales c: todo el periodo c=1 +8.8 %, c=2 +22.9 %, c=3 +26 %, c=4+ +34 %; solo ciego c=1 +16.2 %, c=2 +15.9 %, c=3 +16.7 %, c=4+ +24.8 % → el corte "c≥2" NO está validado fuera de muestra (la parte histórica está inflada por haber sido seleccionada).

Solapamiento / correlación de aciertos en el mismo partido+lado: media 0.80 (misma línea 1.00, distinta línea 0.70). Dos bloques: {R5,R12,R13,R7} (R5–R12 0.97) y {R1,R3,R4,R10,R37,R2} (R1–R4 1.00, R3–R4 0.87); ST3/ST5/ST0 entre sí 0.87–0.90. Diversificadores reales: R12/R5/R13 vs ST0 (0.42–0.56) y R12 vs R1/R2/R4 en diario (correlación negativa). R1/R3/R4/R10 con ST3 diario 0.75–0.86.

Esquemas (aditivo %banca, 8.1 días, sin recorte / prudente / caída máx. prudente): A cada R sola 274 alertas/día +220 % / +30 / −16.1; C solo si coincide 231/día +210 % / +46.5 / −13.1; B conjunta agrupada 101/día +238 % / +69.9 / −12.4; D todo agrupado 138/día +253 % / +57.5 / −14.5. Ciego (2.1 d): A +32.7 % (prudente −6.0), B +35.0 % (prudente +2.6, caída −6.7). Conclusión: agrupar por partido+lado gana igual o más con menos caída y menos de la mitad de alertas; no se desagrupa. Pendiente: validar el corte c≥2 con ≥300 alertas liquidadas de la conjunta (docs/PLAN_04_12.md).
