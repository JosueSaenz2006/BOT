---
nombre: Fases del menú por logos (Fase 0, Fase 1, Fase 2 a 14), lupa y LOGOPDF
descripcion: Recorre el portal por fases (Fase 0 ingreso RUC, transición limpia a Fase 2 fase_02_dos_personas y Fases 1 a 14 guiadas por su logo) descargando todos los LOGOPDF y controles lupa.
palabras_clave: fase, fases, fase 2, fase02, dos_personas, administradores, representantes, nombramientos, menu, menú, logo, logos, logopdf, lupa, ruc, 001, pdf, pdfs, certificado, certificados, documentos, demas, demás, todos, descargar, saca, extrae, consulta
activo: true
rutina: 
---
## Regla fundamental: guiarse por LOGOS, no por el texto del menú
- En el **Menú principal** lateral izquierdo lo importante es el **icono/logo** de cada fila (`fase_01_hoja_lista` a `fase_14_cuaderno_lapiz`), más allá del texto que aparezca a su derecha.
- OpenCV detecta simultáneamente los 14 logos del menú y todas las repeticiones de `LOGOPDF` y `lupa` en `detecciones_opencv` (`C1`, `C2`, ...).

## Fase 0 — Ingreso por RUC y entrada al sistema
1. Selecciona el radio `R.U.C.` si no está marcado (centro azul).
2. En el campo `INGRESE EL RUC`, usa `accion: "escribir"` con los 13 dígitos del RUC (`tecla: ""`, sin Enter).
3. El motor espera la lista amarilla desplegable; si no sale por el bug del portal, borra el último dígito, lo retecleta con evento VK real y hace clic de inmediato en el recuadro amarillo. Si ya ves el recuadro amarillo en la captura, haz clic en él enseguida.
4. Pulsa `Consultar` (si aparece un CAPTCHA o verificación humana, devuelve `accion: "manual"` para que la persona lo resuelva y continúe con F8).
5. La Fase 0 termina cuando carga el expediente con el **Menú principal** de 14 logos a la izquierda (que suele abrirse inicialmente en **Fase 1** `fase_01_hoja_lista` — Información general).

## Transición limpia entre fases (ej. al terminar Fase 1 → pasar a Fase 2)
1. Después de guardar el PDF de la Fase 1 (ej. `INFORMACION_GENERAL_{ruc}.pdf`) con `guardar_dialogo` y `verificar_archivo`, **verifica que no haya quedado abierto ningún visor PDF modal, ventana superpuesta ni pestaña de impresión**:
   - Si el visor PDF tapa la página o el `Menú principal`, ciérralo primero (clic en `X` / botón `Cerrar` del modal, o `accion: "tecla"` con `tecla: "escape"`) hasta volver a ver libre el **Menú principal** izquierdo.
2. Busca en `detecciones_opencv` el control con `"nombre": "fase_02_dos_personas"` y haz `clic` usando su `control_opencv` (`"Cx"`).
3. **Respaldo clave en menús web JSF:** si tras hacer clic sobre el icono `fase_02_dos_personas` (o cualquier `fase_XX_...`) la siguiente captura sigue mostrando exactamente la misma sección en el panel derecho, haz `clic` directamente sobre el **texto azul situado justo a la derecha de ese logo** (misma coordenada `y` del logo y `+25` puntos en `x` sobre escala `0..1000`, equivalente a ~35 px a la derecha del icono).

## Protocolo específico de Fase 2 (`fase_02_dos_personas` — Administradores / Representantes)
1. Una vez dentro de la vista de **Fase 2**, observa el panel central/derecho:
   - **Reporte o botón general de impresión/PDF de Fase 2:** si la sección muestra un botón `Imprimir` / `Imprimir información` o icono PDF general de la tabla, ábrelo y guárdalo con `guardar_dialogo` como `ADMINISTRADORES_ACTUALES_{ruc}.pdf` (o `FASE02_GENERAL_{ruc}.pdf`), verificando con `verificar_archivo` y cerrando el visor al terminar.
   - **Filas de la tabla con `LOGOPDF` (nombramientos / documentos por fila):** revisa todas las detecciones `"nombre": "LOGOPDF"` en `detecciones_opencv` (o llama a `usar_skill` con `probar_plantilla_opencv` y `{"nombre": "LOGOPDF"}` para recibir todas las coordenadas ordenadas de arriba hacia abajo).
2. Recorre cada `LOGOPDF` de Fase 2 de arriba hacia abajo sin repetir filas ya guardadas en `historial_reciente`:
   - Haz `clic` en el `LOGOPDF` de la fila → espera el visor → `impresora` → botón azul `Save` / `guardar` → cuando aparezca `#32770` (`Save As / Guardar como`), usa `accion: "guardar_dialogo"` con nombre único `FASE02_DOC1_{ruc}.pdf`, `FASE02_DOC2_{ruc}.pdf`, etc. → confirma con `verificar_archivo` → cierra el visor/modal para regresar a la tabla de Fase 2.
3. Si la tabla tiene más registros hacia abajo o paginación, usa `scroll` (`delta: -5`) para revisar si aparecen nuevos `LOGOPDF`.
4. Si la Fase 2 indica que no existen registros o no muestra ningún botón de impresión ni `LOGOPDF`, no repitas clics: pasa de inmediato a **Fase 3 (`fase_03_tres_personas`)** (o devuelve `fin` si el usuario pidió únicamente hasta la Fase 2).

## Mapa completo de Fases 1 a 14 en el Menú principal

| Fase | Plantilla en `plantillas/` | Logo visual (independiente del texto) | Qué buscar y cómo nombrar |
|---|---|---|---|
| Fase 1 | `fase_01_hoja_lista` | Hoja con viñetas naranjas y líneas azules | `Imprimir` / `LOGOPDF` → `INFORMACION_GENERAL_{ruc}.pdf` |
| Fase 2 | `fase_02_dos_personas` | Dos personas (camisa azul y roja) | Reporte general + cada `LOGOPDF` → `ADMINISTRADORES_ACTUALES_{ruc}.pdf`, `FASE02_DOCn_{ruc}.pdf` |
| Fase 3 | `fase_03_tres_personas` | Grupo de tres personas (verde, rojo, azul) | Reporte / cada `LOGOPDF` → `FASE03_DOCn_{ruc}.pdf` |
| Fase 4 | `fase_04_dos_hojas` | Dos hojas blancas superpuestas | **Revisar cada `lupa` y cada `LOGOPDF`** → `FASE04_DOCn_{ruc}.pdf` |
| Fase 5 | `fase_05_perfiles` | Dos perfiles laterales (amarillo y blanco) | Revisar `LOGOPDF` → `FASE05_DOCn_{ruc}.pdf` |
| Fase 6 | `fase_06_tabla` | Tabla/cuadrícula con cabecera verde | Revisar `LOGOPDF` → `FASE06_DOCn_{ruc}.pdf` |
| Fase 7 | `fase_07_organigrama` | Organigrama jerárquico negro/amarillo | Revisar `LOGOPDF` → `FASE07_DOCn_{ruc}.pdf` |
| Fase 8 | `fase_08_calendario` | Calendario azul | Revisar `LOGOPDF` → `FASE08_DOCn_{ruc}.pdf` |
| Fase 9 | `fase_09_mundo` | Globo terráqueo celeste y verde | Revisar `LOGOPDF` → `FASE09_DOCn_{ruc}.pdf` |
| Fase 10 | `fase_10_visto_verde` | Visto bueno / check verde (`✔`) | Revisar `LOGOPDF` → `FASE10_DOCn_{ruc}.pdf` |
| Fase 11 | `fase_11_menu_pdf` | Icono PDF en el menú principal | Certificados / `LOGOPDF` → `FASE11_CERTn_{ruc}.pdf` |
| Fase 12 | `fase_12_alerta` | Triángulo amarillo de alerta (`!`) | Revisar `LOGOPDF` → `FASE12_DOCn_{ruc}.pdf` |
| Fase 13 | `fase_13_moneda` | Símbolo de dólar verde (`$`) | Revisar `LOGOPDF` → `FASE13_DOCn_{ruc}.pdf` |
| Fase 14 | `fase_14_cuaderno_lapiz` | Cuaderno azul con lápiz amarillo | Revisar `LOGOPDF` → `FASE14_DOCn_{ruc}.pdf` |

## Reglas generales para Fase 4 (`lupa`) y avance continuo
1. **Controles `lupa` (especialmente en Fase 4 `fase_04_dos_hojas`):** enumera todas las detecciones `"nombre": "lupa"`, haz `clic` en cada `lupa` pendiente para abrir el detalle, descarga los `LOGOPDF` internos que aparezcan, regresa a la tabla y sigue con la siguiente fila.
2. **Sin bloqueos:** si una fase está vacía o no contiene `LOGOPDF` ni `lupa` (ni tras hacer `scroll`), pasa enseguida al logo de la siguiente fase. No devuelvas `fin` hasta completar todas las fases solicitadas y verificar en disco los PDFs guardados.
