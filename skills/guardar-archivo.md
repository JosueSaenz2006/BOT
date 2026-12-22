---
nombre: Crear carpetas, subcarpetas por sección, capturas y guardar archivos en PC (C:\...)
descripcion: Crea carpetas y subcarpetas en Windows con el nombre real de cada sección (ej. TEXTO 2), captura solo la página, asigna nombres limpios y guarda archivos desde Save As / Guardar como.
palabras_clave: guardar, guardalo, guarda, crear, carpeta, carpetas, subcarpeta, directorio, nombre, nombres, renombrar, descargar, pdf, archivo, archivos, captura, screenshot, pantalla, ruta, c:, d:, exportar, save
activo: true
rutina: 
---
## 1. Creación de carpetas y subcarpetas en Windows (con `carpeta_activa`)
1. Revisa siempre `carpeta_base` y `carpeta_activa` en los datos del turno.
2. Al entrar a una sección/fase nueva (por ejemplo **TEXTO 2**), lee el **nombre real visible** de esa sección en la página o menú (ej. `Administradores actuales`) y crea su subcarpeta en Windows con:
   - `accion: "usar_skill"`, `skill: "preparar_carpeta"`, `parametros: '{"subcarpeta": "<NOMBRE_REAL_DE_LA_SECCION>"}'`.
   - Esto crea automáticamente `<carpeta_base>\<NOMBRE_REAL_DE_LA_SECCION>\` en Windows (limpiando caracteres inválidos) y la deja fija como **`carpeta_activa`**.
3. También puedes pasar una ruta absoluta `{"ruta": "C:\\Destino\\Subcarpeta"}` o anidar por RUC (`{"subcarpeta": "<RUC>\\<NOMBRE_SECCION>"}`).

## 2. Captura de pantalla SOLO de la página
- Para sacar captura completa de la página web (sin barra de tareas de Windows ni barra superior de Chrome) y guardarla directamente en `carpeta_activa`, usa:
  - `accion: "usar_skill"`, `skill: "guardar_captura"`, `parametros: '{"nombre": "CAPTURA_<SECCION>_{ruc}.png", "scroll_completo": true}'`.
  - El motor recorta únicamente el área de la página, recorre hacia abajo si hay contenido con scroll, regresa automáticamente arriba y verifica el archivo PNG.

## 3. Reglas para nombrar archivos y guardar desde «Save As / Guardar como»
1. Tras pulsar el botón azul `Save` del visor PDF y abrirse la ventana nativa `#32770` **Save As / Guardar como** (o cuando `dialogo_guardar_activo` venga informado), usa de inmediato `accion: "guardar_dialogo"` poniendo en `texto` un nombre claro y único (ej. `"CERTIFICADO_<SECCION>_{ruc}.pdf"` o `"PDF_01_<SECCION>_{ruc}.pdf"`).
2. `guardar_dialogo` guarda **automáticamente dentro de `carpeta_activa`** (la subcarpeta recién creada en Windows), limpia el campo `File name:` con `Ctrl+A` + `Retroceso`, pega la ruta completa y confirma con `Enter`.
3. NO navegues manualmente haciendo clics por el árbol de carpetas de **Save As** ni escribas en `Search Downloads`.
4. Nunca dejes nombres genéricos repetidos del navegador como `PORTAL DE INFORMACIÓN...`; nombra cada archivo con su tipo/sección/fila y extensión `.pdf`.
5. Si el navegador descargó un PDF directo a `Downloads` sin abrir diálogo, usa `usar_skill` con `skill: "mover_archivo"` y `parametros: '{"extension": ".pdf", "nombre": "<nombre_especifico>.pdf"}'` para moverlo y renombrarlo a `carpeta_activa`.

## 4. Verificación obligatoria
- Después de cada guardado (captura o PDF), confirma con `usar_skill` y `skill: "verificar_archivo"` (`parametros: '{"nombre": "<archivo>"}'` o la carpeta activa) que el archivo existe en `carpeta_activa` y tiene peso > 0 bytes antes de cerrar el visor o seguir con el siguiente documento.
