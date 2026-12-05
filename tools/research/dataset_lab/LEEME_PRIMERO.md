# VECTIQ · paquete de datos para laboratorio externo (generado 05/12/2026)

Tenis de mesa «Masters» (mejor de 7 sets), mercado **Total del partido (Under/Over)** en Betwinner. Los datos vienen del sistema real: alertas reales (ST3, ST5, ST0) y reglas "en sombra" (R1…R37, apuestas en papel con las mismas reglas de cuota y línea).

## 1. Archivos
| Archivo | Para quién | Contenido |
|---|---|---|
| `vectiq_boletos_COMPLETO.csv` (10 300 filas, 3,4 MB) | LLM con Python | Todos los boletos: ST3/ST5/ST0 desde su inicio (03/11) y R1–R37 desde 27/11, con escaleras de líneas/cuotas |
| `vectiq_partidos_COMPLETO.csv` (16 899 filas, 4,5 MB) | LLM con Python | Todos los partidos de la cinta (06/11–05/12) con 3 fotos del mercado y el total final |
| `vectiq_boletos_COMPACTO.csv` (5 474 filas, 0,85 MB) | LLM de contexto largo | Solo desde el 27/11, sin las escaleras |
| `vectiq_partidos_COMPACTO.csv` (2 434 filas, 0,36 MB) | LLM de contexto largo | Muestra aleatoria del 50 % de los partidos desde 27/11 (semilla fija), con la escalera tras el set 1 |
| `vectiq_referencia_por_dia.csv` | ambos | Estrategia × día: n, aciertos, unidades. Sirve para validar |

Los dos compactos juntos son ~1,2 MB (≈ 400-600 mil tokens). Si tu LLM de contexto largo se queda corto, dale solo el de boletos primero.

## 2. Definiciones (para que los números cuadren)
- **Unidad**: apuesta de 1. Ganada (W) = cuota − 1; perdida (L) = −1. **ROI = media de `u`** × 100. Acierto = W / (W+L). Solo cuentan W y L; `anulada` (partido cancelado) y `abierta` (sin liquidar) se excluyen (`u` vacío).
- **Día "Cuba"** (`dia_cuba`): 6:00 AM → 6:00 AM hora de Cuba (UTC−4) = 10:00 UTC → 10:00 UTC. `hora_cuba` es la hora de Cuba del boleto.
- `lado`: under/over del total de puntos del partido; `linea` p.ej. 95.5; `cuota` decimal en el momento del boleto. No hay empates (líneas .5).
- `sets_previos`: marcador de los sets ya jugados al apostar, "11-6;9-11" (vacío = prepartido). `n_sets_previos` = cuántos.
- `min_desde_inicio`: minutos desde el inicio programado hasta el boleto (negativo/pequeño = prepartido).
- **ST3**: Under tras el set 1 con línea baja y modelo Markov (se alerta con cuota ≥ 2,10). **ST5**: Under tras 2 sets completos con EV del modelo entre 15 y 30 % (aparece ~78 s después del set). **ST0**: Under prepartido. Solo están los boletos "elegibles para alerta" (los que el panel cuenta). `alerta_enviada`=1 si el bot realmente mandó el aviso por Telegram. En ST3 `ev_modelo` es 0 (no aplica) y `p_modelo` es la probabilidad del modelo.
- **R1…R37** (sombra, nunca alertan solas):
  R1 prepartido, jugador que suele terminar muy por debajo de la línea, antes de las 4 PM Cuba · R2 tras set 1 paliza (6+) y jugador de pocos puntos · R3 Masters Rusia, jugador de pocos puntos, modelo cerca del mercado · R4 prepartido ruso, jugador de pocos puntos · R5 tras 2-4 sets (no China), último set desigual, pocos puntos por jugar, modelo ve valor · R7 Masters Rusia con 13+ min jugados, modelo ve más Under que el mercado · R10 tras 1-4 sets con último set corto (≤15 pts) y jugador de pocos puntos · R12 tras 2-4 sets (no China), pocos puntos por jugar, línea cerrada, ventaja del modelo · R13 tras 2-4 sets (no China), totales por jugador muy separados, ventaja del modelo · R37 antes de las 12 PM Cuba, jugadores de pocos puntos, modelo cerca del mercado. (Algunas también apuestan Over.)
- **Conjunta** (`conj_estado`, solo filas R): desde el 03-04/12 el bot manda una alerta por (partido, lado) cuando una regla R coincide con ≥1 estrategia más. `sent` = la apuesta de esa regla fue la que se envió (usa la línea y cuota de la regla de más peso); `grouped` = quedó agrupada dentro de otra alerta; `solo` = no coincidió con nadie (no se alerta). `conj_c` = nº de estrategias que apostaron lo mismo (incluye ella; las reales ST cuentan solo si su alerta se envió y ≤60 s después). `conj_peso` = peso de la regla. Antes del 03/12 `conj_estado` está vacío.
- `otras_estrategias`: otras estrategias que apostaron el mismo partido y mismo lado (en cualquier momento). `n_estrategias_mismo_lado`: 1 + cuántas.
- **Mercado (calibra)**: `centro_k0` = línea "centro" prepartido, `centro_k1` tras el set 1, `centro_k2` tras el set 2 (el centro es la línea interpolada donde Under y Over valen igual; es el consenso del mercado). `escalera_k*` = líneas ofrecidas con sus cuotas "línea/over/under" separadas por |. En partidos: `residuo_k0 = total_final − centro_k0`; `residuo_k1`. Sesgo conocido: el Under pierde ≈ −4 puntos de residuo en promedio (el mercado sobrestima el total).
- `total_final`: puntos totales del partido (recuperados del ledger de apuestas cuando faltaban en la cinta; los partidos largos faltan más: ~8 % de partidos siguen sin final).

## 3. Advertencias para no engañarse
1. **Futuro filtrado**: `centro_k1/k2`, `escalera_k1/k2`, `total_final` y `res` son posteriores a un boleto prepartido (y `k2` a uno hecho tras el set 1). No se pueden usar como predictores de esos boletos; úsenlos solo si son anteriores al `ts` del boleto (`n_sets_previos` indica qué foto ya existía).
2. **Boletos correlacionados**: cuando varias estrategias apuestan el mismo partido y lado, aciertan juntas (correlación de aciertos ≈ 0,8; con la misma línea 1,0). 10 300 filas ≠ 10 300 evidencias independientes. Agrupar por `game_id`+`lado` antes de calcular intervalos.
3. **Contaminación**: las reglas R se descubrieron con datos 22/10–08/11, se confirmaron 10–16/11 y se probaron en ciego 18–23/11; el tramo hasta el 03/12 10:00 UTC ya se usó para validar y elegir. El único ciego limpio es lo **posterior al 03/12 10:00 UTC** (`ts_utc` ≥ '2026-12-03 10:00:00'): ~500 boletos R.
4. Tamaños pequeños: con 40–90 boletos el margen del ROI es ±19 puntos. R2 y R37 tienen muy poco volumen.
5. No incluidos: ST4, alertas PREPARTIDO antiguas, cinta tick a tick (solo 3 fotos del mercado por partido) ni datos personales de usuarios.
6. Los datos de hoy (05/12) están incompletos: último boleto 05/12 13:30 UTC.

## 4. Cifras de referencia (deben salir iguales ±redondeo)
Filtro: `res` en {W,L}, ROI = media de `u`.

**Desde 27/11 (día Cuba), por estrategia** (n / acierto % / ROI % / unidades)
| R1 | R2 | R3 | R4 | R5 | R7 | R10 | R12 | R13 | R37 |
|---|---|---|---|---|---|---|---|---|---|
| 102 / 72.5 / +53.1 / 54.2 | 40 / 70.0 / +47.7 / 19.1 | 183 / 59.6 / +28.2 / 51.6 | 124 / 70.2 / +49.1 / 60.9 | 353 / 57.8 / +22.4 / 78.9 | 327 / 59.9 / +21.8 / 71.3 | 224 / 58.0 / +22.3 / 49.9 | 390 / 53.6 / +16.7 / 65.0 | 431 / 57.8 / +24.0 / 103.6 | 58 / 69.0 / +45.1 / 26.1 |

Reales desde 27/11: **ST0** 1 767 / 53.5 / +17.8 / 314.4 · **ST3** 873 / 54.0 / +17.6 / 154.0 · **ST5** 467 / 63.6 / +15.5 / 72.5 · las tres juntas 3 107 / 55.2 / +17.4 / 540.9.
Reales, historial completo: **ST0** 2 820 / 52.8 / +16.1 · **ST3** 3 447 / 53.0 / +15.4 · **ST5** 1 626 / 63.0 / +14.4.
R todas desde 27/11: 2 234 / 59.4 / +26.1 / 582.3. **R ciego (≥ 03/12 10:00 UTC): 501 / 57.1 / +19.2 / 96.2.**
Conjunta realmente enviada (`conj_estado`='sent'): 123 / 50.4 / +6.7 / 8.3 — frente a `grouped` 89 / 60.7 / +29.4 y `solo` 50 / 66.0 / +28.4 (diferencia dentro del ruido, pero pendiente de vigilar).
(Estos números cambian un poco si regeneras el paquete con datos más nuevos; las cifras del chat anterior de R1 etc. eran de un corte previo: 102 vs 105 boletos incl. los aún no liquidados.)

## 5. Qué pedirle a cada LLM
**Paso 1 – validar (obligatorio).** "Con `vectiq_boletos_*.csv` calcula n, acierto, ROI y unidades por `estrategia` (res W/L, u). Compara con esta tabla [pegar la sección 4]. Si no cuadra, para y explícame por qué." Luego ROI por `dia_cuba` y compáralo con `vectiq_referencia_por_dia.csv`.

**Paso 2 – descubrimiento (el LLM con Python).** Reglas del método: (a) solo variables conocidas **antes** del boleto; (b) partir por tiempo (p.ej. 27/11–02/12 para buscar, ≥ 03/12 10:00 UTC para confirmar) y reportar el ROI en las dos partes; (c) intervalos agrupando por partido; (d) contar cuántas hipótesis probó y corregir por comparaciones múltiples (Benjamini-Hochberg o permutaciones); (e) un hallazgo = filtro exacto + n + ROI + IC + ROI en buscar y en confirmar. Ideas: jugadores (rendimiento por jugador/pareja, fuerza relativa, ritmo de puntos), liga/país, hora del día, línea y cuota (zonas de valor, sesgo por línea), marcador de sets previos, movimiento de la línea entre k0/k1/k2 (centro y escalera) frente a la línea del boleto, coincidencia entre estrategias (cuándo ayuda y cuándo es la misma apuesta repetida), y por qué se concentran las caídas (horas 3-6 AM Cuba, rachas).

**Paso 3 – lector de contexto largo.** Pásale los dos compactos completos con: "Lee todo; sin código, describe los patrones que veas por jugador, liga, hora, línea/cuota y secuencia de sets; para cada uno dame ejemplos concretos (game_id) que puedas citar, para que yo los verifique con Python en los COMPLETOS. Distingue lo que ves de lo que supones."

**Cómo traerme los hallazgos:** pégame (1) filtro exacto, (2) n y ROI en buscar/confirmar, (3) qué la hace distinta de lo que ya filtran ST3/ST5/ST0. Yo la pruebo contra el ciego y, si pasa, la implemento.
