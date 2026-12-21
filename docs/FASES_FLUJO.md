# Guía de Fases del Flujo (Logos, `LOGOPDF` y `lupa`)

Este documento sirve como mapa de referencia para ampliar paso a paso el flujo del portal cuando se agreguen nuevas capturas. El agente de Vision Bot lee las instrucciones ejecutables desde [fases-menu-logos-pdf.md](../skills/fases-menu-logos-pdf.md) y utiliza las plantillas limpias de `plantillas/` en modo solo lectura.

## Regla principal
En el **Menú principal** lateral izquierdo, la detección se basa en los **logos/iconos** de cada fila y no en el texto que aparezca a su lado.

## Fase 0 — Ingreso por RUC y entrada al sistema
1. Seleccionar `R.U.C.` si no tiene el centro azul.
2. Ingresar los 13 dígitos en `INGRESE EL RUC` sin `Enter`.
3. Resolver el autocompletado amarillo (si no aparece, borrar el último dígito, reescribirlo con evento VK real y hacer clic de inmediato en el recuadro amarillo).
4. Pulsar `Consultar` (pausa manual solo si aparece CAPTCHA).
5. Esperar a que cargue el expediente con el **Menú principal** de logos.

## Mapa de Fases 1 a 14 (`plantillas/fase_XX_*.png`)

| Fase | Plantilla | Logo visual | Iconos internos clave | Notas (ampliable con futuras capturas) |
|---|---|---|---|---|
| Fase 1 | `fase_01_hoja_lista.png` | Hoja con viñetas naranjas y líneas azules | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 2 | `fase_02_dos_personas.png` | Dos personas (azul y rojo) | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 3 | `fase_03_tres_personas.png` | Tres personas (verde, rojo, azul) | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 4 | `fase_04_dos_hojas.png` | Dos hojas blancas superpuestas | `lupa.png`, `LOGOPDF.png` | Revisar cada `lupa` para abrir detalle y descargar los `LOGOPDF` |
| Fase 5 | `fase_05_perfiles.png` | Dos perfiles laterales (amarillo y blanco) | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 6 | `fase_06_tabla.png` | Tabla/cuadrícula con cabecera verde | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 7 | `fase_07_organigrama.png` | Organigrama negro/amarillo | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 8 | `fase_08_calendario.png` | Calendario azul | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 9 | `fase_09_mundo.png` | Globo terráqueo celeste y verde | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 10 | `fase_10_visto_verde.png` | Visto bueno / check verde (`✔`) | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 11 | `fase_11_menu_pdf.png` | Icono PDF en el menú principal | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 12 | `fase_12_alerta.png` | Triángulo amarillo de alerta (`!`) | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 13 | `fase_13_moneda.png` | Símbolo de dólar verde (`$`) | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |
| Fase 14 | `fase_14_cuaderno_lapiz.png` | Cuaderno azul con lápiz amarillo | `LOGOPDF.png` | Pendiente de detallar si tiene pasos extra |

## Plantillas globales de acción dentro de cada fase
- **`plantillas/LOGOPDF.png`:** Icono de PDF en filas/campos descargables. OpenCV detecta múltiples instancias simultáneas (ordenadas de arriba hacia abajo con `probar_plantilla_opencv`).
- **`plantillas/lupa.png`:** Icono de lupa para abrir detalles o subdocumentos (especialmente en **Fase 4**).

## Ciclo estándar de descarga por cada `LOGOPDF`
1. Hacer `clic` en el `LOGOPDF` pendiente.
2. En el visor: `impresora` → botón azul `Save` / `guardar`.
3. En el diálogo nativo **Save As / Guardar como** (`#32770`): `guardar_dialogo` con nombre único (`faseXX_docN_{ruc}.pdf`).
4. Confirmar en disco con `verificar_archivo`.
5. Cerrar el visor/modal para volver a la tabla de la fase y continuar con el siguiente `LOGOPDF` o `lupa`.
