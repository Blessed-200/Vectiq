# Validación de la "capa de calidad" propuesta por un LLM externo (06/12)
Entrada: `vectiq_boletos_COMPLETO.csv` y `vectiq_partidos_COMPLETO.csv` (ver ../dataset_lab; los scripts esperan los CSV en ../lab_out2/).
- feat.py: variables conocidas ANTES del boleto (jugadores con historial de partidos terminados, centro al apostar, movimiento k1-k0 y k2-k1, marcador de sets, concurrencia previa).
- a1.py: los filtros del otro LLM probados en TODO el historial (ST desde 03/11), por semana y por estrategia.
- a2.py: modelo (HGB + logística) re-entrenado cada día con solo el pasado; OOS 17/11–05/12 (8 391 boletos, 19 días). ROI por umbral de EV con IC por bloques de partido.
- a3.py/a4.py: efecto en caídas, rachas, días negativos, ret/sd; ponderar stake por EV.
- a5.py: tope de exposición por partido+lado (sin mirar el futuro).
