---
nombre: Fases del menú por logos, lupa y descarga de LOGOPDF
descripcion: Recorre el portal por fases (Fase 0 ingreso RUC + Fases 1 a 14 guiadas por el logo del menú lateral, ignorando el texto) y descarga todos los campos con LOGOPDF y controles lupa.
palabras_clave: fase, fases, menu, menú, logo, logos, logopdf, lupa, ruc, 001, pdf, pdfs, certificado, certificados, documentos, demas, demás, todos, descargar, saca, extrae, consulta
activo: true
rutina: 
---
## Regla fundamental: guiarse por LOGOS, no por el texto del menú
- En el **Menú principal** lateral izquierdo lo importante es el **icono/logo** de cada fila (`fase_01_hoja_lista` a `fase_14_cuaderno_lapiz`), más allá del texto que aparezca a su derecha.
- OpenCV ya detecta cada logo en `detecciones_opencv` (`C1`, `C2`, ...) con su nombre exacto de fase (`nombre`) y su punto exacto de clic. Haz clic usando su `control_opencv` (`"C1"`, `"C2"`, ...).

## Fase 0 — Ingreso por RUC y entrada al sistema
1. Selecciona el radio `R.U.C.` si no está marcado (centro azul).
2. En el campo `INGRESE EL RUC`, usa `accion: "escribir"` con los 13 dígitos del RUC (`tecla: ""`, sin Enter).
3. El motor espera la lista amarilla desplegable; si no sale por el bug del portal, borra el último dígito, lo retecleta con evento VK real y hace clic de inmediato en el recuadro amarillo. Si ya ves el recuadro amarillo en la captura, haz clic en él enseguida.
4. Pulsa `Consultar` (si aparece un CAPTCHA o verificación humana, devuelve `accion: "manual"` para que la persona lo resuelva y continúe con F8).
5. La Fase 0 termina cuando aparece el expediente de la empresa con el **Menú principal** de logos en el panel izquierdo.

## Fases 1 a 14 — Mapa de logos del Menú principal
Recorre en orden las fases indicadas por el usuario (o todas de la 1 a la 14 si pide sacar todos los documentos). Para cambiar de fase, haz `clic` en el `control_opencv` cuyo `nombre` coincida con la plantilla:

| Fase | Plantilla en `plantillas/` | Logo visual (independiente del texto) | Nota |
|---|---|---|---|
| Fase 1 | `fase_01_hoja_lista` | Hoja con viñetas naranjas y líneas azules | Revisar `LOGOPDF` |
| Fase 2 | `fase_02_dos_personas` | Dos personas (camisa azul y roja) | Revisar `LOGOPDF` |
| Fase 3 | `fase_03_tres_personas` | Grupo de tres personas (verde, rojo, azul) | Revisar `LOGOPDF` |
| Fase 4 | `fase_04_dos_hojas` | Dos hojas blancas superpuestas | **Usa `lupa` y `LOGOPDF`** |
| Fase 5 | `fase_05_perfiles` | Dos perfiles laterales (amarillo y blanco) | Revisar `LOGOPDF` |
| Fase 6 | `fase_06_tabla` | Tabla/cuadrícula con cabecera verde | Revisar `LOGOPDF` |
| Fase 7 | `fase_07_organigrama` | Organigrama jerárquico negro/amarillo | Revisar `LOGOPDF` |
| Fase 8 | `fase_08_calendario` | Calendario azul | Revisar `LOGOPDF` |
| Fase 9 | `fase_09_mundo` | Globo terráqueo celeste y verde | Revisar `LOGOPDF` |
| Fase 10 | `fase_10_visto_verde` | Visto bueno / check verde (`✔`) | Revisar `LOGOPDF` |
| Fase 11 | `fase_11_menu_pdf` | Icono PDF en el menú principal | Revisar `LOGOPDF` |
| Fase 12 | `fase_12_alerta` | Triángulo amarillo de alerta (`!`) | Revisar `LOGOPDF` |
| Fase 13 | `fase_13_moneda` | Símbolo de dólar verde (`$`) | Revisar `LOGOPDF` |
| Fase 14 | `fase_14_cuaderno_lapiz` | Cuaderno azul con lápiz amarillo | Revisar `LOGOPDF` |

## Qué hacer dentro de cada fase (`LOGOPDF` y `lupa`)
1. **Prioridad `LOGOPDF`:**
   - Busca en `detecciones_opencv` **todas** las entradas con `"nombre": "LOGOPDF"` (si hay dudas o varias filas, llama a `usar_skill` con `probar_plantilla_opencv` y `{"nombre": "LOGOPDF"}` para listarlas de arriba abajo).
   - Por cada `LOGOPDF` pendiente (de arriba hacia abajo, sin repetir filas registradas en `historial_reciente`):
     1. Haz `clic` en ese `LOGOPDF`.
     2. Cuando se abra el visor o documento, sigue el ciclo de guardado (`impresora` → botón azul `Save` / `guardar` → `guardar_dialogo` con un nombre único que identifique fase y documento, ej. `fase04_doc1_{ruc}.pdf`, y `verificar_archivo`).
     3. Cierra el visor/modal o pestaña del PDF para regresar a la lista de la fase actual y sigue con el siguiente `LOGOPDF`.
   - Si la tabla tiene más filas hacia abajo, usa `scroll` (`delta: -5`) y repite hasta agotar las coincidencias.
2. **Caso especial Fase 4 (`fase_04_dos_hojas`) y controles `lupa`:**
   - En la Fase 4 (y en cualquier otra fase donde aparezcan controles `"nombre": "lupa"`), enumera también todas las detecciones `lupa` (`lupa.png`) con OpenCV.
   - Haz `clic` en cada `lupa` pendiente para desplegar o abrir el detalle de esa fila, busca y descarga cualquier `LOGOPDF` que aparezca dentro, cierra/regresa a la tabla principal y continúa con la siguiente `lupa` o `LOGOPDF` antes de avanzar a `fase_05_perfiles`.
3. **Avance entre fases:**
   - Si una fase no contiene ningún `LOGOPDF` ni `lupa` (ni tras hacer `scroll`), anótalo y haz `clic` de inmediato en el logo de la siguiente fase sin atascarte.
   - No devuelvas `accion: "fin"` hasta recorrer todas las fases pedidas y verificar en disco los PDFs descargados.
