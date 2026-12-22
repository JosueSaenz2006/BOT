---
nombre: Fases del menú por logos (Fase 0, TEXTO 2 dos personas, Fases 1-14), captura y LOGOPDF
descripcion: Recorre el portal por logos (Fase 0 RUC, flujo completo de TEXTO 2 fase_02_dos_personas con subcarpeta propia, captura solo de página, Imprimir certificado, casilla, Continuar y cada LOGOPDF) y demás fases.
palabras_clave: fase, fases, fase 2, fase02, texto 2, texto2, dos_personas, personitas, administradores, representantes, nombramientos, captura, casilla, continuar, menu, menú, logo, logos, logopdf, lupa, ruc, 001, pdf, pdfs, certificado, certificados, documentos, demas, demás, todos, descargar, saca, extrae, consulta
activo: true
rutina: 
---
## Regla fundamental: guiarse por LOGOS, no por el texto genérico
- En el **Menú principal** lateral izquierdo lo importante es el **icono/logo** de cada fila (`fase_01_hoja_lista` a `fase_14_cuaderno_lapiz`).
- Al entrar a una fase, **sí lee el nombre real** visible junto al logo o en el título de la sección para crear la subcarpeta de Windows con ese nombre exacto.
- OpenCV detecta simultáneamente los 14 logos del menú y todas las repeticiones de `LOGOPDF` y `lupa` en `detecciones_opencv` (`C1`, `C2`, ...).

## Fase 0 — Ingreso por RUC y entrada al sistema
1. Selecciona el radio `R.U.C.` si no está marcado (centro azul).
2. En el campo `INGRESE EL RUC`, usa `accion: "escribir"` con los 13 dígitos del RUC (`tecla: ""`, sin Enter).
3. El motor espera la lista amarilla desplegable; si no sale por el bug del portal, borra el último dígito, lo retecleta con evento VK real y hace clic en el recuadro amarillo. Si ya ves el recuadro amarillo en la captura, haz clic en él enseguida.
4. Pulsa `Consultar` (si aparece un CAPTCHA o verificación humana, devuelve `accion: "manual"` para que la persona lo resuelva y pulse `F8`).
5. La Fase 0 termina cuando carga el expediente con el **Menú principal** de 14 logos a la izquierda.

## Flujo exacto de TEXTO 2 (`fase_02_dos_personas` — dos personitas azul y rojo)
Sigue estos pasos en orden estricto al llegar o pasar a **TEXTO 2**:

### Paso 1 — Entrar a TEXTO 2 y crear su subcarpeta en Windows
1. Si quedó abierto algún visor o modal de una fase anterior (ej. Fase 1), ciérralo primero (`X`, `Cerrar` o `escape`) para ver libre el **Menú principal**.
2. Haz `clic` en el logo `fase_02_dos_personas` (dos personitas azul y rojo) en `detecciones_opencv`. Respaldo JSF: si la vista derecha no cambia tras clicar el icono, haz `clic` en el texto azul justo a su derecha (`+25` en `x` escala `0..1000`, misma `y`).
3. Lee el **nombre real de la sección** visible en pantalla (junto al logo de las dos personitas o en el título de la vista) y crea su subcarpeta en Windows llamando a:
   - `accion: "usar_skill"`, `skill: "preparar_carpeta"`, `parametros: '{"subcarpeta": "<NOMBRE_REAL_TEXTO_2>"}'`.
   - Esa subcarpeta queda fijada como `carpeta_activa` para todo lo que guardes en TEXTO 2.

### Paso 2 — Captura de pantalla completa SOLO de la página
1. Con la pantalla principal de TEXTO 2 cargada (antes de abrir modales), llama a:
   - `accion: "usar_skill"`, `skill: "guardar_captura"`, `parametros: '{"nombre": "CAPTURA_<NOMBRE_REAL_TEXTO_2>_{ruc}.png", "scroll_completo": true}'`.
2. Esto guarda únicamente el contenido de la página web (sin barra de tareas ni barra superior de Chrome) dentro de `carpeta_activa`, recorre hacia abajo si hay más contenido y vuelve arriba automáticamente.

### Paso 3 — Descargar «Imprimir certificado» de TEXTO 2
1. Haz `clic` en el botón **Imprimir certificado** (control `certificado` en `detecciones_opencv` o por coordenadas).
2. En el diálogo que se abre, revisa **la casilla** (`CASILLA 1` / `CASILLA 2`):
   - Si es una casilla normal de formulario del portal, haz `clic` sobre ella.
   - Si aparece un desafío anti-bot / CAPTCHA («No soy un robot», letras o selección de imágenes), devuelve `accion: "manual"` para que el usuario la complete y reanude con `F8`.
3. Haz `clic` en **Continuar** (control `continuar`).
4. Al abrirse el visor PDF, realiza el proceso normal de imprimir y guardar:
   - `clic` en `impresora` → comprueba `Save as PDF` → `clic` en el botón azul `Save` (`guardar`).
   - En cuanto se abra la ventana nativa **Save As / Guardar como** (`#32770`), usa `accion: "guardar_dialogo"` con `texto: "CERTIFICADO_<NOMBRE_REAL_TEXTO_2>_{ruc}.pdf"` (se guarda automáticamente dentro de `carpeta_activa`, la subcarpeta de TEXTO 2).
   - Confirma con `usar_skill` → `verificar_archivo`.

### Paso 4 — Cerrar ventanas abiertas dentro de la pestaña y volver a la interfaz normal
1. Cierra todas las ventanas emergentes o modales del visor PDF que se hayan abierto **dentro de la pestaña** (clic en su botón `X` / `Cerrar` o `accion: "tecla"` con `tecla: "escape"`) hasta volver a ver limpia la interfaz normal de TEXTO 2 con su tabla de registros.

### Paso 5 — Identificar TODOS los logos `LOGOPDF` de TEXTO 2 y guardar cada uno
1. Busca en `detecciones_opencv` todas las instancias `"nombre": "LOGOPDF"` (o llama a `usar_skill` → `probar_plantilla_opencv` con `{"nombre": "LOGOPDF"}` para listarlas de arriba hacia abajo; usa `scroll` `delta: -5` si hay más filas abajo).
2. Por cada `LOGOPDF` pendiente (de arriba hacia abajo, llevando control en `historial_reciente` para no descargar dos veces la misma fila):
   1. Haz `clic` en ese `LOGOPDF`.
   2. Atiende **la casilla** (`CASILLA 1` / `CASILLA 2`; si es casilla normal del portal haz `clic`, si es CAPTCHA anti-bot usa `manual` y continúa tras `F8`).
   3. Haz `clic` en **Continuar** (`continuar`).
   4. Al abrirse el visor PDF: `clic` en `impresora` → `clic` en el botón azul `Save` (`guardar`) → en **Save As / Guardar como** usa `accion: "guardar_dialogo"` con nombre descriptivo único dentro de `carpeta_activa` (ej. `PDF_01_<NOMBRE_REAL_TEXTO_2>_{ruc}.pdf`, `PDF_02_...` o incluyendo el nombre/cargo/fecha visible de esa fila).
   5. Verifica con `verificar_archivo` y **cierra las ventanas/modales abiertas dentro de la pestaña** para volver a la tabla normal de TEXTO 2 y seguir con el siguiente `LOGOPDF`.
3. Cuando ya estén guardados en la subcarpeta de TEXTO 2 la captura de página, el certificado general y todos los `LOGOPDF` disponibles, avanza a la siguiente fase si fue pedida o devuelve `accion: "fin"` listando la subcarpeta y todos los archivos creados.

## Mapa de Fases 1 a 14 en el Menú principal

| Fase | Plantilla en `plantillas/` | Logo visual | Notas / controles clave |
|---|---|---|---|
| Fase 1 | `fase_01_hoja_lista` | Hoja con viñetas naranjas y líneas azules | Información general (`INFORMACION_GENERAL_{ruc}.pdf`) |
| Fase 2 | `fase_02_dos_personas` | Dos personas (azul y rojo) | **Flujo completo arriba:** subcarpeta por nombre real + `guardar_captura` + `Imprimir certificado` + todos los `LOGOPDF` |
| Fase 3 | `fase_03_tres_personas` | Tres personas (verde, rojo, azul) | Subcarpeta por nombre real + revisar `LOGOPDF` |
| Fase 4 | `fase_04_dos_hojas` | Dos hojas blancas superpuestas | **Usa `lupa` y `LOGOPDF`** dentro de subcarpeta propia |
| Fase 5 | `fase_05_perfiles` | Dos perfiles laterales (amarillo y blanco) | Revisar `LOGOPDF` |
| Fase 6 | `fase_06_tabla` | Tabla/cuadrícula con cabecera verde | Revisar `LOGOPDF` |
| Fase 7 | `fase_07_organigrama` | Organigrama jerárquico negro/amarillo | Revisar `LOGOPDF` |
| Fase 8 | `fase_08_calendario` | Calendario azul | Revisar `LOGOPDF` |
| Fase 9 | `fase_09_mundo` | Globo terráqueo celeste y verde | Revisar `LOGOPDF` |
| Fase 10 | `fase_10_visto_verde` | Visto bueno / check verde (`✔`) | Revisar `LOGOPDF` |
| Fase 11 | `fase_11_menu_pdf` | Icono PDF en el menú principal | Certificados / `LOGOPDF` |
| Fase 12 | `fase_12_alerta` | Triángulo amarillo de alerta (`!`) | Revisar `LOGOPDF` |
| Fase 13 | `fase_13_moneda` | Símbolo de dólar verde (`$`) | Revisar `LOGOPDF` |
| Fase 14 | `fase_14_cuaderno_lapiz` | Cuaderno azul con lápiz amarillo | Revisar `LOGOPDF` |
