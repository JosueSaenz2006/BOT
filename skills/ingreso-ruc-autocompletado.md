---
nombre: Reconocer e ingresar RUC con sugerencia amarilla
descripcion: Detecta el RUC de 13 dígitos, selecciona el parámetro R.U.C., resuelve el bug del autocompletado borrando y reescribiendo el último dígito y pulsa de inmediato el recuadro amarillo.
palabras_clave: ruc, 001, ingrese, empresa, compania, compañía, certificado, consultar, consulta, busqueda, búsqueda, parametros, parámetros, amarillo, sugerencia, digito, dígito, societario, expediente
activo: true
rutina: 
---
## 1. Reconocimiento del RUC
1. Toma el RUC exacto de 13 dígitos numéricos desde `ruc_detectado` o desde `meta`. Verifica que tenga exactamente 13 dígitos antes de escribirlo.
2. En la sección «Parámetros de búsqueda» (`Expediente` / `R.U.C.` / `Nombre`), comprueba que el selector circular `R.U.C.` tenga el punto azul activo. Si no lo tiene, haz `clic` sobre `R.U.C.` (usando su `control_opencv` `Cx` si aparece en `detecciones_opencv`, o sus coordenadas `(x, y)`).

## 2. Ingreso en «INGRESE EL RUC» sin pulsar Enter prematuro
1. Ubica la casilla blanca `INGRESE EL RUC` (por `control_opencv` en `detecciones_opencv` o en el centro visual del campo).
2. Ejecuta `accion: "escribir"` sobre ese campo con `texto: "<RUC_13_DIGITOS>"` y `tecla: ""` (NO envíes `enter`, ya que el portal requiere seleccionar la empresa en el recuadro amarillo desplegable).

## 3. Solución al bug del recuadro amarillo desplegable
1. Al usar `escribir` con los 13 dígitos, el motor busca el recuadro amarillo inferior (`codigo - RUC - RAZÓN SOCIAL`); si no aparece, borra automáticamente el último dígito, lo vuelve a teclear y hace clic en el recuadro amarillo.
2. En la siguiente captura verifica visualmente el resultado:
   - **Si el recuadro amarillo está visible debajo del campo:** haz `clic` de inmediato en el centro de la franja amarilla antes de que se cierre.
   - **Si los 13 dígitos están escritos pero NO apareció el recuadro amarillo ni se cargó la empresa (bug de la página):**
     1. Usa `usar_skill` con `skill: "autocompletar"`, `control_opencv` (o `x`, `y` del campo RUC) y `parametros: '{"ruc": "<RUC_13_DIGITOS>"}'`; o bien:
     2. Haz `clic` al final del número dentro del campo RUC, envía `accion: "tecla"` con `tecla: "retroceso"` para borrar el 13.º dígito, escribe únicamente ese último dígito con `accion: "escribir"` (`texto: "<ULTIMO_DIGITO>"`, `x: 0`, `y: 0`) y haz `clic` de inmediato sobre el recuadro amarillo apenas aparezca.
3. Una vez seleccionada la sugerencia amarilla, continúa con el botón `Consultar`. Si aparece un CAPTCHA o verificación humana, devuelve `accion: "manual"` para que el usuario lo complete y reanude con F8.
