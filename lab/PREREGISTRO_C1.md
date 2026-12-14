# Ciclo 1 (escrito ANTES de correr los tests, 2026-12-14)
Datos: cinta 22/10-13/12. Evaluación solo desde sem.48 (23/11), entrenando siempre con semanas anteriores.
Aviso: ya he visto resultados agregados de sem.45-50, así que NINGÚN veredicto de este ciclo es ciego. Lo que pase va a sombra, no a producción.

Referencia = alertas elegibles ST0+ST3+ST5, 1 u cada una.
Métricas: ROI, acierto, % de bloques de 6 h en positivo, peor racha, caída máxima, unidades/día.

H1 Tope por partido (1 o 2 alertas). Vive si mejora (media/desv por bloque 6 h) en sem.48, 49 y 50.
H2 Reglas R de la sombra y Conjunta (desde 27/11 09:50 UTC, único tramo ciego de las R). Una R vive si ROI>referencia en el total y >0 en sem.50.
H3 Estrategia nueva: modelo de todas las líneas (logístico y boosting; 2 variantes declaradas), 1 apuesta por partido,
   mismo volumen aproximado que ~150/día, umbral fijado solo con datos pasados.
   Vive si ROI >= referencia en sem.48-50 juntas Y ROI sem.50 > referencia sem.50 Y >= 2/3 semanas con mejor media/desv.

## Añadido antes de atacar H2
Cartera a probar SIN escoger reglas: las 10 R juntas, 1 apuesta por partido (la primera que salta), 1 u.
Muere si: al precio/línea disponible 30 s después queda por debajo de la referencia, o los resultados no cuadran con la cinta, o las reglas cambiaron tras el 27/11.
