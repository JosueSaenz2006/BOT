# Guía Completa de Fases del Flujo (Fase 0 a Fase 14)

Este documento resume la arquitectura completa de todas las fases del portal para presentar y operar Vision Bot de extremo a extremo. Las instrucciones ejecutables del agente viven en [fases-menu-logos-pdf.md](../skills/fases-menu-logos-pdf.md) y [guardar-archivo.md](../skills/guardar-archivo.md), apoyándose en las plantillas OpenCV de [plantillas](../plantillas).

## Plantillas clave en `plantillas/`
- **Menú lateral (14 logos):** `fase_01_hoja_lista.png` … `fase_14_cuaderno_lapiz.png`
- **Descarga y navegación:** `LOGOPDF.png`, `LOGOPDF_rojo.png`, `lupa.png`, `certificado.png`, `generar_certificado.png`, `exportar_pdf.png`, `exportar_excel.png`, `CASILLA 1.png`, `CASILLA 2.png`, `continuar.png`, `boton_verde_check.png`, `boton_cerrar.png`, `impresora.png`, `guardar.png`
- **Paginación y retorno de pestañas:** `paginador_selector.png`, `paginador_siguiente.png`, `pestana_portal_sc.png`

## Reglas transversales (velocidad, anti-bucle y hasta 200+ archivos)
1. **Subcarpetas por nombre real (`carpeta_activa`):** cada fase crea su propia subcarpeta con `preparar_carpeta` (`{"subcarpeta": "<NOMBRE_REAL>"}`) donde se guardan su captura de página, certificados, PDFs y Excels.
2. **Anti-bucle en pestañas nuevas:** tras guardar un PDF desde una pestaña emergente (ej. `Microso...`), `guardar_dialogo` cierra automáticamente la pestaña extra (`Ctrl+W`, sin cerrar jamás `PORTAL DE INFORMACIÓN`) y regresa al portal principal. También existe `usar_skill: "volver_pestana_portal"` (usado en Fase 12 y como respaldo).
3. **Máxima cantidad por página:** en tablas con paginador (`1-15 de 18 filas`), abrir `paginador_selector` y seleccionar el **mayor número disponible** (`20`/`50`/`100`, justo arriba de `*`) y usar `paginador_siguiente` (`>>`) cuando haya más páginas.
4. **Escalado a 200+ archivos:** el motor amplía automáticamente el límite hasta **2000 pasos** (`+25` progresivos), mantiene `resumen_guardados` por subcarpeta en cada turno y usa escaneo OpenCV acelerado (salida temprana en escala `1.0`, hasta 15 instancias por plantilla y 45 controles por pantalla) + JPEG `1024 px` calidad `80`.

## Mapa completo Fase 0 a Fase 14

| Fase | Logo en `plantillas/` | Flujo exacto |
|---|---|---|
| **Fase 0** | `ruc.png`, `campo_ruc.png`, `consultar.png` | Seleccionar `R.U.C.` → 13 dígitos → sugerencia amarilla (con recuperación último dígito) → `Consultar` (`manual` si hay CAPTCHA). |
| **Fase 1** | `fase_01_hoja_lista.png` | Subcarpeta propia + `guardar_captura` + `Imprimir información` → `INFORMACION_GENERAL_{ruc}.pdf`. |
| **Fase 2** | `fase_02_dos_personas.png` | Subcarpeta propia → `guardar_captura` solo página → `Imprimir certificado` → casilla → `Continuar` → `boton_verde_check` si sale → imprimir/guardar → cerrar modales / `volver_pestana_portal` → descargar cada `LOGOPDF` / `LOGOPDF_rojo`. |
| **Fase 3** | `fase_03_tres_personas.png` | Subcarpeta propia → **1.º** `Imprimir certificado` → abrir `paginador_selector` y elegir máximo numérico (`20`/`50`/`100`) → descargar todos los `LOGOPDF` sin repetir (`>>` si hay más páginas). |
| **Fase 4** | `fase_04_dos_hojas.png` | Subcarpeta propia → verificar que no hay certificado → elegir máximo en `paginador_selector` → por cada **`lupa`**: clic `lupa` → casilla → `Continuar`/`boton_verde_check` → `guardar_captura` del modal → `scroll` a **Documentos** → máximo en `paginador_selector` interno (`100`) → descargar PDF 1..N (`LOGOPDF_rojo`) → clic en **`boton_cerrar`** → siguiente `lupa`. |
| **Fase 5** | `fase_05_perfiles.png` | Subcarpeta propia → solo `guardar_captura` + **Imprimir certificado**. |
| **Fase 6** | `fase_06_tabla.png` | Subcarpeta propia → `guardar_captura` → **`exportar_pdf`** + **`exportar_excel`** (PDF y Excel en la misma subcarpeta). |
| **Fase 7** | `fase_07_organigrama.png` | **Igual que Fase 6:** subcarpeta propia → `guardar_captura` → **`exportar_pdf`** + **`exportar_excel`**. |
| **Fase 8** | `fase_08_calendario.png` | Subcarpeta propia → `guardar_captura` → bajar al paginador, leer total (hasta 200+ archivos), elegir máximo numérico (`50`/`100`) y descargar cada `LOGOPDF` / `LOGOPDF_rojo` recorriendo páginas con `>>` hasta completar el total. |
| **Fase 9** | `fase_09_mundo.png` | Subcarpeta propia → revisar si hay archivos o botones (`Imprimir certificado`, `PDF`, `Excel`); si no hay, sacar `guardar_captura` y seguir a Fase 10. |
| **Fase 10** | `fase_10_visto_verde.png` | Subcarpeta propia → `guardar_captura` → **`generar_certificado`** → casilla/`Continuar` → imprimir y guardar. |
| **Fase 11** | `fase_11_menu_pdf.png` | **Similar a Fase 8:** subcarpeta propia → ver cantidad total y máximo en `paginador_selector` → descargar todos los `LOGOPDF` (PDF 1..N, paginando con `>>`). |
| **Fase 12** | `fase_12_alerta.png` | Subcarpeta propia → abre página/pestaña nueva → solo `guardar_captura` → **`volver_pestana_portal`** para regresar a `PORTAL DE INFORMACIÓN`. |
| **Fase 13** | `fase_13_moneda.png` | **Copia de Fase 11 y Fase 8:** subcarpeta propia → ver cantidad total y máximo en `paginador_selector` → descargar todos los `LOGOPDF`. |
| **Fase 14** | `fase_14_cuaderno_lapiz.png` | **Idéntica a Fase 9:** revisar si hay archivos/botones; si no hay, `guardar_captura` y finalizar (`fin`). |
