# NETMAP — mapeador de red para descubrir APIs (fetch · XHR · WebSocket · SSE)

Solo lectura: no cambia lo que hace la página. Guarda en el navegador (IndexedDB, sobrevive a recargas) y exporta **2 archivos**:
- `netmap_<sitio>_<fecha>.map.json` → el mapa (pequeño): endpoints, frecuencia de refresco, parámetros y sus valores (p. ej. `sports=10`), esquema JSON, muestras, WebSockets, y **qué clic/pantalla provocó cada llamada**.
- `netmap_<sitio>_<fecha>.raw.jsonl.gz` → muestras crudas (para estudiar formatos); con el modo FULL puede ser una "cinta".

## Uso (2 formas)
**A) Consola (la rápida)**: abre el sitio → F12 → Consola → pega TODO `netmap.js` → Enter. Aparece una barra abajo a la izquierda. Si la página ya abrió sus conexiones (WebSocket), recarga con F5 *después* de instalarlo con la forma B, o navega a otra pantalla: los WebSocket nuevos sí se capturan.
**B) Userscript (la completa, captura desde el primer milisegundo)**: instala Tampermonkey, crea un script nuevo, pega `netmap.js` y cambia la línea `@match` por el dominio real (p. ej. `https://*.tudominio.com/*`). Se activa solo en cada carga.

## Cómo capturar (5-10 minutos por deporte bastan para el mapa)
1. Entra a la sección **En vivo** de un deporte, espera ~1 min viendo partidos. Pulsa **🏷 Marca** y escribe el deporte (p. ej. "Voleibol en vivo"). Haz esto cada vez que cambies de deporte o pantalla.
2. Abre 1-2 partidos con sus mercados (totales, hándicap…) y espera 1 min en cada uno (marca "Voleibol partido abierto").
3. Para un deporte candidato, activa **⏺ Full** y déjalo 30-120 min en la pantalla En vivo (guarda TODAS las respuestas, formato "cinta"). Desactívalo luego.
4. Pulsa **⬇ Exportar** (o `NETMAP.export()`); se descargan los 2 archivos. Envíame el `.map.json` primero (y el `.raw.jsonl.gz` si pesa menos de ~25 MB).

## Comandos (consola)
`NETMAP.mark("texto")` · `NETMAP.export()` · `NETMAP.exportMap()` · `NETMAP.full(true, /regex/, minutos)` · `NETMAP.full(false)` · `NETMAP.top()` · `NETMAP.ws()` · `NETMAP.status()` · `NETMAP.pause()` · `NETMAP.clear()` · `NETMAP.help()`

## Privacidad (lo que se enmascara / no se guarda)
- Cabeceras `cookie`, `authorization`, tokens; parámetros y claves JSON tipo `token`, `password`, `email`, `phone`, `balance`, `user_id`, `session`, `sid`…; correos y JWT dentro de textos.
- Endpoints de cuenta/pagos/cupones/login (`/user`, `/account`, `/balance`, `/payment`, `/cashier`, `/auth`, `/coupon`, `/ticket`…): se guarda solo que existen, **sin cuerpo**.
- No registra teclas, campos de formulario ni lo que escribes; los clics guardan solo el texto del botón (80 caracteres).
- Aun así **abre el `.map.json` antes de enviarlo** y borra lo que no quieras compartir. Mejor navegar **sin iniciar sesión** si la sección En vivo lo permite.

## Límites conocidos
- WebSocket dentro de Web Workers no se ve (queda registrada la URL del Worker). Cuerpos binarios: solo tamaño/cabecera.
- Si la página se abrió *antes* de instalar el script, lo ya cargado no se captura (usa la forma B o recarga).
- Tope de crudos: 400 MB (luego sigue el mapa). Se puede cambiar en `CFG` al inicio del archivo.
