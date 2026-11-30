# Laboratorio externo (Codex) y verificación — 30/11/2026

El ZIP `VECTIQ-laboratorio.zip` (rama `vectiq-lab-2026-11-29-zip`, Git LFS, 275 MB; **no se fusiona a `main`**: pesa y cada descarga gasta ancho de banda LFS)
contiene cinta normalizada, 104 hipótesis, código y especificaciones congeladas. Corte de datos: 30/11 00:00 UTC. Revisado de forma independiente (no se ejecutó su código; se recalcularon cifras con las bases y los estados horarios).

## Coincide con lo que ya sabíamos (verificado)
- ROI en papel: ST3 +11,9 % (4 307), ST5 +9,4 % (2 627), ST0 +14,5 % (1 661); mis ledgers dan +11,8 / +9,5 / +14,7. Correlación de retornos del mismo partido: ST0/ST3 0,89, ST3/ST5 0,78, ST0/ST5 0,72.
- El EV del modelo no ordena las apuestas (ST0 0,006; ST5 el primer quintil de EV rinde +1,5 % frente a 10–13 %).
- Sesgo de línea: centro 108,87 contra total 104,53 (4,34 puntos). Con la línea corregida del todo, el Under de primera entrada rinde +0,4 % por cada 100 USD [−1,2; +1,9]; con corrección a la mitad, +1,0 [−0,5; +2,4]; con el desplazamiento completo sobre las alertas actuales, −51 USD en la secuencia reconstruida. **Sin el error de la casa no queda ventaja demostrada.**
- Huecos de cinta en 37 días: 2 h 18 min (28/11), 73 min y 35 min en octubre.

## Frontera de stake (su simulación sobre la secuencia real, banca hipotética de 1 000 USD)
Ninguna política domina: el sistema actual reconstruido (+1 722 USD, caída 9,3 %) está en la frontera; Kelly con incertidumbre da +4 418 USD pero caída 26 % y 11 % de probabilidad simulada de caída > 30 %; freno por piso: +1 475 USD, caída 8,1 %. El crecimiento escala con el riesgo asumido. Sin cambios.

## Discrepancia abierta (decide el holdout)
Sus 8 variantes de modelo propio no mejoran a la casa recalibrada (mejor: −0,0003 nats [−0,0019; +0,0013]). Mi nota simple de jugadores (rating ridge + línea + descanso, hacia adelante) sí: +0,0020 [+0,0010; +0,0030] solo con rating, +0,0032 [+0,0011; +0,0053] contra la casa recalibrada con intercepto y pendiente. Posibles causas: sus modelos son más ruidosos; mis hiperparámetros se eligieron mirando este mismo periodo. Se resuelve solo con días nuevos: H4 en `tools/research/player_study.py`.

## Ejecución (corrección a su cifra)
Su «cobertura estricta a 35 s» (ST3 7,4 %) exige la misma línea con observación fresca de 15 s; la cinta solo escribe cambios y el sondeo en vivo es de ~15 s, así que subestima. Mi comprobación directa con los estados horarios: la misma línea sigue ofrecida a 35 s en el 24 % (ST3) y 35 % (ST5) de las alertas, de acuerdo con su cobertura «arrastrada» (25 %). Tomando la línea más cercana disponible a +35 s, sobre el subconjunto con datos (≈ 1/3 de las alertas, finales observados): ST3 pierde ≈ 3 pts de ROI y ST5 no pierde. Es indicativo, no concluyente.

## No verificado / no usar todavía
- Regla de desacuerdo tras el primer set: +13,9 % [10,1; 17,2] al aviso, +4,6 % [−9,5; 18,1] en 204 entradas con ejecución estricta. Solo papel.
- Under de totales individuales (+8 % plano, ~12 300 partidos): usa finales visibles, sin corregir censura (en la línea principal la censura bajó +8,1 % a +1,9 %).
- Las 39 «señales retrospectivas FDR ≤ 5 %» son casi todas ROI > 0 de Unders, que el sesgo de la línea garantiza; no prueban ventaja propia.
- Un Over solo tiene señal marginal (`E_4_over_premium`, +10 %, n = 332, IC que toca 0).
