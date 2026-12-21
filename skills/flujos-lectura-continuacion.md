---
nombre: Modo lectura de flujos e imágenes y descarga continua de PDFs
descripcion: Analiza en modo solo lectura las rutinas e imágenes enseñadas (ej. Consulta por RUC · copia) para replicar el proceso y continuar descargando automáticamente los demás PDFs faltantes.
palabras_clave: flujo, flujos, rutina, copia, consulta, ruc, pdf, pdfs, demas, demás, faltan, falta, todos, documentos, certificados, descargar, continuar, resto, aprender, imagenes, imágenes, saca, extrae
activo: true
rutina: 
---
## 1. Todo en modo solo lectura (flujos e imágenes enseñados)
1. Trata todas las rutinas del usuario en `flujos_registrados` (por ejemplo `Consulta por RUC`, `Consulta por RUC · copia` o cualquier flujo grabado) y las plantillas del mosaico (`F1`, `F2`, ...) estrictamente en **modo lectura**: úsalos como referencia para aprender cómo trabajar, sin modificarlos, sobrescribirlos ni borrarlos.
2. Al comenzar (o cuando necesites consultar los recortes enseñados), revisa `flujos_registrados` y el mosaico visual. Si necesitas volver a inspeccionar las imágenes de un flujo concreto en modo lectura, llama a `usar_skill` con `skill: "ver_flujos"` y `parametros: '{"rutina": "consulta"}'` (o `'{"rutina": ""}'` para ver todo el catálogo).
3. Para verificar sin hacer clic si una plantilla del flujo está presente en la pantalla actual, usa `usar_skill` con `skill: "probar_plantilla_opencv"` y `parametros: '{"id": "F1"}'` o `'{"nombre": "Save"}'`.

## 2. Cómo actuar guiándote por el flujo enseñado
1. Estudia el orden de pasos del flujo de referencia (por ejemplo en `Consulta por RUC · copia`: seleccionar `R.U.C.` → ingresar RUC y elegir recuadro amarillo → `Consultar` → abrir documento/certificado → icono de impresora del visor → botón azul `Save` → guardar PDF en carpeta destino).
2. En cada captura revisa `detecciones_opencv` (`C1`, `C2`, ...), que ya indican qué plantilla `Fx` coincidió, su `origen` (ej. `Consulta por RUC · copia [7/10]`) y su `siguiente_paso`. Prioriza poner ese `control_opencv` (`"C1"`, `"C2"`, ...) en tu acción para clicar con precisión OpenCV.

## 3. Continuar con los demás PDFs cuando termina el flujo base («yo te enseño uno y tú haces el resto»)
1. El flujo enseñado muestra cómo obtener y guardar **un** documento, pero si el usuario pidió sacar más documentos, varios certificados o todos los PDFs disponibles de esa consulta, **NO devuelvas `fin` tras el primer PDF**:
   - Paso A: Guarda el PDF actual con `guardar_dialogo` usando su nombre específico en `carpeta_destino` y confírmalo con `verificar_archivo`.
   - Paso B: Cierra el visor o modal del PDF actual (botón cerrar `X`, pestaña emergente o tecla `escape`) para regresar a la vista de documentos/pestañas de la empresa ya consultada, sin reiniciar la búsqueda desde cero.
   - Paso C: Revisa en `historial_reciente` qué PDFs ya descargaste para no repetir ninguno. Apóyate en las plantillas `LOGOPDF` y `lupa` (sobre todo en Fase 4) y en los logos `fase_01_hoja_lista` .. `fase_14_cuaderno_lapiz` del **Menú principal** (en modo solo lectura), y si hay más filas abajo usa `scroll` (`delta: -5`) para descubrirlas.
   - Paso D: Abre el siguiente `LOGOPDF` / `lupa` o la siguiente fase pendiente y repite el mismo ciclo aprendido del flujo (abrir visor → icono imprimir/descargar → botón azul `Save` → `guardar_dialogo` con nombre único para ese nuevo PDF → `verificar_archivo`).
2. Repite el ciclo hasta que todos los PDFs que hagan falta según `meta` estén guardados y verificados en la carpeta destino; recién entonces devuelve `accion: "fin"` resumiendo cuántos archivos guardaste y dónde quedaron.
