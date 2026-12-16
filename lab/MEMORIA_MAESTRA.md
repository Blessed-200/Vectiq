# MEMORIA MAESTRA · Laboratorio Vectiq (léela entera al empezar cualquier chat; actualizada 16/12/2026)

## 1. Quién es el dueño y qué quiere (no hace falta que te lo vuelva a contar)
- Habla español, NO es técnico: responde en lenguaje llano, honesto con la incertidumbre, sin rodeos. Tú decides con matemática; no sigas ciegamente a nadie. Él tiene 3 usuarios (él, "Elsner", y dos familiares con bankrolls pequeños). Apuesta en Betwinner, tenis de mesa Masters (mejor de 7), mercado Under/Over de puntos totales.
- **Objetivo**: una herramienta institucional (estado del arte, si hace falta matemática nueva) que gane dinero real y constante: curva de ~45° con dientes de sierra pequeños, sin tramos largos planos ni caídas que "devuelvan la mañana". Acierto sostenido 60–63 %, **nunca por debajo de 58 % ni en la peor semana**, rachas perdedoras cortas (esperado máx ~6–8), buen volumen (cartera semi constante, ley de grandes números), ROI alto, que no dependa de mirar el móvil todo el día (sesiones de 3–4 h deben funcionar). Una cartera de estrategias decorrelacionadas como UNA sola operación.
- Quiere ambición: "no me traigas un no por respuesta". Transparente sí, pero sin rendirte: si algo no sale, vuelve a atacar con otra idea. Rigor científico, memoria persistente, que nada alucine ni se olvide.
- Reglas que fijó: (a) **ninguna mejora puede empeorar el pasado**: debe subir o mantener todas las semanas anteriores; (b) lo que va saliendo se prueba primero en el laboratorio; solo con "eureka" se despliega y se observa 5–7 días antes de adoptar; (c) ahorrar su límite de uso: nada de documentación pesada ni de procesos inútiles; (d) SELECTA está descartada (queda en sombra, sin gastar límite); (e) el wide (multideporte) se pausa hasta el 20/12: del 15 al 20 solo análisis puntuales; el 20/12 decide si se elimina para ahorrar minutos de GitHub Actions y que el TT sea durable; (f) él entiende poco de código: dile siempre qué hiciste y qué decidir en una frase.
- Colores de sus gráficas: rojo = lo que opera hoy (ST3+ST5+ST0 + conjunta), verde = reglas R en sombra, azul = modelo C1 ("la azul").

## 2. Cómo trabajar (reglas del laboratorio)
- Rol: Lead de un sindicato cuantitativo; adopta roles (datos, modelado, red-team, verificación). Bucle: observar → formular → preregistrar → probar → destrozar con controles → veredicto → actualizar memoria.
- Rigor: walk-forward (entrenar solo con semanas anteriores), umbral fijado con la semana previa, bootstrap por día, control de eliminación aleatoria, ventana ciega tras el congelado (cinta posterior al 13/12 22:06 UTC), contar TODAS las hipótesis probadas, corrección BH. Liquidar siempre con el resultado oficial. Un mercado se acepta solo si ambos lados rinden ≈ −margen (nunca elegir la lectura por el beneficio).
- CLAUDE.md del repo manda: leer docs/CONTEXTO.md; producción (ST3, ST5, ST0) no se toca sin pruebas y aviso; la sombra nunca envía a Telegram; `PYTHONPATH=src python -m pytest -q` debe pasar antes de publicar; se publica directo a `main`; NUNCA leer ni exponer `users.json`; el token del bot de prueba NUNCA se escribe en ningún archivo (secreto de GitHub `VECTIQ_LAB_TOKEN`).
- Atribución de commits: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` y `Claude-Session: https://claude.ai/code/session_01NKHJp7NDzyez79CkUr2b1u`.

## 3. Qué hay y en qué estado (16/12)
- Producción (bot operativo, no tocar): ST3, ST5, ST0 + conjunta (stc). Ledgers públicos en el release `ledger` de GitHub (st3.sqlite, st5.sqlite, st0.sqlite, masters.sqlite, lab.sqlite…).
- Bot de prueba privado (`Bot_prueba_vectiq`, solo el dueño; comando `/resumen`): 
  - **LAB (azul C1)**: regresión logística congelada, ~135 alertas/día, una por partido, etiquetas de nivel A+/A/B/C por probabilidad (x2/x1,5/x1/x0,5). En vivo 15/12: ~55 %, +15 %.
  - **🔷 AZUL-P (desplegada 16/12)**: misma azul pero cruza el partido por probabilidad p ≥ 0,576 con el mismo suelo EV ≥ 0,139 (≈106 alertas/día esperadas). Si coincide con la alerta azul del partido solo se marca "🔷 también AZUL-P" en la alerta azul; si es otra apuesta (otro set o línea) llega como "AZUL-P". Tabla `pbets` en lab.sqlite.
  - **PRUEBA JUGADOR (J1)**: Under de puntos por jugador prepartido. Casi el 87 % de sus partidos están también en la azul (correlación 0,76).
  - **⭐ SELECTA**: descartada por el dueño; sigue registrando.
- Nombres de jugadores tocables (copiar al portapapeles) en las alertas del bot de prueba.

## 4. Hallazgos verificados (resumen; detalle en lab/INFORME_TRAMOS.md, lab/AZUL_MEMORIA.md, lab/WIDE_MEMORIA.md)
- El error explotable en TT es la **distribución de puntos** (la casa sobrestima: centro prepartido ~109,3 vs real ~104–105): Under del total y Under del total por jugador. Ganador, hándicap y mercados por set están bien precios.
- La azul se estima ~56 % por alerta; la probabilidad p del modelo está calibrada (pendiente ≈ 1): acierto real por banda p≥.60 ≈ 65 %, .58–.60 ≈ 58 %, .54–.58 ≈ 54 %, <.54 ≈ 51 %. El horario NO importa (χ² 3,5/8 gl). Las alertas A+ son sobre todo tras el set 3.
- **Política p-primero** (AZUL-P): walk-forward W48–W50 a ~106/día 61,7 % (63/63/58) ROI +16,8 %, racha máx 6; ciego real 14–15/12: 61,5 % (192 alertas) vs azul 55,8 %. Gradient boosting sobre las mismas 35 variables NO mejora → hace falta información nueva (estilo de jugador, interacción entre los dos, líneas por jugador de la casa, fatiga de sesión).
- Wide (multideporte): ~1.470 pruebas, 0 ventajas (estáticos: total, hándicap, ganador, totales por equipo; fútbol corto con serie temporal completa; mercados por set de TT). Fútbol corto: sesgo real pero pequeño (el margen se carga en local/visitante/Over; empate y Under salen casi justos, EV≈0). Candidato vigilado: Under de hockey ruso MNHL.
- Deportes que son generadores de azar (cartas, carreras, atletismo virtual, WWE, "Random…") se excluyeron de la captura wide el 15/12.

## 5. PROTOCOLO de revisión (≈ 21–23/12, o antes si el dueño lo pide) — preregistrado
Datos: descargar `lab.sqlite` del release `ledger` (tablas `bets` azul, `pbets` AZUL-P, `jbets`, `sbets`). Misma liquidación para todos (columna `result` W/L/P, `pnl` a 1 unidad).
1. Comparar `bets` vs `pbets` en el MISMO periodo: alertas/día, acierto, ROI, unidades/día, racha perdedora máxima, peor bloque de 20, días positivos, acierto por día (no debe bajar de 58 % sostenidamente).
2. **AZUL-P se adopta** (sustituye a la azul como flujo principal) si: acierto ≥ azul + 2 pp, acierto total ≥ 58 %, ROI ≥ +10 %, unidades/día ≥ 70 % de las de la azul y ningún día con acierto < 45 % en ≥ 30 alertas. Si no, se mantiene la azul y se refina.
3. Elegir stake con la escalera por nivel (x2/x1,5/x1/x0,5) y comprobar con Kelly fraccionado en el historial.
4. Si las dos fallan, autopsia partido a partido antes de tocar nada (no perseguir ruido: un tramo de 20 alertas con 35 % de acierto es esperable de vez en cuando).
5. Actualizar esta memoria con el veredicto y los números.

## 6. Pendiente / siguiente (por prioridad)
1. Información nueva para la azul (todo medido contra el pasado): estilo/ritmo por jugador, interacción de los dos jugadores, fatiga de sesión, líneas por jugador de la casa (G15/G62), detectar días en que la casa corrige su error (sensor CALIBRA ya lo muestra). Regla: cada mejora debe subir también W48–W50.
2. Carteras: contar alertas correlacionadas (mismo partido) como una; teoría de carteras con la página que el dueño compartirá.
3. Seguridad diferida: users.json/session.json son assets públicos del release `ledger` (cifrar); hueco de ~11–13 min sin apuestas cada 5h26 en el relevo; freno ST5.
4. El dueño traerá un **prompt y la respuesta de una colaboradora** (otro chat/LLM) para que lo leas todo, asumas los roles, instales herramientas, uses MCP (hay OpenAlex y Wolfram disponibles para literatura y matemática) y conectores. Léelo entero antes de actuar y ejecútalo desde el punto en que estamos (esta memoria), sin repetir lo ya descartado.

## 7. Trampas conocidas (no repetir)
- Mirar adelante (look-ahead): un filtro "azul y PP coinciden" parecía +34 % y era artefacto de usar alertas posteriores.
- Resultados con la cinta de último estado pierden puntos finales: usar resultados oficiales o partido completo (FS ≥ 4).
- Lecturas invertidas de mercados (par/impar) y funciones de marcador equivocadas dan "ventajas" de +50–100 % falsas.
- Hipótesis ya muertas para la azul (no filtran mejor que quitar al azar): rasgos de la verde, sets aplastados, ligas/mujeres/nombres, topes de apuestas abiertas, precio ≤ 2,20, apuesta de rescate al Over (−26 %), resultado previo predice el siguiente (no), horario (no).

## 8. Pasada "científica" 16/12 (prompt de la colaboradora; chat leído entero)
- Qué es: la colaboradora NO inspeccionó el repo; aportó literatura y 5 líneas (jugador dinámico, pareja/no transitividad, distribución generativa del total, decisión secuencial, regresión simbólica) + regla de oro: el 60 % es dirección, no resultado obligatorio (evita sobreajuste). Papers verificados en OpenAlex (8/10 existen: MOT-SR, LLM-PySR, conformal secuencial, Dynamic BT, PNAS "More you automate", Dominicy-Ley-Swan). NO encontrados: JMLR "no transitividad" y resumen de congreso "Does Momentum Matter" (sin verificar; no citar).
- Herramientas: instalados sympy, numba, statsmodels, duckdb, gplearn, pysr (PySR sin Julia: host julialang bloqueado → usar gplearn). Wolfram y OpenAlex disponibles como MCP.
- Scripts: lab/scripts/pd_tabla.py, pd_feat.py, pd_wf.py, pd_incr.py, pd_regimen_sr.py (datos en /home/claude/data/pd_*.pkl; 27.597 partidos completos, 8 semanas).
- Resultados (≈12 hipótesis, 0 supervivientes claras):
  * Residuo prepartido (final − centro de la casa): media −5,6, sd 21,3. Pendiente final~centro = 0,40 ±0,06 (estable 0,24–0,52 por semana): la variación de la línea de la casa es sobre todo ruido (sd del centro solo 2,3 pts), PERO la azul ya lo absorbe (coef extra −0,01, t −0,09).
  * Estado dinámico de jugador/pareja/fatiga/revancha (walk-forward, ridge): mejora RMSE 0,34 % (5/5 semanas; placebo −0,34 %). Sobre alertas azul (2.423): coef 0,58 (t 1,3–1,5), por semana 0,17/0,12/1,42; quintil superior +1 pp, inferior −2,7 pp → candidato débil, NO eureka. Re-probar con más semanas / en sombra.
  * Regimen de liga (residuo reciente 20/60 partidos): 0 %. Regresión simbólica gplearn sobre el residuo: −0,06 %.
  * Rachas: no hay dependencia (coef por pérdida previa 0,001, t 0,06); racha máx observada 8 vs simulada media 9 (p95 12) → rachas = varianza normal, no reaccionar.
- Veredicto: la información prepartido de jugadores/parejas ya está casi agotada; el mayor margen sigue estando en la política p-primero y en información EN VIVO (puntos del set, ritmo), no en el historial.

## 9. Segunda fase (mandato de la colaboradora, 16/12) — ejecutado parcialmente
- **AZUL-P congelada como referencia**: código en commit a30735d (`lab_live.py`, `laboratorio.py`), modelo C1 (logística, 35 variables), cruce por p >= 0,576 con EV >= 0,139, una apuesta por partido, solo bot de prueba. La publicación en `main` (GitHub Blessed-200/Vectiq) fue autorizada por el dueño en CLAUDE.md; los commits de esta sesión tocan solo `lab/` y el bot de prueba, NUNCA producción (ST3/ST5/ST0).
- **Corrección de lenguaje**: NO está demostrado que la información previa esté agotada. Lo demostrado: las representaciones probadas no añaden información detectable; con las alertas actuales hay POCA POTENCIA: coef 0,58 de r_hat con SE 0,44 → se necesitan ~10.900 alertas (~81 días de azul) para detectarlo al 80 %; ~3.700 (27 días) si el coef real fuera 1,0. Con reglas propias (walk-forward W49–W50): dLogLoss +0,0020 (peor), dBrier +0,0010 (peor), AUC 0,532→0,534 / 0,558→0,559 (casi igual). Resolución de p entre alertas muy baja (AUC 0,53–0,56).
- **Paper no transitivo**: existe (arXiv:2501.07437, Lee y Chen, LSE; preprint 2025). La entrada JMLR no está indexada en OpenAlex. El resumen de congreso sobre momentum sigue sin verificar.
- **Ley de sesión (resultado clave, `lab/scripts/info_incremental.py`)**: P(sesión > 0) ≈ Φ(ROI·√n/σ) con σ = 1,06 por apuesta y ROI 0,19. A ~6 apuestas/hora, una sesión de 60 min es positiva solo ~67 % (medido: 66 % azul, 64 % AZUL-P; 120 min ≈ 70 %). Para 80 % hacen falta ~23 apuestas en la sesión; para 90 %, ~53. El suelo de "curva estable" lo fija el VOLUMEN × ROI, no solo el acierto. Subir el acierto recortando volumen NO mejora la probabilidad de sesión positiva (AZUL-P 59 %: 64 % a 60 min vs azul 66 %).
- **Evaluador de sesiones** (`lab/scripts/sesiones.py`, W48–W50 walk-forward, entradas cada 5 min): azul 2.842 alertas, 55,7 %, MDD 19,9u, Ulcer 4,5, máx. tiempo bajo el agua 29 h, rachas >=4: 2,95/día, >=6: 0,67/día, máx 10; AZUL-P offline (p>=0,576 fijo) 2.834 alertas (~135/día en W48–W50, vs ~96/día en los días ciegos: el volumen del umbral fijo varía por semana, vigilar), 59,1 %, ROI +17,6 %, MDD 21,2u, rachas >=6: 0,52/día, máx 9. Escalera de niveles sube mediana de sesión pero ensancha p10/ES5 %.
- **Modelo punto a punto**: ya probado el 15/12 (ver INFORME_TRAMOS.md): PP solo ≈ azul; azul+PP mejora el log loss pero por márgenes mínimos. No repetir; ampliar solo con estados latentes y semi-Markov si se recolecta más información.
- **Pendiente de este mandato (no hecho aún)**: atlas de errores (sets vs intensidad), valor de la información en vivo por etapa, curvas riesgo-cobertura formales, Lee-Chen de bajo rango sobre residuos de pareja, búsqueda simbólica orientada a un fenómeno concreto (PySR bloqueado por falta de Julia: host julialang bloqueado; gplearn funciona).
