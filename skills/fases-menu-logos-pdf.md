---
nombre: Fases 0 a 14 completas por logos (captura, paginador máximo, lupa, Excel, PDF y pestañas)
descripcion: Guía completa para recorrer todas las fases (Fase 0 a Fase 14) del portal por sus logos, maximizar filas en tablas, manejar botón verde, pestañas nuevas sin bucles, Excel, lupa y hasta 200+ PDFs.
palabras_clave: fase, fases, fase 1, fase 2, fase 3, fase 4, fase 5, fase 6, fase 7, fase 8, fase 9, fase 10, fase 11, fase 12, fase 13, fase 14, texto 2, texto2, dos_personas, administradores, captura, casilla, continuar, verde, pestana, pestaña, excel, exportar, generar, paginador, cerrar, menu, menú, logo, logos, logopdf, lupa, ruc, 001, pdf, pdfs, certificado, certificados, documentos, demas, demás, todos, descargar, saca, extrae, consulta
activo: true
rutina: 
---
## Reglas globales obligatorias para TODAS las fases (0 a 14)
1. **Identificación por LOGOS del Menú principal:** En el menú lateral izquierdo localiza cada fase por su plantilla `fase_01_hoja_lista` a `fase_14_cuaderno_lapiz` en `detecciones_opencv` (respaldo JSF: si clicar el icono no cambia el panel derecho, haz clic sobre el texto azul a su derecha `+25` en `x`, misma `y`).
2. **Subcarpeta propia por fase:** Al entrar a cada fase, lee su nombre real en pantalla y ejecuta `usar_skill: "preparar_carpeta"` con `{"subcarpeta": "<NOMBRE_REAL_DE_LA_FASE>"}` para crearla en Windows y fijarla como `carpeta_activa`.
3. **Anti-bucle en pestañas nuevas y botón verde:**
   - Al pulsar un PDF/certificado + casilla + `Continuar`, si salta un aviso modal con el **botón verde de visto** (`boton_verde_check`), haz `clic` en `boton_verde_check`.
   - Si el documento abre una **pestaña nueva del navegador** (ej. `Microso...` o visor PDF, distinto a `PORTAL DE INFORMACIÓN`), realiza el guardado con `guardar_dialogo`; Vision Bot cerrará esa pestaña extra y te devolverá automáticamente a `SC PORTAL DE INFORMACIÓN` (`pestana_portal_sc`).
   - Revisa siempre `titulo_ventana_activa` y `resumen_guardados`: si ya guardaste el PDF actual y sigues en una pestaña distinta a `PORTAL DE INFORMACIÓN`, llama de inmediato a `usar_skill: "volver_pestana_portal"` (o clic en `pestana_portal_sc`). **NUNCA descargues dos veces el mismo PDF.**
   - Si se abrió un modal **dentro** de la misma pestaña del portal, ciérralo con `boton_cerrar` (`❌ Cerrar`) o `X` / `escape` antes de continuar.
4. **Paginador de tablas (`1-15 de 18 filas` / `[15 v]` / `>>`):**
   - Antes de empezar a descargar PDFs o lupas de una tabla, revisa el contador inferior (`1-X de Y filas`).
   - Haz `clic` en el selector desplegable (`paginador_selector`, flecha `v` a la derecha del número) y elige el **NÚMERO MÁXIMO disponible** justo encima de `*` (`20`, `50` o `100`).
   - Si el total de filas `Y` es mayor que la página actual (ej. 200 archivos en Fase 8 con páginas de 100), al terminar todas las filas de la página actual haz `clic` en `paginador_siguiente` (`>>`) para pasar a la página 2, 3, … hasta completar el total sin repetir ninguno.
5. **Casilla / CAPTCHA:** Si aparece `CASILLA 1` / `CASILLA 2` como casilla normal del formulario, haz clic y luego en `Continuar`. Si aparece un CAPTCHA anti-bot («No soy un robot» / imágenes / letras), usa `accion: "manual"` para que el usuario lo resuelva y continúe con `F8`.
6. **Subflujo estándar de cada `LOGOPDF` / `LOGOPDF_rojo`:**
   - `clic` en el logo PDF (`LOGOPDF` o `LOGOPDF_rojo`) → casilla → `Continuar` (`continuar`) → `boton_verde_check` si aparece → en el visor `impresora` → botón azul `Save` (`guardar`) → `guardar_dialogo` con nombre único (ej. `FASE08_PDF_001_{ruc}.pdf`) → si quedó pestaña nueva, `volver_pestana_portal` → si quedó modal interno, `boton_cerrar`.

---

## Guía exacta fase por fase (Fase 0 a Fase 14)

- **Fase 0 — Ingreso al sistema por RUC:** Radio `R.U.C.` → escribir 13 dígitos en `INGRESE EL RUC` (sin Enter) → clic en recuadro amarillo (recuperación del último dígito si no sale) → `Consultar` (`manual` si sale CAPTCHA).
- **Fase 1 (`fase_01_hoja_lista`):** Subcarpeta propia → `guardar_captura` (`scroll_completo: true`) → `Imprimir información / certificado` → guardar `INFORMACION_GENERAL_{ruc}.pdf` → cerrar visor/volver al portal.
- **Fase 2 (`fase_02_dos_personas` — dos personitas azul y rojo):**
  1. Subcarpeta propia → `guardar_captura` solo página (`scroll_completo: true`).
  2. Clic en **Imprimir certificado** (`certificado`) → casilla → `Continuar` → `boton_verde_check` si sale → imprimir/`Save`/`guardar_dialogo` (`CERTIFICADO_{ruc}.pdf`) → cerrar ventanas internas o `volver_pestana_portal`.
  3. Detectar todos los `LOGOPDF` / `LOGOPDF_rojo` de la tabla y ejecutar el subflujo estándar en cada uno sin repetir (regresando a `SC PORTAL DE INFORMACIÓN` tras cada descarga).
- **Fase 3 (`fase_03_tres_personas` — tres personitas):**
  1. Subcarpeta propia → **PRIMERO** descargar **Imprimir certificado** y guardarlo en esa subcarpeta.
  2. Revisar el contador (`1-15 de 18 filas`), abrir `paginador_selector` y seleccionar la **máxima cantidad numérica** (`20`/`50`/`100`).
  3. Descargar TODOS los `LOGOPDF` / `LOGOPDF_rojo` uno por uno (paginando con `paginador_siguiente` `>>` si hay más páginas) sin repetir ninguno.
- **Fase 4 (`fase_04_dos_hojas` — dos hojas, lupas y documentos internos):**
  1. Subcarpeta propia → comprobar si existe certificado (normalmente **no hay**).
  2. En la tabla principal, abrir `paginador_selector` y seleccionar la **máxima cantidad numérica** (`50`/`100`).
  3. Recorrer **cada `lupa`** de arriba hacia abajo (y páginas siguientes con `>>` si hay más):
     - Clic en `lupa` → casilla → `Continuar` / `boton_verde_check` si sale.
     - En la ventana modal de detalle que se abre: ejecutar `guardar_captura` (`nombre: "DETALLE_LUPA_01_{ruc}.png"`, `scroll_completo: true`) para guardar toda esa ficha.
     - Hacer `scroll` hacia abajo hasta la sección **Documentos** → si su tabla interna tiene `paginador_selector`, elegir el **máximo numérico** (`100`).
     - Descargar **todos** los `LOGOPDF_rojo` / `LOGOPDF` (PDF 1 .. PDF N, volviendo siempre a la pestaña del portal tras cada uno).
     - Hacer `clic` en **`boton_cerrar` (`❌ Cerrar`)** para cerrar el modal y seguir con la siguiente `lupa` hasta terminar todas.
- **Fase 5 (`fase_05_perfiles`):** Subcarpeta propia → **solo** `guardar_captura` (`scroll_completo: true`) + botón **Imprimir certificado** (`certificado` → casilla → `Continuar` → imprimir/`guardar_dialogo`).
- **Fase 6 (`fase_06_tabla`):** Subcarpeta propia → `guardar_captura` → clic en **`exportar_pdf`** (`Exportar a PDF`) y guardar/mover `.pdf` en `carpeta_activa` → clic en **`exportar_excel`** (`Exportar a Excel`) y guardar `.xlsx`/`.xls` (si Chrome lo descargó directo a `Downloads`, usa `mover_archivo` con `{"extension": ".xls,.xlsx", "nombre": "FASE06_EXCEL_{ruc}.xlsx"}`).
- **Fase 7 (`fase_07_organigrama`):** **Exactamente igual que Fase 6** → subcarpeta propia → `guardar_captura` → **`exportar_pdf`** + **`exportar_excel`** en su subcarpeta.
- **Fase 8 (`fase_08_calendario` — gran volumen, hasta 200+ PDFs):**
  1. Subcarpeta propia → `guardar_captura` → bajar al paginador inferior, leer el total de filas y seleccionar el **máximo numérico** en `paginador_selector` (`50`/`100`).
  2. Descargar sistemáticamente TODOS los `LOGOPDF` / `LOGOPDF_rojo` de la página actual de arriba hacia abajo (usando `scroll` y `probar_plantilla_opencv` si hace falta, y consultando `resumen_guardados` para mantener la numeración `FASE08_PDF_001_...` sin repetir).
  3. Al acabar una página, pulsar `paginador_siguiente` (`>>`) y repetir hasta completar todas las filas del total.
- **Fase 9 (`fase_09_mundo`):** Subcarpeta propia → revisar si hay archivos publicados o botones (`Imprimir certificado`, `Exportar a PDF`, `Exportar a Excel`, `LOGOPDF`). Si **no hay** archivos ni botones, sacar `guardar_captura` y pasar enseguida a Fase 10.
- **Fase 10 (`fase_10_visto_verde`):** Subcarpeta propia → `guardar_captura` → clic en **`generar_certificado`** (`Generar certificado`) → completar casilla / `Continuar` / `boton_verde_check` si salen → imprimir y guardar con `guardar_dialogo` (regresando al portal si abrió pestaña nueva).
- **Fase 11 (`fase_11_menu_pdf`):** **Igual que Fase 8** → subcarpeta propia → ver cantidad total y elegir el máximo numérico en `paginador_selector` → descargar todos los `LOGOPDF` / `LOGOPDF_rojo` (PDF 1 .. PDF N, paginando con `>>` si hace falta).
- **Fase 12 (`fase_12_alerta`):** Subcarpeta propia → al clicar `fase_12_alerta` se abre una **nueva página/pestaña** → esperar carga → sacar **solo captura de pantalla** (`guardar_captura`, `scroll_completo: true`) → llamar a **`volver_pestana_portal`** para volver a `PORTAL DE INFORMACIÓN` → pasar a Fase 13.
- **Fase 13 (`fase_13_moneda`):** **Copia de Fase 11 y Fase 8** → subcarpeta propia → ver cantidad total, elegir máximo numérico en `paginador_selector` y descargar todos los `LOGOPDF` / `LOGOPDF_rojo` (paginando con `>>` si aplica).
- **Fase 14 (`fase_14_cuaderno_lapiz`):** **Idéntica a Fase 9** → subcarpeta propia → revisar si hay archivos o botones; si no hay, sacar `guardar_captura` y cerrar devolviendo `accion: "fin"` con el resumen de `resumen_guardados`.
