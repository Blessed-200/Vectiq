# Revisión de la sombra y diseño de la conjunta (03/12)
Scripts de investigación (sin tests). Se ejecutan desde una carpeta de trabajo con `led7/` (sombra.sqlite, st0/st3/st5.sqlite, calibra.sqlite bajados del release `ledger`).
Orden: c1 → c2 → c3 → c4 (escribe `l.pkl`) → c5 (escribe `S.pkl`) → c6 → c7 (importa `sim.py`) → c8 → c9. Los nombres originales eran b1…b12; dentro de los scripts los
imports `from sim import *`, `from b8_conjunta import *` y `from b9_riesgo import *` corresponden a `sim.py`, `c7_variantes_conjunta.py` y `c8_riesgo_montecarlo.py` (renombrarlos al usarlos).
Resultados y decisión: `docs/SOMBRA.md` (sección «Revisión del 03/12 y conjunta») y `src/vectiq/signals/conjunta.py` (docstring).

c10–c13 (03/12, tarde): torneo fuera de muestra de pesos/subconjuntos, corriente de la conjunta y comparación ST/R, calibración del freno de ROI y del tope diario. Usan `sim.py`, `S.pkl` y `real.pkl` generados por los anteriores.
