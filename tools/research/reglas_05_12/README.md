# Revisión regla por regla, solapamiento y esquemas (05/12)
- r1.py: ROI/acierto por regla (todo el periodo, 04/12, ciego = posterior al estudio del 03/12 10:00 UTC), escalera por nº de señales c, sola vs coincide.
- r2.py: matriz de solapamiento, correlación de ACIERTOS entre estrategias en el mismo partido+lado, correlación diaria de unidades.
- r3.py: 4 esquemas de ejecución (A cada R sola, C cada R solo si coincide, B conjunta agrupada actual, D todas agrupadas) con simulación aditiva en % de banca, con y sin recorte prudente.
Requieren los ledgers frescos (st3/st5/st0/sombra/calibra .sqlite) en el directorio de trabajo. Resultados resumidos en docs/SOMBRA.md ("Revisión regla por regla del 05/12").
