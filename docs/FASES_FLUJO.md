# Guía de Fases del Flujo (Logos, Fase 2, `LOGOPDF` y `lupa`)

Este documento sirve como mapa de referencia para ampliar paso a paso el flujo del portal conforme se agreguen nuevas capturas. El agente de Vision Bot carga las instrucciones operativas desde [fases-menu-logos-pdf.md](../skills/fases-menu-logos-pdf.md) y utiliza las plantillas limpias de [plantillas](../plantillas) en modo solo lectura.

## Regla principal
En el **Menú principal** lateral izquierdo, la detección se basa en los **logos/iconos** de cada fila (`fase_01_hoja_lista.png` .. `fase_14_cuaderno_lapiz.png`) y no en el texto que aparezca a su lado. Si un ítem de menú JSF requiere clic sobre el enlace de texto en vez del icono, el agente pulsa automáticamente a la derecha del logo detectado (`+25` en escala `0..1000`, misma altura `y`).

## Fase 0 — Ingreso por RUC y entrada al sistema
1. Seleccionar `R.U.C.` si no tiene el centro azul.
2. Ingresar los 13 dígitos en `INGRESE EL RUC` sin `Enter`.
3. Resolver el autocompletado amarillo (si no aparece, borrar el último dígito, reescribirlo con evento VK real y hacer clic de inmediato en el recuadro amarillo).
4. Pulsar `Consultar` (pausa manual solo si aparece CAPTCHA).
5. Esperar a que cargue el expediente con el **Menú principal** de logos (inicia por defecto en **Fase 1**).

## Transición Fase 1 → Fase 2 y protocolo de Fase 2 (`fase_02_dos_personas.png`)
1. **Cerrar visores abiertos de Fase 1:** Tras guardar `INFORMACION_GENERAL_{ruc}.pdf` y confirmar con `verificar_archivo`, cerrar cualquier modal/visor PDF (`X`, `Cerrar` o `escape`) para que el **Menú principal** izquierdo vuelva a quedar libre.
2. **Entrar a Fase 2:** Clic en el control OpenCV `fase_02_dos_personas` (o ~35 px a su derecha sobre el enlace azul si la vista derecha no cambia al primer clic).
3. **Descargas en Fase 2 (Administradores / Representantes):**
   - Si existe botón general de reporte/impresión de la sección, abrirlo y guardarlo con `guardar_dialogo` como `ADMINISTRADORES_ACTUALES_{ruc}.pdf`.
   - Escanear todas las instancias de `LOGOPDF.png` en las filas de la tabla (de arriba hacia abajo, usando `probar_plantilla_opencv` si hay varias filas y `scroll` `delta: -5` si hay más registros abajo).
   - Por cada fila con `LOGOPDF`: abrir visor → `impresora` → `Save` → `guardar_dialogo` (`FASE02_DOC1_{ruc}.pdf`, `FASE02_DOC2_{ruc}.pdf`, …) → `verificar_archivo` → cerrar visor para volver a la tabla.
   - Si Fase 2 no tiene registros ni `LOGOPDF`, avanzar sin bloquearse a **Fase 3 (`fase_03_tres_personas.png`)**.

## Mapa de Fases 1 a 14 (`plantillas/fase_XX_*.png`)

| Fase | Plantilla | Logo visual | Iconos internos clave | Nombres de salida sugeridos |
|---|---|---|---|---|
| Fase 1 | `fase_01_hoja_lista.png` | Hoja con viñetas naranjas y líneas azules | `impresora.png`, `LOGOPDF.png` | `INFORMACION_GENERAL_{ruc}.pdf` |
| Fase 2 | `fase_02_dos_personas.png` | Dos personas (azul y rojo) | `impresora.png`, `LOGOPDF.png` | `ADMINISTRADORES_ACTUALES_{ruc}.pdf`, `FASE02_DOCn_{ruc}.pdf` |
| Fase 3 | `fase_03_tres_personas.png` | Tres personas (verde, rojo, azul) | `LOGOPDF.png` | `FASE03_DOCn_{ruc}.pdf` |
| Fase 4 | `fase_04_dos_hojas.png` | Dos hojas blancas superpuestas | `lupa.png`, `LOGOPDF.png` | `FASE04_DOCn_{ruc}.pdf` (abre cada `lupa` y descarga sus `LOGOPDF`) |
| Fase 5 | `fase_05_perfiles.png` | Dos perfiles laterales (amarillo y blanco) | `LOGOPDF.png` | `FASE05_DOCn_{ruc}.pdf` |
| Fase 6 | `fase_06_tabla.png` | Tabla/cuadrícula con cabecera verde | `LOGOPDF.png` | `FASE06_DOCn_{ruc}.pdf` |
| Fase 7 | `fase_07_organigrama.png` | Organigrama negro/amarillo | `LOGOPDF.png` | `FASE07_DOCn_{ruc}.pdf` |
| Fase 8 | `fase_08_calendario.png` | Calendario azul | `LOGOPDF.png` | `FASE08_DOCn_{ruc}.pdf` |
| Fase 9 | `fase_09_mundo.png` | Globo terráqueo celeste y verde | `LOGOPDF.png` | `FASE09_DOCn_{ruc}.pdf` |
| Fase 10 | `fase_10_visto_verde.png` | Visto bueno / check verde (`✔`) | `LOGOPDF.png` | `FASE10_DOCn_{ruc}.pdf` |
| Fase 11 | `fase_11_menu_pdf.png` | Icono PDF en el menú principal | `LOGOPDF.png`, `certificado.png` | `FASE11_CERTn_{ruc}.pdf` |
| Fase 12 | `fase_12_alerta.png` | Triángulo amarillo de alerta (`!`) | `LOGOPDF.png` | `FASE12_DOCn_{ruc}.pdf` |
| Fase 13 | `fase_13_moneda.png` | Símbolo de dólar verde (`$`) | `LOGOPDF.png` | `FASE13_DOCn_{ruc}.pdf` |
| Fase 14 | `fase_14_cuaderno_lapiz.png` | Cuaderno azul con lápiz amarillo | `LOGOPDF.png` | `FASE14_DOCn_{ruc}.pdf` |

## Plantillas globales de acción dentro de cada fase
- **`plantillas/LOGOPDF.png`:** Icono de PDF en filas/campos descargables. OpenCV detecta múltiples instancias simultáneas (`max_por_plantilla=6`, `max_resultados=32`, o hasta 10 ordenadas de arriba hacia abajo con `probar_plantilla_opencv`).
- **`plantillas/lupa.png`:** Icono de lupa para abrir detalles o subdocumentos (especialmente en **Fase 4**).
