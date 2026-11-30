# Exploración de patrones del Under (30/11/2026)

Lectura abierta de la cinta del laboratorio (`stages`, `matches`, `score_changes`, 299 000 líneas de escalera, 22 919 partidos, 23 días) sin partir de ninguna estrategia.
Código: `tools/research/pattern_scan.py` (pruebas en `tests/test_pattern_scan.py`). Los hallazgos son **retrospectivos**: valen como hipótesis hasta pasar el ciego.

## Método
Para cada partido y cada descanso entre sets (k) se toma la línea de la escalera más cercana al centro del libro y se apuesta Under. Se usaron los finales de la cinta **más** los que el ledger recupera:
los partidos sin final en la cinta son largos (110,2 puntos de media frente a 103,6), y analizar solo con finales de cinta infla el Under unos 5 puntos.

## Qué mostró la exploración
1. **Un modelo de gradiente con 32 variables de estado y mercado** (hacia adelante, por día) ordena las líneas: el decil mejor rinde **+12,1 %** [+9,8; +14,6] y el peor **−6,6 %** [−9,2; −3,9], con R² de apenas 0,05 %. Las variables que más pesan: brecha de nivel prepartido (hándicap), nivel de la línea, ventaja de sets, margen medio de los sets jugados, puntos que faltan hasta la línea, probabilidad prepartido de ganar.
2. **Patrones con efecto claro (línea más cercana al centro):**
   - Margen de los sets jugados: tras el primer set, Under +0,7 % si el margen fue ≤ 2 y +11,2 % si fue ≥ 5. Tras dos sets, +0,0 % frente a +7,5 %.
   - Ventaja de sets: tras dos sets, 2-0 rinde +7,0 % frente a +1,0 % con 1-1. Tras tres sets, 3-0 rinde +8,1 % frente a +1,8 %.
   - Brecha de nivel muy grande (|hándicap| ≥ 5,5): el Under casi no tiene ventaja (+0,3 % a +2,5 %), a pesar de que parece que «partido desigual → corto». La casa parece exagerar el acortamiento y deja la línea demasiado baja.
   - Línea prepartido baja (< 109): +1,9 % frente a +7–8 % con líneas más altas.
3. **Dentro de las apuestas reales de ST0/ST3/ST5 no aparece ningún gradiente fiable** (todos los intervalos se solapan). Es lo esperado: los filtros de las estrategias ya son estos patrones (ST3 es «primer set ganado por ≥ 5»). Los patrones sirven para **entenderlas**, no añaden señal propia encima.
4. **Acuerdo entre estrategias:** cuando ST5 alerta después de ST3 en el mismo partido, ST5 rinde +13,7 % frente a +11,9 % sin ST3: no empeora, así que el tope ×0,5 de la segunda alerta recorta algo de crecimiento a cambio de menos correlación (ver `docs/CONTEXTO.md`). Que ST5 alerte después es una consecuencia del camino del partido (la ventaja se mantuvo) y no se conoce al alertar ST3: no es accionable.
5. **Descartado:** dentro de ST3, ni la ventaja exacta del set (5, 6, 7…), ni la racha final, ni los cambios de ventaja separan ganadoras de perdedoras; hora del día y ritmo entre sets no son estables entre ST0, ST3 y ST5.

## Preinscripción (ciego hasta el 04/12)
Umbrales fijados ahora; se evalúan con partidos desde el **29/11/2026 10:00 UTC**:

`python tools/research/pattern_scan.py --results <resultados del laboratorio regenerados> --ledger-dir <ledgers nuevos> --eval-from 2026-11-30`

| ID | Patrón | Histórico | Pasa si |
|---|---|---|---|
| P1 | k=1: margen medio de sets ≥ 5 menos ≤ 2 | +9,7 pts [+6,4; +13,2] | diferencia ≥ +6 y IC95 > 0 |
| P2 | k=2: 2-0 menos 1-1 | +5,9 pts [+3,5; +8,0] | ≥ +3 y IC95 > 0 |
| P3 | k=2,3: \|hándicap\| < 5,5 menos ≥ 5,5 | +2,6 pts [−0,1; +5,1] | ≥ +3 y IC95 > 0 (**ya falla en el histórico: exploratorio**) |
| P4 | k=0: centro ≥ 109 menos < 109 | +6,3 pts [+3,5; +9,2] | ≥ +3 y IC95 > 0 |

Más H1–H4 de `docs/ESTUDIO_JUGADORES.md`. Con 5 días de ciego muchos tests tendrán intervalos anchos: si no hay datos suficientes se declara «inconcluso», no «falla».

## Límites
Todo es retrospectivo y de un solo régimen (23 días). Las líneas de la escalera de un mismo partido son casi la misma apuesta (la unidad independiente es el partido y el bloque de día). El ROI absoluto aquí (+2,9 % de media) no es el de las estrategias: es el de un Under ciego en la línea central.
