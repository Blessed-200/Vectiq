# WIDE · Memoria persistente del laboratorio (léela ANTES de tocar el wide)

Regla de oro: **nada de lo que dicen los .md viejos se da por cierto**. Lo único válido es lo que esta memoria marca
como VERIFICADO con un script reproducible en `lab/scripts/`. Se actualiza al cerrar cada etapa. Si algo no está aquí, no se sabe.

## Reglas anti-error (nacieron de fallos reales del wide anterior)
1. **Un mercado se acepta solo si (a) coincide con lo que muestra la app y (b) el EV medio de AMBOS lados ≈ −margen.** Nunca se elige la lectura por el beneficio que da (así se "descubrió" el falso +50 % de par/impar).
2. **Liquidar solo contra el servicio de resultados de la casa** (registros `result`), jamás contra el último estado de la cinta (la cinta pierde los últimos goles).
3. **Orden cronológico por `t` del registro**, no por `SC.TS`. Cuota de entrada = primera/última instantánea con `t/1000 < S` (S = inicio).
4. Un ROI > +20 % en un mercado de dos lados es **sospecha de lectura invertida o de instantánea tardía**, no premio.
5. Descubrimiento 60 % / validación 40 % cronológicos, corrección por comparaciones múltiples (BH), contar TODAS las pruebas.
6. No filtrar por "partidos que llegan a k sets" ni nada que dependa del resultado.
7. Deportes que son generadores de azar (cartas, carreras aleatorias, cricket de cartas, ruleta) la casa los precia con su propia fórmula: solo se prueban con el modelo exacto, no con ROI ingenuo.

## Hechos verificados (con fuente)
- Release `wide`: 459 piezas de ~20 min desde 09/12 12:00 UTC (≈1,9 GB). Resultados oficiales solo desde ~10/12 (registros `k=result`, `payload.items[]` con sportId, champName, opp1, opp2, score, dateStart).
- Estructura: `item` = lista en vivo (`E` plano con G17 total, G2 hándicap, G1 ganador, G15/G62 totales por jugador); `game` = GetGameZip (`GE` por grupos: G4 total, G3 hándicap, G5/G6 totales por equipo, G22 par/impar con T182 = SÍ par, T183 = NO impar). Los códigos de grupo cambian entre `item` y `game`.
- Muestra 14 piezas (4,7 h): ~66.000 partidos con resultado (≈340.000/día). Deportes grandes: 85 Esoccer, 219 Random Battle/Middle Ages, 103 Mortal Kombat/Rocket League, 57 atletismo virtual, 101 WWE 2K22, 311 Single wicket (cartas).
- Retractados en el wide anterior: Short Football (artefacto de cinta), par/impar (mapeo invertido), Esoccer "+100-300 %" (instantáneas tardías), "G11 90 %" (orden por SC.TS).

## Estado de etapas
- A (HECHA 15/12): extractor propio `lab/scripts/wide_extraer.py` → `/home/claude/data/wide_x/*.pkl` (459 piezas, 09/12 12:00 → 15/12 10:00 UTC). 197.437 resultados oficiales, 167.898 partidos con cuota previa, 144.206 con ambos, 94.679 con marcador legible (`maestra.pkl`).
- B (HECHA): `wide_maestra.py`. El total central se liquida con el MARCADOR PRINCIPAL (a+b) en casi todas las ligas; la suma de parciales solo vale en pocas y da falsos +90 % si se elige mal.
- C1 (HECHA): `wide_criba.py`, total central por liga, función elegida por calibración (NO por suma de EV: esa regla se dejó engañar por funciones que siempre ganan un lado). 144 pruebas (liga x lado, N≥300): máximo z real ≈ 2,3, nulo esperado 3,2 → **0 ventajas**. Solo 'Random match' (166) sale +95 %: es lectura equivocada (ninguna función calibra), se descarta.
- Observación a vigilar (no es hallazgo): hockey real Rusia MNHL, Under del total: +10 % (z 2,3; validación +16,6 % z 2,4, N=398). Con 144 pruebas es compatible con azar; reevaluar con más días.
- C2 (HECHA 15/12): `wide_criba2.py`: ganador (local/empate/visitante), hándicap, total local y total visitante, línea central, por liga (N≥300), 60/40 cronológico, BH. Sanidad OK (ROI medio de cada lado ≈ −margen: ganador −6 %, hándicap −6,5/−7,5 %, totales de equipo −5/−8 %, empate −27 %). 623 pruebas: máximo z real 2,6 (nulo esperado 3,6) → **0 ventajas**. 'Random match' (166) vuelve a salir +100 % = lectura inválida, se descarta. Convención hándicap: local gana si a+P7>b; visitante si b+P8>a (None=0).
- Cobertura de marcadores: de 197.437 resultados, los 102.758 ilegibles son TODOS generadores de azar o juegos (cricket de cartas, carreras, atletismo virtual, póker, loterías, WWE con 'método de victoria', etc.); no hay tenis real, e-tenis ni snooker en esta ventana. No hay deporte de humanos sin cribar por falta de lector.
- VEREDICTO WIDE (15/12): los mercados ESTÁTICOS prepartido (total, hándicap, ganador, totales por equipo) están bien calibrados en todo el wide con potencia para ROI ≥ ~10 % por liga. Lo no cribado: EN VIVO por estado (tras set/periodo) con la lectura propia, y potencia más fina (ROI 3–6 %) que exige 3–4× más días. Se repite `wide_criba.py` y `wide_criba2.py` cuando haya más datos.
- D: modelo exacto de 1–2 candidatas con preregistro.
- E: correlación con TT. F: sombra ≥ 7 días en el bot privado.

## Registro de pruebas (cada una cuenta para la corrección múltiple)
- C1: 144 (total central, liga x lado). C2: 623 (ganador, hándicap, totales de equipo). Acumulado de este ciclo: 767. Mayor z real: 2,6.

## TT: mercados prepartido aún no cribados (15/12) — `tt_hcp.py`, datos `otros.pkl` (22.873 partidos completos, mejor de 7)
- Hándicap de puntos (G2 T7/T8, línea central) y ganador (G1): ROI medio local/visitante −10,7 / −9,3 % (hándicap) y −9,9 / −6,3 % (ganador), todos peores que el margen → **la casa los precia bien**. 36 pruebas por liga, BH 0, mejor z real negativo.
- Conclusión: en TT el error está en la DISTRIBUCIÓN de puntos (total de partido y total por jugador), no en la fuerza relativa (ganador/hándicap). Pruebas acumuladas del ciclo: 767 + 40 = 807.
- Captura del wide recortada el 15/12: se excluyen generadores de azar sin humanos (ver `EXCLUDED` en `src/vectiq/wide.py`).

## TT por set (15/12) — `set_extraer.py` → `/home/claude/data/sets_mkt.pkl` (144.955 sub-partidos con mercado abierto), `set_criba.py`
- 124.637 sets con mercado y marcador (cinta, partidos completos). Mercados: total de puntos del set (G4 T9/T10) y ganador del set (G1). Entrada = primera ('first') y última ('last') instantánea abierta.
- Sanidad: 'first' ROI Over −8,1 % / Under −9,0 % / ganador −9,4 y −7,6 %. 'last' ROI Over −12,2 % / **Under −4,7 %** (el único lado por encima del margen medio ~8 %).
- Criba por liga x set x instantánea x lado: 456 pruebas, **BH 0**, mejor z real 0,8 (nulo 3,5) → sin ventaja con línea central ingenua. Pruebas acumuladas del ciclo: 807 + 456 + 8 = 1.271.
- Lectura: en la última instantánea la casa corrige hacia el Over (Over −12 %, Under −4,7 %): mismo sesgo de fondo (sobrestima puntos) pero insuficiente como regla simple. Candidata para modelo (estado: sets previos, jugador, línea vs centro) NO para regla simple; depende del mismo mecanismo que la azul → NO decorrela.

## Fútbol corto, bádminton, NBA 2K (15/12) — `wide_lineas.py`, `wide_futbol.py` (datos 09–15/12, solo 6 días)
- Método: calibración por TODAS las líneas del total (P justa del lado vs frecuencia real, error agrupado por día) y ROI del Under en la central.
- **Fútbol corto (sport 1: BudnesLiga 5x5, MLS+, Short Football 2x2/3x3/5x5, División 4x4, Student League)**: 1.579 partidos. Los goles reales quedan por debajo de la línea (−0,17 goles de media) y la frecuencia real del Over queda 2,8 pp por debajo de la justa (≈2,2 desviaciones por partidos, signo negativo en 6 de 7 ligas). Pero el ROI del Under en la central es **−0,7 % ±4,1** (el sesgo se come el margen). Mejor liga: Short Football 5x5 Under +9,6 % ±9 (N=146). Veredicto: **sesgo real pero pequeño, aún no operable**; decorrela del TT por completo → vigilar con más días (reevaluar cuando haya ≥3.000 partidos).
- **Bádminton virtual**: solo 278 partidos (CB 26 Champions League) en 6 días; lectura del marcador (puntos) por reparar; NO concluyente. Reevaluar con `bad_history`.
- **NBA 2K (sport 91)**: sin patrón (1x1 sesgo hacia Under −2/−4 pp, 3x3 y Playground hacia Over +1/+3 pp; todos dentro de ±1,5 error estándar). Sin ventaja.
- Comparación operación vs azul en 13 h (15/12 01:54–15:08 UTC): azul 80 apuestas 62 % +23,9 u; ST3 61,8 % +20,6 (68), ST0 51,8 % +10,7 (83), ST5 52,2 % −3,8 (69). De 167 partidos operados, la azul coincide con 74 (mismo lado) que dan +27,6 u; los 93 que descarta dan −20,5 u (37,6 % acierto). Señal a favor del filtro, 13 h = no concluyente.
