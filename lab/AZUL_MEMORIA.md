# AZUL (C1) · memoria de mejora (laboratorio, 16/12)

Regla del dueño: nada se cambia en producción hasta tener un "eureka" que MEJORE (o iguale) todas las semanas de prueba; después una semana en vivo observada.

## Hechos (scripts reproducibles en lab/scripts/azul_*.py, datos c1_rows/X/d/c1_picks)
- La azul estima ~56 % de acierto por alerta; los 62 % de las primeras 80 alertas fueron racha buena. En vivo (144 liquidadas, 15/12): 55 %, +15 %.
- Calibración: pendiente ≈ 1 (3 semanas). Acierto real sube con la probabilidad p del modelo: p≥.60 → ~65 % (+30 %), .58–.60 → 58 %, .54–.58 → 54 %, <.54 → 51 %. Horas: χ² 3,5 (8 gl) → el horario no importa.
- Qué hace A+: mayormente tras el set 3 (146 de 177 alertas k=3 son A+; solo 139 de 1.529 prepartido), líneas más bajas (97,4 vs 104), cuotas ~1,98, mercado cercano a 50/50. Información ya jugada → más certeza.
- Ranking por EV favorece cuotas largas donde el modelo es menos fiable (EV .139–.22: real 53–55 % vs modelo 55–56 %).
- **Política p-primero** (cruzar el partido por probabilidad p ≥ p*, manteniendo el suelo EV ≥ 0,139; umbral p* fijado con la semana previa; una apuesta por partido): walk-forward W48–W50:
  - actual (EV): 150/día 55,7 % ROI +19,2 %, semanas 57/57/52 %, racha 9
  - p-primero ~137/día: 58,7 %, +17,1 %, 60/59/57 %, +23,4 u/día (igual que hoy)
  - ~106/día: 61,7 %, +16,8 %, 63/63/58 %, racha 6, +17,8 u/día
  - ~87/día: 63,3 %, +17,3 %, 64/65/61 %, racha 6, +15,0 u/día
- **Ciego real** (cinta tras el congelado, 14 y 15/12 completos, 932 partidos): actual 132/día 55,8 % +18,0 %; p-primero ~96/día (p*=0,576) 61,5 % +21,9 % (63/59 % por día, racha 4); ~80/día 60,9 %. Muestra de 192 alertas (±3,5 pp).
- Gradient boosting sobre las mismas 35 variables: AUC 0,555–0,568 vs 0,563–0,571 lineal → NO mejora. La información de esas variables está agotada; el siguiente salto necesita información NUEVA (estilo de jugador, cuadro de totales por jugador de la casa, etc.).
- Escalera de apuesta por nivel (x2/x1,5/x1/x0,5): +20,6 % por unidad apostada vs +18,8 % plano (ya publicada como etiquetas).

## Pendiente
- Decidir con el dueño: desplegar p-primero como flujo paralelo (AZUL-P, sin tocar la azul actual) y observar 7 días.
- Información nueva para el modelo: interacción entre los dos jugadores, ritmo/estilo por jugador, fatiga de sesión, líneas por jugador (G15/G62) como señal de la casa.
