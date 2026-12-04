# Estudio de las caídas (04/12/2026): ¿anomalía de jugadores, de la casa o de las estrategias? ¿Algo predecible?

Pregunta del dueño: la caída de la noche del 03→04/12 (pico +72.4 u a las 02:28 UTC, valle +50.7 u a las 09:43; 117 alertas, 38.5 % de acierto) ¿fue por jugadores que
anotaron más, por la casa, o por fallo de las estrategias? ¿Hay factores (jugador, liga, línea, país) que permitan distinguirlo ANTES? Datos: 14 222 partidos con jugadores, centro de mercado y total final
(st2.obs + calibra.mkt), 7 912 alertas reales ST3/ST5/ST0 liquidadas (4/11–4/12). Scripts: `tools/research/caidas_04_12/`.

## 1. Qué fue (resumen)
* **La casa no cambió**: ST0 apostó «menos de 105.5 @ 2.21» con centro de mercado ~110.3 igual que siempre; el sensor de calibra no alarmó (z de ayer −0.8, 0.1, 1.3).
* **Entorno del mercado entero** (no solo nuestras alertas): en la ventana 02:28–09:44 UTC los 147 partidos terminaron en media 2.2 pts por debajo del centro (normal −4.2): la «ventaja bajo» de la casa
  bajó a la mitad (1.2 σ; percentil 90 de las ventanas de 7.3 h). Antes, de 00:00 a 03:00 UTC, había sido el DOBLE de lo normal (−9 pts): **la subida fue la anomalía** y la caída un regreso a algo peor que lo normal.
* **No son jugadores concretos**: 122 jugadores distintos, 2.4 partidos cada uno; los ratings previos (players.py) predijeron −4.4 y salió −2.2 (diferencia 1.3 σ, repartida; casi todos los jugadores con 1–3 partidos). Ningún jugador ni grupo explica la caída.
* **Estrategias**: ST3, ST5, ST0 acertaron menos de lo que su propio modelo esperaba (ST3 38.7 % vs p_model 46 %; ST5 52.9 % vs 66 %; ST0 35.7 % vs 52 %) y los márgenes medios fueron +2.9 / −4.6 / +5.4 pts contra
  −1.2 / −7.4 / −1.6 en el resto. Lectura alerta por alerta: ST0 es «Under ~105.5 en cada partido»; gana si el partido termina en 3 sets (totales 65–98) y pierde si va a 4–5 sets (108–150). ST3/ST5 apuestan a que el
  que va perdiendo tras una paliza NO remonta; perdieron cuando el que iba abajo ganó algún set (ej. 11-5 → total 115; 11-8;11-6 → 150). Es la naturaleza de la apuesta, no un fallo del modelo.
* **Con hindsight «se pudo ganar más»**: apostando Over tras el set 1 en esa franja habría dado ROI +6.4 % (Under −20.4 %); en el resto Over −9.7 %, Under −5.9 %. Pero no hay forma de saberlo antes (sección 3).

## 2. Las caídas son frecuentes (catálogo, e9)
12 episodios de ≥ 14 u en 30 días (uno cada 2.5 días); mediana 15.5 u, 55 alertas, 6 h. La de anoche (21.8 u) es la 4.ª más profunda (26.4 u el 26/11; 21.2 u el 22/11; 20.3 u el 15/11).
Huella común: acierto 30–45 %, entorno del mercado ~2.5 pts menos favorable al Under que lo normal, y casi siempre dos o tres patas a la vez (los partidos se comparten). Lo que sí destacó de anoche: **la subida previa más fuerte
de los 30 días** (+58.4 u en las 200 alertas anteriores al pico; media de los otros episodios +34 u, lo normal +29 u): se devolvió ~21.8 u de un exceso de ~29 u.
Aritmética: ~20 partidos por hora con desviación de ~21 pts por partido (el edge es ~4 pts): rachas de varias horas de ±1.5–2 σ aparecen solas. Ver notas.

## 3. ¿Se puede predecir antes? (todo probado; resultado: casi nada)
* **Arrastre entre horas**: autocorrelación del ROI horario de las alertas lag 1/2/3 h = 0.00 / −0.02 / −0.06; del residuo horario de todos los partidos −0.08 / 0.03 / −0.02. El residuo de los partidos terminados en las 7→1 h previas no predice el ROI de la hora siguiente (corr 0.04).
* **Tras una mala racha**: las siguientes 50 alertas después del peor quintil de las últimas 50 (ROI −9 %) rinden +15.6 %; tras el mejor quintil, +12.6 %. Una mala racha no anticipa más mala racha (corr −0.07). Cualquier freno por racha cuesta ganancia; el actual (cartera) se queda como está.
* **Barrido de 31 combinaciones pata × variable** (línea, cuota, p_model, ev, centro, diferencia línea-centro, anticipación, hora, día de la semana, liga, fuerza relativa y suma de fuerza de los jugadores, ST3/ST5 tamaño del set 1, número de sets): ninguna pasa el umbral
  corregido (mejor p = 0.056 de 0.0016 necesario) ni es estable entre mitades. Ligas: Rusia, Polonia, Belarús, España, Argentina, mujeres no se separan de forma fiable. Horas 03–09 UTC: ROI histórico +2 % a +27 %, todas positivas.
* **Fuerza de jugadores por márgenes de set** (ridge sobre 33 050 sets, reajuste diario, solo datos previos): la desigualdad entre los dos jugadores casi no predice el total (corr −0.025). Única pista: en ST3, cuando quien ganó el set 1 es claramente el MÁS FUERTE (quintil superior,
  ws ≥ 0.61): ROI +22.3 % vs +9.8 % (permutación p = 0.0007; mitades +18/+8 % y +31/+8 %). En toda la población de partidos con set 1 desigual el efecto real es mucho menor (−1.2 pts de total, ~1.7 σ; −1.1 y −1.5 en las dos mitades), así que +12.5 pts es una estimación inflada por selección; esperable ≈ +4–5 pts
  sobre el 20 % de las alertas ST3 (+1 pt de ROI de la pata). En ST5 sale al revés (−10 pts, p dos colas 0.07). **Pista débil: se anota para validar hacia adelante, no se toca nada.**

## 4. Qué se hace con esto
* Nada cambia en el código ni en los stakes. Los frenos actuales (cartera, ST3, conjunta) se quedan: ya se vio que anticipar caídas no es posible con lo observable, y frenar por racha pierde ganancia.
* Hipótesis preinscrita H-ws (ST3): «alertas con ws ≥ 0.6 (ganador del set 1 más fuerte según ratings de set, refit diario, vida media 30 d, λ=20) rinden ≥ +5 pts más que las demás». Validar con ≥ 800 alertas ST3 nuevas (≈ 8 días) a partir del 05/12; si se confirma, como inclinación de stake (como el tilt de jugadores), nunca como filtro.
* Pendiente natural si el dueño lo pide: un monitor de entorno (sensor de calibra por hora) solo como INFORMACIÓN, ya que los datos no respaldan usarlo como freno.
* Honestidad: parte de lo observado en los episodios (el mercado «peor» dentro de ellos) es consecuencia de haberlos elegido por perder; no es predictivo. Lo predictivo se mide en la sección 3.
