---
nombre: Crear carpetas, nombrar y guardar archivos en PC (C:\...)
descripcion: Crea carpetas y subcarpetas locales, asigna nombres específicos sin sobrescribir y guarda archivos desde Save As / Guardar como o moviéndolos desde Descargas.
palabras_clave: guardar, guardalo, guarda, crear, carpeta, carpetas, subcarpeta, directorio, nombre, nombres, renombrar, descargar, pdf, archivo, archivos, ruta, c:, d:, exportar, save
activo: true
rutina: 
---
## Creación de carpetas y organización en la PC
1. Antes de descargar o guardar cualquier archivo, revisa `carpeta_destino`, `ruta_destino` y lo pedido en `meta`.
2. Llama a `usar_skill` con `skill: "preparar_carpeta"` y `parametros: '{"ruta": "C:\\Ruta\\Carpeta"}'` para crear la carpeta (y subcarpetas necesarias, por ejemplo por RUC o empresa si el usuario lo pidió) antes de abrir el diálogo de guardado.

## Reglas para nombrar archivos
1. Prioriza siempre los nombres exactos pedidos por el usuario en `nombres_archivos` o en `meta` (por ejemplo `certificado_{ruc}.pdf`, `informacion_general_{ruc}.pdf`, `administradores_{ruc}.pdf`).
2. Si descargas varios PDFs y el usuario solo dio la carpeta, asigna a cada documento un nombre claro, único y descriptivo según su título en pantalla (ej. `informacion_general_1792500354001.pdf`, `nombramientos_1792500354001.pdf`). Nunca dejes nombres genéricos repetidos del navegador como `PORTAL DE INFORMACIÓN...`.
3. Usa solo caracteres válidos en Windows (letras, números, guiones y guion bajo) e incluye siempre la extensión correcta (`.pdf`, `.png`, etc.).

## Cómo guardar cuando sale «Save As / Guardar como»
1. Tras pulsar el botón azul `Save` del visor PDF y abrirse la ventana nativa de Windows «Save As / Guardar como» (o cuando `dialogo_guardar_activo` aparezca en el turno), usa de inmediato `accion: "guardar_dialogo"` poniendo en `texto` el nombre específico del archivo (ej. `"certificado_1792500354001.pdf"`) o la ruta completa (`"C:\\Carpeta\\certificado_1792500354001.pdf"`).
2. NO navegues haciendo clics manuales por el árbol de carpetas de «Save As» ni escribas en la caja superior «Search Downloads»: `guardar_dialogo` localiza automáticamente el campo inferior «File name / Nombre», inyecta la carpeta destino + nombre y confirma el guardado.
3. Si el navegador descargó el archivo directo en `Downloads` sin abrir diálogo, usa `usar_skill` con `skill: "mover_archivo"` y `parametros: '{"extension": ".pdf", "destino": "C:\\Carpeta\\nombre_especifico.pdf"}'` para moverlo y renombrarlo.

## Verificación obligatoria
- Después de cada guardado, confirma con `usar_skill` y `skill: "verificar_archivo"` (`parametros: '{"ruta": "C:\\Carpeta\\nombre_especifico.pdf"}'`) que el archivo existe y tiene peso mayor a 0 bytes antes de pasar al siguiente documento o devolver `fin`.
