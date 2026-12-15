# Tramos marcados por el dueño (7-13 dic) y canal de laboratorio — 14/12

Datos: cinta de la casa. Precio al momento de la señal, 1 unidad por apuesta. La hora del eje de la gráfica
anterior era Cuba menos 5 h.

## Fuera de muestra
- Azul: pesos entrenados solo con semanas anteriores; el diseño se eligió habiendo visto el periodo (no es ciego).
- Verde: reglas congeladas antes del 27/11 (ciego). Liquidación contrastada con la cinta: 2041 revisadas, 0 distintas.
- Ventana ciega para todos: 13/12 22:06 UTC - 14/12 15:12 UTC.

## Hipótesis (unas 37 probadas): no sobrevive ninguna regla de filtrado
- Rasgos de la verde dentro de la azul (markov, fuerza 5 días, forma del día, cruce, desnivel, hora, marcador): sin mejora estable.
- No apostar antes de empezar / tras set aplastado / sin España, mujeres, Diego / tope de abiertas / cuota <=2.20: igual o peor que quitar al azar.
- "Sin Argentina": p=4 % entre ~37 pruebas, compatible con azar. No adoptada.
- Segunda apuesta Over cuando el Under va mal: -26 % (muerta). Under más alto: +13/16 %, W50 +6/9 %, dobla exposición.
- Apuestas simultáneas no se pierden juntas; el resultado anterior no predice.
- Esperar como la verde: en partidos compartidos con entrada distinta, azul +29,5 % vs verde +19,8 %.
- Lectura manual a ciegas: 12/20 elegidas contra 13/20 descartadas. Sin ventaja visible a ojo.

## Candidata en sombra (7 días): DOBLE
Azul y verde en el mismo partido y lado. Rendimiento 27 % / 16 % / 31 % (descubrimiento / W50 / ciego), pocas apuestas.
No probado estadísticamente.

## En vivo
`signals/lab_live.py` + modelo C1 congelado (`laboratorio_modelo.json`, umbral 0.139). Bot propio, solo el dueño.
Comprobado de punta a punta con cinta cruda posterior al congelado: 97/97 apuestas liquidadas iguales al simulador.
No envía las reglas R (norma de CLAUDE.md: la sombra no envía a Telegram) hasta que el dueño lo autorice.

## Hallazgo (15/12): total de puntos por jugador (grupos 15 y 62 de la casa), antes de empezar
- Under a ciegas: acierto 57-59 %, rendimiento +4 a +7 % (cuota 1,83). El mismo error de la casa que en el total del partido.
- Modelo walk-forward (primer intento, sin ajustar), 1 por partido: cupo 150/día 61 % y +12 %; cupo 60/día 64 % y +18 %.
  W50 +8 % / +12 %; datos posteriores al 13/12 22:06 UTC: 85 apuestas, 56,5 %, +3,8 % (muestra pequeña).
- A 30 s sigue la misma línea y cuota en el 63 %; esas rinden +9,5 %. 59 % de los partidos coincide con la azul.
- Estado: NO probado, sin desplegar. Scripts `jugador_*.py`. Siguiente: sombra de 7 días.

## Cartera y filtros (15/12, `cartera.py`, 27/11-13/12, walk-forward)
- Azul + jugador (cupo 60) no son independientes: 87 % de los partidos de jugador están en la azul; mismo partido
  correlación 0,76. Partidos distintos: 0,15 por día. Juntas 58,1 % acierto, +18,9 %, racha 9, 16/17 días positivos.
- ST0/ST3/ST5 filtradas por la azul: mejoran mucho en 27/11-06/12 y NO en 07-13/12. No adoptado.

## Modelo punto a punto (15/12, `pp.py`, preregistro `PREREGISTRO_PP.md`)
- PP solo (cuota de ganador + historial + matemática exacta) rinde como la azul: confirma que la casa es incoherente entre
  su cuota de ganador y sus líneas de puntos. Pérdida logarítmica azul+PP mejor que azul en W48-W50.
- Azul+PP supera a la azul en acierto y rendimiento en W49 y W50 por márgenes mínimos (rango 90 % incluye cero).
- "Coinciden" con 62 %/+34 % era FALSO (usaba avisos posteriores). Versión causal: efecto pequeño. No adoptado.

## MICRO / SELECTA (15/12, `micro_modelo.py`, `selecta_*.py`)
- Señales de otros mercados, movimiento de línea y cansancio sobre azul+PP: cupo 50/día W49 65,8 %, W50 58,1 %, nunca visto 61,4 %
  (azul+PP: 61,8 / 56,0 / 56,9). Mejora en las tres ventanas pero pequeña; ablación: ningún grupo por separado la explica; AUC 0,56.
- Desplegada como PRUEBA (⭐ SELECTA) en el bot privado, umbral 0,261, con 6 h de calentamiento. Sin cambios en producción.
- Paridad en vivo: ratings y pp difieren por semilla posterior (artefacto de la prueba); historial del día arranca vacío.
