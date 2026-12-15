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
- C2 (pendiente): ganador (G1), hándicap, totales por equipo, por tramo en vivo; mercados nuevos decodificados por calibración.
- D: modelo exacto de 1–2 candidatas con preregistro.
- E: correlación con TT. F: sombra ≥ 7 días en el bot privado.

## Registro de pruebas (cada una cuenta para la corrección múltiple)
- C1: 144 (total central, liga x lado). Acumulado de este ciclo: 144.
