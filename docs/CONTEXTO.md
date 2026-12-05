# VECTIQ · Contexto vigente (actualizado 27 nov 2026)

Fuente única para cualquier chat o agente nuevo. Si algo de aquí contradice un documento viejo (`docs/devin_*`, `HIPOTESIS.md`, etc.), **manda este**. Lo histórico se conserva solo como registro.

## 1. Qué es y para quién
Operación de apuestas Masters (tenis de mesa, mejor de 7) sobre el **total del partido (Under/Over)** en Betwinner. El dueño habla español, no es técnico y quiere lenguaje llano, honestidad y decisiones basadas en matemática. Tres personas usan el mismo sistema con cuentas separadas (el dueño, su esposa y su cuñado); la cuota es la misma. El sistema graba la cinta completa de la casa, calcula señales, las manda por Telegram y publica un panel en GitHub Pages.

## 2. En producción (no tocar sin pruebas)
| Estrategia | Qué hace | Stake |
|---|---|---|
| **ST3** | Under tras el set 1, rungo bajo, modelo Markov | 0,7 % de la banca por alerta (antes 1,0 %) |
| **ST5** | Under tras 2 sets completos, valor 15–30 % de EV, aparece ~78 s después del set | 1,0 % |
| **ST0** | Prepartido, Under | 0,65 % (antes 0,45 %) |

- **Desde el 28/11** el stake base es ST3 0,7 % · ST5 1,0 % · ST0 0,65 % (estudio a igual riesgo; ver «Estudio de pesos»). Variables: `VECTIQ_STAKE_PCT`, `VECTIQ_ST3_REL` (0,7), `VECTIQ_ST0_PCT` (0,0065).
- **Freno de cartera** (`signals/brake.py`, `VECTIQ_BOOK_BRAKE=0` lo apaga): un solo multiplicador 0,25–1 para las tres estrategias y todos los usuarios. Baja si el ROI ponderado reciente (vida media 120 h, prior 800 apuestas al +10 %) cae por debajo del +10 % esperado, y ×0,5 si la caída de la cartera llega al 20 % (se libera al 10 %). Antes los frenos graduales (evidencia/caída/vigilante CUSUM) no actuaban sobre el stake real en modo % de banca; solo los duros (caída 30 %, parada del día 15 %, ROI de las últimas 150 < −8 %). Recalcula cada 15 min y avisa en Telegram al activarse/liberarse.
- Stake dinámico: se recalcula cada hora o al moverse ±5 % la banca; mín. $1, máx. $3.000 (`notify/bankroll.py`). Frenos por caída en `signals/st3.py`/`collector.py`.
- Alertas por privado; el canal es panel (botones, resumen 6 AM Cuba). Los botones «aceptada / cuota menor / no llegué» **no son fiables** para saber ejecutabilidad.
- Día de apuestas en Cuba = 6 AM a 6 AM.

## 3. Sombra individual (desde 27/11 09:50 UTC)
Diez reglas minadas, en papel, **sin Telegram**, cada una por separado, con página propia `sombra.html`: **R1, R2, R3, R4, R5, R7, R10, R12, R13, R37** (`signals/sombra.py`, `docs/SOMBRA.md`). Se apaga con `VECTIQ_SOMBRA=0`.
- Archivadas (no se siguen): las otras 29 reglas (lista en `docs/CARTERAS_VQC.md`).
- **Decisión del dueño: 7 días de sombra sin cambios, revisión el 04/12.** Descartar la que quede negativa con volumen o por debajo de la mitad de su ROI de confirmación. Ninguna cartera está demostrada.
- R1, R2, R3, R4, R10 y R37 usan el rating de jugadores `ps_*` (propio, NO el ridge de `players.py`); R5, R7, R12 y R13 usan el modelo Markov y la forma de la escalera. R5, R7, R37 también apuestan Over a veces.
- Pendiente acordado: variante **R5b** (R5 solo en la línea más baja) como hipótesis a probar hacia adelante.

## 4. Qué se sabe de los datos (honestidad estadística)
- Cinta desde el **22/10/2026**. Las reglas R se **descubrieron** con 22/10–08/11, se confirmaron con 10–16/11 y se probaron en ciego 18–23/11; 24/11–26/11 09:36 UTC ya se usó para validar y elegir. **Todo ese tramo está contaminado.** El único ciego limpio es lo posterior al 26/11 09:36 UTC (la sombra). ST3/ST5/ST0 tampoco son ciegas en octubre.
- Retención típica de una regla minada: ~0,68–0,73 de su ROI de confirmación. Modo prudente: −32 % de ROI y −3 puntos por apuesta (ST: −3 puntos).
- Buscar todas las combinaciones (Colab, 29 estrategias) no encontró nada demostrable: la correlación entre el ranking de la búsqueda y el ciego fue +0,06. Las carteras 1–7 están en `docs/CARTERAS_VQC.md` solo como registro.
- El microscopio (línea, cuota, set, liga, hora, ratings) **no encontró zonas que valga la pena quitar en ST3, ST5 ni ST0**. Una pista débil en R5 (no apostar fuera de la línea más baja).
- El techo de horas en positivo es ~65 %; bloques de 6 h ~81 %; día ~94 %. «Todas las horas positivas» es imposible con este volumen.

## 5. Ejecución real (medido en la cinta, 6 días)
Porcentaje de alertas donde **la misma línea sigue ofrecida** pasados 10 / 30 / 60 / 120 s: ST5 76 / 50 / 37 / 23 % · ST3 92 / 82 / 74 / 22 % · ST0 98 / 95 / 93 / 88 %. ST5 necesita ~20–30 s. Llegar tarde cuesta poco en promedio (ROI a 60 s +8,0 % vs +8,6 % al instante) pero sí cuando la línea cae ≥10 puntos (13–22 % de los casos). No hay evidencia para una regla de «saltar si la línea bajó».
Desde este cambio se guarda `alert_timing` (detección y envío de cada alerta) para medir la latencia del bot.

## 6. Banca en Telegram
`/estado` muestra: saldo que escribiste, resultados liquidados, **en juego**, **disponible** (lo que debería marcar la casa si jugaste todas) y banca contando lo apostado. Antes mostraba solo saldo + resultados, que supera al saldo de la casa en el stake abierto (mediana ~3,7 % de la banca, hasta ~24 %). El tamaño de las alertas no cambió.
Cuenta cada alerta como jugada salvo «No llegué»: si no juegas alguna, `/banca <saldo>` reajusta.

## 7. Infraestructura
- `collector.yml`: recolector encadenado (~5,75 h por corrida); `publish` sube ledgers a la release `ledger` cada ~20 min; `pages.yml` construye el sitio. Los ledgers viajan entre corridas como assets (`st3/st5/st0/calibra/masters/sombra .sqlite`, `users.json`, `session.json`).
- **No leer ni exponer `users.json`** (datos personales).
- Tape por hora en la release `tape-YYYY-MM-DD`.
- El token de `gh` en el entorno de trabajo puede estar vencido: la API pública y `git push` funcionan.

## 8. Investigación (fuera del repo, en Colab/scratchpad)
Notebooks: VQD (descubrimiento), VQC (combinaciones, GPU), VQM (microscopio). Datos: `datos_cartera.npz`, `datos_micro.npz`. El PR #31 (borrador, solo `research/`, auditoría Fase 0 del 23/11) no es de este flujo; decidir si se fusiona como archivo o se cierra.

## 9. Cosas que NO hacer
- No confiar en los botones de Telegram para ejecutabilidad.
- No dimensionar con simulaciones aditivas: la banca es compuesta con recálculo horario.
- No elegir reglas «por ser las mejores» de un barrido: el barrido siempre encuentra algo perfecto en la muestra.
- No cambiar stakes/filtros de producción sin prueba y aviso. Publicar directo a `main` está autorizado por el dueño (27/11) **después de pruebas**, avisando de lo hecho.

## 10. Pendientes vivos
**Antes de actuar el 04/12 leer `docs/PLAN_04_12.md` (lista completa, comandos y criterios preinscritos).**
1. Revisión de la sombra el 04/12 (ver §3). 2. R5b. 3. Medir latencia de entrega con `alert_timing`. 4. Vigilar ST3 (ROI de los últimos 6 días +5,8 % vs +15 % acumulado). 5. PR #31. 6. Posibles mejoras de envío (conexión persistente, envío paralelo) tras medir.

## Hallazgos del 28/11 (ver también el chat)
- ROI unitario con alertas liquidadas (hasta 27/11 23:00 UTC): ST3 +12,4 % (n 3313, IC95 +8,8/+16,1), ST5 +12,4 % (n 1305, +7,7/+17,2), ST0 +16,6 % (n 908, +9,3/+23,6; solo 6 días, 22–27/11, los 6 positivos). La variación diaria coincide con la esperada por azar (sin agrupamiento).
- Brecha esposa/dueño: ella apuesta 0,5 plano (2,1–2,4 % de su banca en las tres), el bot da 1 %/1 %/0,45 %. Con las mismas alertas un stake plano pesa ~2,2× más a ST3/ST5 y ~5× más a ST0 en % de banca; en 26/11 (ST3 −20 u, ST0 +24 u) plano daba ≈ +1 USD y el bot ≈ −15 USD.
- Boletos del dueño (25–27/11, 150): línea y cuota idénticas a la alerta en ST0 90 %, ST3 82 %, ST5 24 % (en ST5 la escalera cambia); demora mediana alerta→boleto ~35 s; tomó ~60 % de las alertas en sus horas activas; sin diferencia demostrable entre lo tomado y lo no tomado.
- `alert_timing` no se llenaba (las alertas ya no llevan message_id de canal); corregido el 28/11 (commit 0d8c2db), datos desde la siguiente corrida.
- Telegram «serverless» (tgcloud): solo JavaScript en V8, sin npm, sin red salvo fetch del SDK; no sirve para este sistema (Python, modelo Markov, ledgers). Descartado.

## Estudio de pesos ST3/ST5/ST0 (28/11, aún NO aplicado)
- Rachas: dentro de cada estrategia son las normales por azar (prueba de rachas z = 0,1 / 0,9 / 0,8; racha máx. ST0 = 11 con orden de liquidación estimado). La racha «combinada» de 23 baja a 17 al contar un resultado por partido (varias alertas comparten partido). No hay evidencia de régimen.
- Correlación entre estrategias (bloques de 3 h): ST0–ST3 0,30, ST3–ST5 0,34, ST0–ST5 0,16.
- A igual riesgo que hoy (SD ≈ 6,1 % de banca por bloque de 3 h tomando todas las alertas), con ROI posterior ST3 12,0 / ST5 11,8 / ST0 13,8 %: stakes por alerta actuales 1/1/0,45 → Sharpe por bloque 0,637; parejo 0,76 c/u → 0,686; ST3 0,71 / ST5 1,0 / ST0 0,71 → 0,685; óptimo 0,54/0,90/0,86 → 0,693. Si ST0 cae a 8 %: parejo 0,534 (peor que hoy 0,548); ST3 0,71/ST5 1,0/ST0 0,71 → 0,544 (casi igual que hoy). Propuesta robusta: ST3 0,7 % · ST5 1,0 % · ST0 0,7 %. El stake se redondea a $0,5 y mín. $1 (`bankroll.stake_now`).
- Un optimizador sin encoger sobre solo 6 días pone 100 % en ST0: no confiar (sobreajuste a una racha de 6 días).
- Micro: ningún stake por apuesta (∝ EV, ∝ 1/(cuota−1), ∝ cuota) supera al plano de forma demostrable. Pista débil a seguir hacia adelante, sin aplicar: ST5 con EV 15–16 % (quintil bajo, n 266) ROI −0,5 % frente a +16 % el resto.

## Regla de jugadores (auditada 28/11)
- `signals/players.py` multiplica el stake (×0,4–1,6, media 1) según el rating de puntos de los jugadores. Reconstruida punto-en-el-tiempo con datos posteriores a su diseño (21/11→28/11, 2.225 alertas): ganancia extra +49 u (IC95 +12/+88) frente a stake plano; ST5 +19,5 u (IC +3,7/+34,8), ST3 +22,8 u (IC −1/+46), ST0 +6,9 u (no concluyente). ROI por quintil de multiplicador en ST3/ST5: ~0–4 % (m≈0,4) a ~23–25 % (m≈1,5); pendiente ROI ≈ −0,12 + 0,22·m (z=3). Fuerza actual ≈ óptima en Sharpe (k=1: 0,679; k=1,5: 0,681; k=2: 0,671). No tocar. Los multiplicadores de ST0 tienen media 1,14 (no se centran por estrategia).
- Pruebas de robustez de los pesos 0,7/1,0/0,7 vs 1/1/0,45 (22–28/11, con tilt): Sharpe 0,792 vs 0,674, dif +0,119 IC95 [+0,052, +0,200]; 1.ª mitad 0,835 vs 0,749, 2.ª mitad 0,679 vs 0,533; sin los dos mejores días de ST0 0,605 vs 0,553; con descuento de ejecución (−1/−3/−0,5 pts) 0,706 vs 0,590; sin tilt 0,722 vs 0,607. Exposición abierta simultánea (todas tomadas): mediana 3,9 %, p99 8,7 %, máx 11,5 % de la banca.
- Riesgo con todas las alertas tomadas y reinvirtiendo: sin ventaja real el bot pierde ~70 % en 60 días por arrastre de varianza → por eso el freno graduado. Calibración sobre 14–28/11: caída máx 18 %; el freno por ventaja cuesta ~6 % del crecimiento final y reduce la caída mediana en el escenario «ventaja desaparece» de 80 % a 41 %.

## Tope por partido y latencia (28/11)
- Alertas de ST3/ST5/ST0 sobre el mismo partido: 17 % de los partidos tienen 2–3; correlación de sus resultados 0,85 (817 pares). Desde el 28/11 la 2.ª y 3.ª alerta del mismo partido llevan stake ×0,5 (`VECTIQ_GAME_CAP`, 1 = apagado; `Collector._repeat_mult`). Con los datos de 22–28/11 el Sharpe por bloque sube de 0,769 a 0,828 (×0,6) y 0,857 (×0,4); se eligió 0,5 por teoría (con ρ=0,85 el segundo debería ser ~0,1–0,5 del primero) y no por optimizar seis días.
- Latencia del bot (tabla `alert_timing`, desde la corrida con 0d8c2db): detección→envío medio 1,6 s (ST5), 1,8 s (ST3), 2,3 s (ST0); máx. 5,4 / 4,8 / 16,4 s. La demora relevante es la humana (~35 s del aviso al boleto) y el movimiento de la línea, no el bot.
- Incidente 28/11: la corrida de las 12:38 UTC perdió el runner («hosted runner lost communication») y las alertas se detuvieron ≈16:00–18:19 UTC (≈2 h 20 min); el vigilante no arrancó otra porque la corrida muerta seguía «in_progress» hasta las 17:04. Pendiente (sin aplicar, riesgo de alertas duplicadas): que el vigilante use como latido la fecha del último ledger publicado (>50 min sin publicar = muerta).
- Ledgers de 28/11 ya usan los pesos 0,7/1,0/0,65 % y el freno de cartera (corrida desde las 18:19 UTC, commit 79c7c4c).

## Estudio de jugadores (29/11)
Detalle en `docs/ESTUDIO_JUGADORES.md`; código `tools/research/player_study.py`. Resumen: la nota de jugadores ordena los partidos (Under prepartido +11,8 % → −8,7 % por quintil,
hacia adelante), pero con R² ≈ 1 % y sin superar aún al tilt actual sobre las apuestas reales; Over no es rentable (margen 9,3 %); la línea baja (< 108,2) casi no tiene ventaja; el modelo
no ordena por EV (ST0 corr −0,02; ST5 sobreconfiado 66,3 % frente a 60,3 %). Validación preinscrita con días desde el 29/11 (revisar el 04/12). Sin cambios en vivo.

## Laboratorio externo y verificación (30/11)
`docs/LABORATORIO_CODEX.md`. Codex confirma los ROI de papel, la correlación entre estrategias y que el EV no ordena; su escenario clave: con la línea de la casa corregida del todo el Under queda en ≈ +0,4 % [−1,2; +1,9]. El stake actual está en la frontera y ninguna regla de tamaño domina. Mi nota de jugadores sí mejora a la casa recalibrada (log-loss +0,003) y contradice su «ningún modelo supera»; se decide con el holdout (H4 añadido a la preinscripción, `docs/ESTUDIO_JUGADORES.md`). El ZIP vive en la rama `vectiq-lab-2026-11-29-zip` (LFS), no en `main`.

## Exploración de patrones (30/11)
`docs/EXPLORACION_PATRONES.md`, código `tools/research/pattern_scan.py`. Un modelo de estado ordena las líneas (decil mejor +12,1 %, peor −6,6 %), pero dentro de ST0/ST3/ST5 no hay gradiente fiable: los patrones (primer set unilateral, 2-0, línea prepartido alta; brecha de nivel enorme sin ventaja) son lo que las estrategias ya filtran. Hallazgo de método: los finales ausentes de la cinta son largos (110,2 frente a 103,6); hay que recuperarlos del ledger. Preinscripción P1–P4 para el ciego del 04/12.

## Pruebas de capas nuevas y revisión del paquete «Nueva Continua» (02/12)

Solo análisis en una VM; nada aplicado en vivo ni en sombra. Datos: cinta del laboratorio (22/10–29/11) y libros del 02/12.

**Techo del total de puntos.** Desviación típica del total 21,4 pts; la línea previa explica el 0,2 % de su varianza. Simulación punto a punto a 7 sets: aun conociendo la fuerza exacta, la desviación sigue en ≈20,7; con el reparto de fuerza de la casa el oráculo explicaría 0,12 % (1,4 % con doble dispersión). Todas las variables disponibles juntas añaden +0,44 % antes del partido y +0,9/+1,6/+2,2 % tras 1/2/3 sets. Cada punto de ventaja sobre la línea vale ≈1,9 puntos de acierto (Φ(Δ/21)).

**Capas descartadas (validación adelantada, IC por días).** Ritmo del partido en juego (segundos por punto): sin mejora (13/21 días). Momentum entre puntos: P(mismo anotador) 49,8 % frente a 50,6 % esperado; sets ≈ puntos independientes. Elegir otro escalón de la línea: +4,0/+3,2/+3,8 % (bajo/centro/alto), sin diferencia. Seguidor adaptativo del sesgo por liga: no mejora al sesgo constante. EV de la casa: sin gradiente. Modelo con variables sobre toda la rejilla: cuarto alto +11,1 % frente a bajo −2,9 %, pero dentro de las alertas reales no ordena (Q1 +1 %, Q2 +19 %, Q3 +16 %, Q4 +7 %) y fuera de las alertas rinde +2,5 %: las alertas ya cobran esa ventaja. Único hueco a vigilar (post-hoc, n=204): Under tras 2 sets sin alerta real, ventaja>0,15, +18 %.

**Trampa de medición.** Las dos primeras semanas de la cinta tienen 14-15 % de partidos jugados sin final (los largos). Sin corregir, el Under en el centro parece rendir +15 % y «decaer»; con finales recuperados desde ledgers es +6-8 % estable (semanas 3-6). Cualquier ROI de un tramo sin finales recuperados puede inflarse 10-19 puntos.

**Nueva Continua (colaboradora, referencia main 0cbaccb).** El auditor reproduce las cifras (PASS) con las versiones exactas de requirements (con scikit-learn 1.9 falla por índices int64). Hallazgos propios: (1) el «BSS +8,9 % frente a la casa» es contra la casa sin recalibrar; frente a casa recalibrada +2,4 % [1,7; 3,0] en el tramo final y +0,5 % [−0,5; 1,6] en desarrollo; frente a la tasa de acierto previa por estrategia +2,0 % y +0,2 %. (2) El pronóstico compuesto no mejora a su propia p1 (+0,09 % [−0,5; 1,4]). (3) A igual capital +7,5 u (desarrollo) y +9,1 u (final) sobre el comparador; frente a barajar el cociente de tamaño p=0,06 y 0,18; mejora en 4/6 y 2/3 días: indistinguible del azar con 9 días. (4) La caída máxima mejora −7 % y −21 %, pero una variante sin probabilidad por ticket (solo prior + factor de exposición + suelo) logra igual caída: viene del freno de exposición, no de la predicción; el ROI sí depende de la p por ticket. (5) Variante «lite» (p1 + ancla + misma fórmula de importe) dio PnL ≥ la completa (221,8/180,6 frente a 210,6/167,9 u), elegida post-hoc entre 4. Conclusión: sombra sí, pero sin construir el trabajador pesado; criterios de gobernanza del paquete (30 jornadas, 3.000 W/L) razonables.

### Decisión sobre Nueva Continua y ajuste de memoria de jugadores (02/12)

Prueba propia con 7.043 alertas Under reales (04/11→02/12; 4.358 fuera de muestra en 15 días), modelo logístico por alerta (etapa, línea restante, cuota, marcador, centro prepartido, puntaje de jugadores as-of), validación adelantada, igual capital.
- **El tilt de jugadores que ya usa el bot funciona:** +80 u frente al stake plano con tope por partido (t=4,8); ROI por quintil del tilt 2,8 % → 28,1 %.
- **Nueva Continua no mejora a lo que hay:** su versión «lite» (p por alerta + freno) da 480-490 u frente a 494,6 del tilt vivo. El pronóstico mejora a la tasa previa por estrategia solo +0,2 % de Brier (IC −0,3/+0,7); los jugadores aportan +0,45 % [+0,10; +0,82] sobre el mismo modelo sin ellos. El freno de exposición no reduce la caída (−16,2 frente a −15,3). Multiplicar el tilt vivo por m(p) da +43,7 u pero con caída −14,7 → −16,0: a igual caída máxima el PnL es el mismo (495,6 frente a 494,6): es más riesgo, no más habilidad. **No se pone en sombra.**
- **Mejora real encontrada: memoria del tilt.** Con ~40 días de historia, la vida media de 5 días era ruido. 15 d frente a 5 d: +16,6 u, IC95 por días [+3,7; +29,7], 10/15 días, caída −14,3 → ≈−13,5, positivo en ambas mitades y con las dos definiciones de residuo; meseta 10-45 d. Se cambia `HALF_DAYS` 5 → 15 (variable `VECTIQ_PLAYER_HALF`). La fuerza C se deja en 0,52 (subirla sube ganancia y caída a la vez).
- Límites: 15 días fuera de muestra, parámetros elegidos mirando esa misma ventana (meseta amplia, no pico); revisar de nuevo el 04/12 con los días nuevos.


## Conjunta: alertas por coincidencia de estrategias (03/12)
Revisión microscópica de las diez reglas en sombra (docs/SOMBRA.md, «Revisión del 03/12») y nueva capa `signals/conjunta.py` (`stc`, alerta 🟡 CONJUNTA): avisa cuando una apuesta de sombra coincide en partido y lado con otra estrategia (c ≥ 2); stake 0,4 % × peso de la regla; no cambia las alertas reales. Registro en la tabla `conj` de sombra.sqlite; la contabilidad de banca resuelve sus alertas con la clave `stc<id de apuesta de sombra>` (`bankroll.result_of`); `users.KEEP_QUOTES` subió a 5000. Se apaga con `VECTIQ_STC=0`. Revisión formal con el resto el 04/12 (docs/PLAN_04_12.md, sección A2).

## Incidencia 04/12: alertas silenciadas por el piso del 0.25 % (corregida) y panel/página que contaban apuestas no enviadas
* **Síntoma** (lo notó el dueño): «ST3 manda menos». Hoy (6 AM → 3:10 PM Cuba) ST3 envió 19 alertas contra ~41 normales; el panel mostraba +25.5 u / 110 liquidadas, las alertas realmente enviadas sumaban +18.9 u / 85.
* **Causa raíz**: `collector.py` enviaba la alerta solo si `frac >= 0.0025` (0.25 % de la banca del canal). Con el stake en % de banca, la inclinación por jugadores (×0.4–1.6), el tope de partido repetido (×0.5) y el freno de cartera (×0.5, activo de 09:15 a 17:45 UTC por caída de cartera 21 %) se multiplican y dejaban el stake por debajo de 0.25 %: la alerta se descartaba para el canal Y para todos los usuarios privados (el reparto `_fan` cuelga de esa condición). Contradice lo documentado («el freno nunca silencia», «la inclinación nunca decide si se alerta»). Hoy: ST3 11, ST5 5, ST0 9 alertas elegibles no enviadas (resultado de esas 25: +6.5 u, suerte), con el freno activo; sin freno el efecto era ~10 % de las alertas ST3 (las repetidas con inclinación baja).
* **Verificación**: reconstrucción del freno sin ver el futuro (activo 09:15 → 17:45 UTC); modelo stake = 0.7 % × inclinación × repetido × freno clasificó bien 10 de 11 alertas ST3 no enviadas; desde que el freno se soltó (17:45) 6 de 6 elegibles se enviaron.
* **Arreglo** (commit del 04/12): `Collector._send_floor()`: en modo % de banca el piso es ~0 (solo un stop duro con stake 0 silencia); modo legado conserva 0.25 %. ST3, ST5 y ST0. ST4 sin cambios. Pruebas en `tests/test_brake.py`.
* **Panel y página** cuentan «apuestas elegibles» (filtros ST3 precio ≥ 2.10, ST5 EV 0.15–0.30 y ≤ 2 sets, ST0 todas), no la tabla `alerts`: ver la diferencia anterior. Con el arreglo coinciden salvo pausas/paradas duras. Pendiente (opcional): que panel y página lean la tabla `alerts` para ser exactos incluso con pausas.
* **Segunda causa de menos volumen (la casa, no el código)**: el Under de la línea más baja de la escalera pre-partido ≥ 2.10 pasó de ~50 % de los partidos (media 4–11/12: 44–69 %) a 36 % hoy (cuota media 2.10 → 2.07; igual tras set 1: 47 % → 35 %). Menos apuestas califican (ST3 elegibles hoy 30 vs ~45 esperadas; ST0 58 vs ~88). Vigilar: si sigue bajando, ST3/ST0 tendrán menos volumen y algo menos de ROI por cuota.
* **Panel de Telegram** (04/12): ahora incluye la conjunta como 4.º libro: líneas ST3/ST5/ST0, «ST» (suma de las tres, igual que antes), «CONJ» y «TODO»; «Con $100» se muestra solo ST y ST + conjunta, con su caída máxima; resumen de las 6 AM y gráfico (línea punteada = ST + conjunta) también. Las conjuntas se cargan de `conj` (solo estado `sent`, resultado del apunte de sombra, stake = su propio pct).
* **Página panel (`site/index.html`)**: la banca simulada usaba stakes viejos (1 % ST3, 1 % ST5, 0.45 % ST0); ahora 0.7 / 1.0 / 0.65 % como el bot (`build_panel.py`). El día ya coincidía con el del bot (6 AM → 6 AM Cuba). La conjunta sigue en la página «sombra» (tarjeta propia).
