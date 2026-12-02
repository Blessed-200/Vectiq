# Revisión del tilt de jugadores y de Nueva Continua (02/12)
Scripts de investigación sin tests. Necesitan una carpeta de trabajo con `led6/` (ledgers bajados), `an5/stage_all.pkl` y `zipx/` (cinta del laboratorio de
Codex: rama `vectiq-lab-2026-11-29-zip`, Git LFS) y `an7/` `an8/` para intermedios. Orden: `finales_recuperados.py` (finales faltantes desde ledgers) →
`build.py` (partidos y alertas Under reales) → `model.py` (probabilidad por alerta, validación adelantada) → `vs_live.py` (frente al tilt vivo) →
`grid.py` / `sig.py` (memoria y fuerza del tilt, significación por días) → `size.py` (variantes de tamaño). Resultados: `docs/CONTEXTO.md`
(sección «Decisión sobre Nueva Continua…»). Para repetir el 04/12 con la memoria de 5 d frente a 15 d, usar `sig.py` con `for H in [15]` y días nuevos.
