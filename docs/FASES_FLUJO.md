# Guía de Fases del Flujo (Logos, TEXTO 2, Captura de Página, `LOGOPDF` y `lupa`)

Este documento documenta el mapa fase por fase del portal. El agente de Vision Bot ejecuta las instrucciones activas desde [fases-menu-logos-pdf.md](../skills/fases-menu-logos-pdf.md) y [guardar-archivo.md](../skills/guardar-archivo.md), usando [plantillas](../plantillas) en modo solo lectura.

## Regla principal
En el **Menú principal** lateral izquierdo, la detección se basa en los **logos/iconos** (`fase_01_hoja_lista.png` .. `fase_14_cuaderno_lapiz.png`), y el **nombre real visible** de la sección se utiliza para crear automáticamente su subcarpeta en Windows (`carpeta_activa`).

## Fase 0 — Ingreso por RUC y entrada al sistema
1. Seleccionar `R.U.C.` si no tiene el centro azul.
2. Ingresar los 13 dígitos en `INGRESE EL RUC` sin `Enter`.
3. Resolver el autocompletado amarillo (si no aparece, borrar el último dígito, reescribirlo con evento VK real y hacer clic de inmediato en el recuadro amarillo).
4. Pulsar `Consultar` (pausa manual si aparece CAPTCHA).

## Flujo detallado — TEXTO 2 (`fase_02_dos_personas.png`, dos personitas azul y rojo)
1. **Entrar a TEXTO 2:** Cerrar cualquier modal previo y pulsar `fase_02_dos_personas` (o el texto azul a su derecha si el enlace JSF lo requiere).
2. **Crear subcarpeta con el nombre real en Windows:** `usar_skill: preparar_carpeta` con `{"subcarpeta": "<NOMBRE_REAL_TEXTO_2>"}` → crea `<carpeta_base>\<NOMBRE_REAL_TEXTO_2>\` y la fija como `carpeta_activa`.
3. **Captura de pantalla completa SOLO de la página:** `usar_skill: guardar_captura` con `{"nombre": "CAPTURA_<NOMBRE_REAL_TEXTO_2>_{ruc}.png", "scroll_completo": true}` → recorta barra de tareas y barra superior de Chrome, captura toda la página con scroll automático si es larga, regresa arriba y guarda el PNG en `carpeta_activa`.
4. **Certificado general de TEXTO 2:**
   - `Imprimir certificado` (`certificado`) → atender **la casilla** (`CASILLA 1` / `CASILLA 2`, o pausa `manual` si es CAPTCHA anti-bot) → `Continuar` (`continuar`).
   - En el visor PDF: `impresora` → `Save` (`guardar`) → en **Save As / Guardar como** usar `guardar_dialogo` (`CERTIFICADO_<NOMBRE_REAL_TEXTO_2>_{ruc}.pdf` en `carpeta_activa`) → `verificar_archivo`.
5. **Cerrar ventanas abiertas dentro de la pestaña:** Cerrar los modales/visores abiertos (`X` / `Cerrar` / `escape`) para regresar a la interfaz normal de TEXTO 2.
6. **Descargar todos los `LOGOPDF` presentes en TEXTO 2:**
   - Enumerar cada `LOGOPDF` visible (de arriba hacia abajo + `scroll` si hay más filas).
   - Por cada `LOGOPDF`: clic en `LOGOPDF` → atender **la casilla** → `Continuar` → `impresora` → `Save` → `guardar_dialogo` (en la misma `carpeta_activa` con nombre único `PDF_01_...`, `PDF_02_...`) → `verificar_archivo` → cerrar ventanas abiertas dentro de la pestaña y pasar al siguiente `LOGOPDF`.

## Mapa general de Fases 1 a 14 (`plantillas/fase_XX_*.png`)

| Fase | Plantilla | Logo visual | Estado del flujo |
|---|---|---|---|
| Fase 1 | `fase_01_hoja_lista.png` | Hoja con viñetas naranjas y líneas azules | Validado (`INFORMACION_GENERAL_{ruc}.pdf`) |
| Fase 2 | `fase_02_dos_personas.png` | Dos personas (azul y rojo) | **Configurado completo** (subcarpeta + captura página + certificado + cada `LOGOPDF`) |
| Fase 3 | `fase_03_tres_personas.png` | Tres personas (verde, rojo, azul) | Pendiente de detallar con tus indicaciones |
| Fase 4 | `fase_04_dos_hojas.png` | Dos hojas blancas superpuestas | Base lista (`lupa.png` + `LOGOPDF.png`), pendiente de detallar |
| Fase 5 | `fase_05_perfiles.png` | Dos perfiles laterales (amarillo y blanco) | Pendiente de detallar |
| Fase 6 | `fase_06_tabla.png` | Tabla/cuadrícula con cabecera verde | Pendiente de detallar |
| Fase 7 | `fase_07_organigrama.png` | Organigrama negro/amarillo | Pendiente de detallar |
| Fase 8 | `fase_08_calendario.png` | Calendario azul | Pendiente de detallar |
| Fase 9 | `fase_09_mundo.png` | Globo terráqueo celeste y verde | Pendiente de detallar |
| Fase 10 | `fase_10_visto_verde.png` | Visto bueno / check verde (`✔`) | Pendiente de detallar |
| Fase 11 | `fase_11_menu_pdf.png` | Icono PDF en el menú principal | Pendiente de detallar |
| Fase 12 | `fase_12_alerta.png` | Triángulo amarillo de alerta (`!`) | Pendiente de detallar |
| Fase 13 | `fase_13_moneda.png` | Símbolo de dólar verde (`$`) | Pendiente de detallar |
| Fase 14 | `fase_14_cuaderno_lapiz.png` | Cuaderno azul con lápiz amarillo | Pendiente de detallar |
