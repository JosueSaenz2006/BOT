---
nombre: Adaptar imágenes a 500×500 y ≤ 1 MB
descripcion: Recorta y comprime imágenes PNG/JPG/WebP/BMP para que cumplan 500×500 píxeles y menos de 1 MB.
palabras_clave: 500, 1mb, 1 mb, imagen, foto, recortar, recorte, transformar, ana, png, jpg
activo: true
rutina: 
---
1. Si el usuario indica una imagen local de origen y una ruta destino (o pide adaptarla a 500×500 y ≤ 1 MB), usa `usar_skill` con `adaptar_imagen_500` pasando `origen`, `destino` y `modo` («500 × 500», «Libre» o «Completa»).
2. Luego verifica con `verificar_archivo` y confirma dimensiones y peso en el motivo final.
