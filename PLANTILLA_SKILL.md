# Plantilla y guía para crear un Skill en Vision Bot

Este archivo te permite escribir tus propios **Skills** en formato Markdown (`.md`) para el modo **Agente IA** autodidacta de Vision Bot.

Cada Skill vive como un archivo independiente dentro de la carpeta `skills/`, por ejemplo:

```text
skills/mi-flujo-personal.md
```

También puedes crearlo, editarlo, activarlo o generarlo automáticamente desde la pestaña **Skills** de Vision Bot con los botones **`+ Nuevo Skill`**, **`📄 Plantilla .MD`** y **`🧠 Auto-crear con Colab`**.

---

## 1. Cómo funciona un Skill en el modo autodidacta (OpenCV + Colab)

Cuando ejecutas una tarea en **Agente IA**, Vision Bot hace lo siguiente **en tiempo real y sin atajos preprogramados**:

1. **Radar OpenCV en tu PC:** escanea la captura actual usando las operaciones de Visión por Computador (escala de grises, suavizado Gaussiano `5×5` con `σ=1.73`, gradientes Sobel X/Y en `CV_16S`, diferencia de color y correlación multiescala). Cada coincidencia visible se marca como **`C1`**, **`C2`**, ... con su puntuación de similitud y punto calibrado.
2. **Mosaico visual de flujos (`F1`, `F2`, ...):** construye dinámicamente un mosaico con las plantillas y pasos grabados que existen en tu carpeta de trabajo y lo envía junto con el inventario de rutinas a la IA de Google Colab.
3. **Decisión de la IA en Colab (Qwen / Gemma Uncensored):** la propia IA observa la captura anotada, el mosaico de flujos y los Skills activos, decide qué control **`C1`** o coordenada **`(x, y)`** usar, invoca herramientas locales cuando necesita comprobar carpetas/archivos o probar plantillas con OpenCV, y puede incluso guardar un nuevo Skill aprendido en `skills/`.
4. **Refinamiento Sobel y ejecución segura:** si la IA señala un control nuevo no grabado, OpenCV verifica los bordes Sobel locales antes del clic y guarda la muestra si el aprendizaje está activo.

---

## 2. Estructura obligatoria del encabezado (`---`)

Todo archivo `skills/<nombre>.md` comienza con este bloque YAML sencillo:

| Campo | Uso |
| --- | --- |
| `nombre` | Título legible que aparece en la pestaña **Skills**. |
| `descripcion` | Resumen breve de qué resuelve el Skill (máximo 1–2 líneas). |
| `palabras_clave` | Lista separada por comas. Si tu orden incluye alguna de estas palabras, el agente activa el Skill automáticamente. |
| `activo` | `true` para habilitarlo, `false` para pausarlo sin borrarlo. |
| `rutina` | *(Opcional)* Nombre exacto de una rutina local de OpenCV si quieres vincularla. Déjalo vacío si el agente debe descubrir los pasos por sí mismo. |

---

## 3. Acciones que puedes indicar en las instrucciones del Skill

En el cuerpo del `.md`, redacta pasos claros y verificables. Puedes referenciar cualquiera de estas acciones nativas del agente:

| Acción | Qué hace |
| --- | --- |
| `clic` | Clic izquierdo sobre un control **`C1`**, **`C2`**, ... detectado por OpenCV o en `(x, y)` (`0..1000`). |
| `doble_clic` | Doble clic izquierdo (carpetas, archivos en Explorador o Escritorio). |
| `clic_derecho` | Abre el menú contextual del elemento. |
| `arrastrar` | Sujeta en `(x, y)` y suelta en `(x2, y2)`. |
| `escribir` | Escribe texto (nombres, códigos, rutas `C:\...`). Con `tecla="enter"` confirma al final. |
| `tecla` | Envía una tecla o atajo: `enter`, `tab`, `escape`, `ctrl+s`, `ctrl+a`, `ctrl+c`, `ctrl+v`, `ctrl+l`, `alt+d`, `retroceso`, `suprimir`, `arriba`, `abajo`, `avpag`, `repag`. |
| `scroll` | Desplaza la rueda del ratón (`delta` negativo baja, positivo sube). |
| `esperar` | Pausa de `0.5` a `10` segundos si la página o descarga está cargando. |
| `manual` | Pausa la ejecución para que tú resuelvas un CAPTCHA, contraseña o confirmación; tras pulsar **F8** el agente continúa solo. |
| `fin` | Indica que la meta está cumplida y verificada. |

### Herramientas locales (`usar_skill`)

| Herramienta | Parámetros JSON | Para qué sirve |
| --- | --- | --- |
| `ver_flujos` | `{"rutina": ""}` | Pide al agente un mosaico visual actualizado de tus flujos y plantillas (`F1`, `F2`, ...). |
| `probar_plantilla_opencv` | `{"id": "F1"}` o `{"nombre": "..."}` | Ejecuta OpenCV multiescala + Sobel sobre la pantalla actual para comprobar si ese control está visible y dónde. |
| `guardar_skill_aprendido` | `{"nombre": "...", "palabras_clave": "a, b", "instrucciones": "1. ..."}` | Guarda un nuevo archivo `.md` en `skills/` con lo que la IA descubrió. |
| `preparar_carpeta` | `{"ruta": "C:\\Salida"}` | Crea la carpeta destino local antes de guardar (bloquea carpetas del sistema). |
| `verificar_archivo` | `{"ruta": "C:\\Salida\\archivo.pdf"}` | Comprueba que el archivo exista y reporta su tamaño real. |
| `mover_archivo` | `{"origen": "", "destino": "C:\\Salida\\archivo.pdf"}` | Mueve un archivo (o la última descarga si `origen` está vacío) a la ruta indicada. |
| `copiar_archivo` | `{"origen": "C:\\...", "destino": "C:\\..."}` | Copia un archivo local sin borrar el original. |
| `adaptar_imagen_500` | `{"origen": "C:\\...", "destino": "C:\\...\\salida.png", "modo": "500 × 500"}` | Recorta y comprime una imagen PNG/JPG/WebP/BMP a `500×500` px y `≤ 1 MB`. |
| `ejecutar_rutina` | `{"nombre": "Nombre exacto"}` | Ejecuta una rutina local de OpenCV ya guardada en **Rutinas**. |

---

## 4. Plantilla lista para copiar y rellenar

Copia desde el primer `---` hasta el final, guárdalo como `skills/mi-skill.md` y adapta las secciones a tu tarea:

```markdown
---
nombre: Nombre corto de mi tarea
descripcion: Explica en una frase qué proceso automatiza este Skill y cuál es el resultado esperado.
palabras_clave: palabra1, palabra2, carpeta, exportar
activo: true
rutina:
---

## Objetivo
Describe qué debe lograr el agente (por ejemplo: abrir una aplicación, buscar un registro, extraer un documento y guardarlo en una ruta `C:\...`).

## Inspección inicial (OpenCV + visión)
1. Si no estás seguro de qué controles ya están registrados, llama a `usar_skill` con `ver_flujos`.
2. Revisa la lista `detecciones_opencv` (`C1`, `C2`, ...) en la captura actual; cuando un control detectado coincida con el paso que necesitas, usa `control_opencv` con su ID para aprovechar el punto exacto calibrado por OpenCV.
3. Si buscas una plantilla concreta del flujo, verifícala con `probar_plantilla_opencv`.

## Pasos sugeridos
1. Paso 1: identifica el punto de partida en la pantalla y haz `clic` o `doble_clic`.
2. Paso 2: si se requiere ingresar un dato o filtro, usa `escribir` en el campo correspondiente.
3. Paso 3: ante una verificación humana, CAPTCHA o pantalla ambigua, devuelve `manual` indicando qué debe completar el usuario y continúa tras `F8`.
4. Paso 4: si la tarea exige guardar un archivo en `C:\...`, primero llama a `preparar_carpeta`, luego guarda usando `escribir` (o `alt+d` en «Guardar como») y verifica con `verificar_archivo`.

## Criterio para terminar (`fin`)
- Confirma visualmente en la captura que la acción final tuvo éxito.
- Si hubo archivo de salida, verifica que exista y pese más de 0 bytes con `verificar_archivo`.
- Si descubriste un flujo útil que antes no estaba documentado, puedes guardarlo con `guardar_skill_aprendido`.
```
