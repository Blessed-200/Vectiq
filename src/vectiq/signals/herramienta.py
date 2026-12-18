"""HERRAMIENTA ÚNICA (prueba, solo canal LAB): las reglas ST como generadoras de candidatas + un juez de puntaje.

Definida con datos del 29/11-12/12 (lab/MEMORIA_MAESTRA.md §17-§24). Una sola cadena de decisión, sin nombres de estrategia
para el usuario:

1. Candidata = una apuesta que ST0 / ST3 / ST5 ya abrieron en su libro (mismas reglas, sin tocarlas).
2. Ejecutable: ST3 y ST5 solo si no se ha jugado ningún punto del set en curso (en el descanso). Con el set iniciado la
   casa ya corrigió (+3 % a cuota 1,8-2,0) y la línea/cuota casi nunca se puede tomar.
3. Juez: probabilidad del modelo azul C1 en la línea exacta de la candidata, en ese instante. Si es menor que THETA
   (cuantil 30 de las apuestas de la operación) se descarta. Sin puntaje (partido sin referencia) se conserva.
4. Tope de 2 apuestas por partido: la 1ª siempre (si pasa el juez); la 2ª solo si viene de otra regla y su puntaje NO
   baja respecto a la 1ª. (La 2ª repite el resultado de la 1ª el 92 % de las veces: es más dinero sobre el mismo evento.)
5. Stake: escalera suave por puntaje (x1,5 / x1,25 / x1 / x0,75), tope de 3 unidades por partido entre las dos alertas.

Probado y rechazado: frenos por caída y parada diaria (bajan el Sharpe sin acortar las lagunas), Kelly (no mejora la escalera).
"""
from __future__ import annotations

THETA = 0.498          # cuantil 30 del puntaje azul de las apuestas de la operación (W48-W50)
MAX_PER_MATCH = 2
CAP_MATCH = 3.0        # unidades máximas entre todas las alertas de un partido
FLOOR_EV = 0.08        # "no tomar por debajo de": cuota mínima para conservar un EV del +8 % (≈ línea base del Under)

# escalera SUAVE (18/12): x1,5 / x1,25 / x1 / x0,75. La completa (x2/x1,5/x1/x0,5) da +8 % de unidades pero 21 % más de caída y depende más
# de que el puntaje no se desvíe; la suave conserva el Sharpe (1,69 vs 1,70) con la caída del plano. Ver lab/MEMORIA §30.
TIERS = ((0.60, "A+", "🟢", 1.5), (0.58, "A", "🟡", 1.25), (0.54, "B", "⚪", 1.0), (0.0, "C", "🔻", 0.75))


def tier_of(p: float) -> tuple[str, str, float]:
    """Nivel y multiplicador de apuesta según la probabilidad del modelo."""
    for lo, name, icon, mult in TIERS:
        if p >= lo:
            return name, icon, mult
    return TIERS[-1][1], TIERS[-1][2], TIERS[-1][3]


def floor_price(p: float | None) -> float | None:
    if not p or p <= 0:
        return None
    import math
    return math.ceil((1 + FLOOR_EV) / p * 100) / 100


def decide(rule: str, inplay_pts: int, p: float | None, prior: list[dict]) -> tuple[bool, str, int, float]:
    """(ok, motivo, nº de alerta en el partido, multiplicador). ``prior`` = alertas ya aceptadas de ese partido
    (cada una con ``rule``, ``prob`` y ``mult``), en orden de llegada."""
    if rule in ("st3", "st5") and inplay_pts > 0:
        return False, "fuera: set ya iniciado", 0, 0.0
    if p is not None and p < THETA:
        return False, "fuera: puntaje bajo", 0, 0.0
    mult = tier_of(p)[2] if p is not None else 1.0
    if not prior:
        return True, "ok", 1, min(mult, CAP_MATCH)
    if len(prior) >= MAX_PER_MATCH:
        return False, "fuera: tope 2 por partido", 0, 0.0
    first = prior[0]
    if rule == first["rule"]:
        return False, "fuera: misma regla", 0, 0.0
    if p is not None and first["prob"] is not None and p < first["prob"]:
        return False, "fuera: el puntaje bajó", 0, 0.0
    left = CAP_MATCH - sum(x["mult"] for x in prior)
    if left <= 0:
        return False, "fuera: tope de unidades", 0, 0.0
    return True, "ok", len(prior) + 1, min(mult, left)
