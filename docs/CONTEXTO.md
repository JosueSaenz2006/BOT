# Contexto de desarrollo de Vision Bot

[Inicio](../README.md) · [Manual de uso](MANUAL.md) · [Arquitectura](#arquitectura) · [Colab](#colab) · [Verificación](#verificacion) · [Próximos pasos](#pendientes)

Este documento permite retomar el proyecto sin depender de la conversación en la que se creó. Describe el editor de rutinas y la memoria por ejemplos incorporados el 17 de diciembre de 2026. Para los controles de la interfaz y el procedimiento paso a paso, consulta el [manual ilustrado](MANUAL.md).

## Objetivo y decisiones

El objetivo es que una persona pueda enseñar una tarea de escritorio mediante clics, repetirla cuando los controles cambien de lugar y recuperar el ratón en cualquier momento. La primera aplicación concreta es localizar una empresa por RUC y preparar el guardado de su certificado en PDF. Las demostraciones se diseñaron para Windows.

| Decisión | Motivo y consecuencia |
| --- | --- |
| Reconocimiento por imágenes en Windows | Sirve para ventanas nativas y navegadores sin depender de selectores HTML. Los cambios de tema, idioma y zoom pueden exigir nuevas plantillas. |
| Python, Tkinter, OpenCV y llamadas Win32 | El equipo contaba con Python 3.13, NumPy, Pillow, Tkinter y OpenCV. Las operaciones de clase se adaptaron desde C++ y el control del escritorio usa las API de Windows. |
| Dos modos independientes | Las rutinas conocidas se ejecutan localmente sin consumir tokens. El asistente analiza la ventana para sugerir un clic cuando hay un objetivo expresado en lenguaje natural. |
| Un destino por sesión | El identificador de ventana y el proceso limitan el destino. La misma ventana del navegador puede cambiar de pestaña, por lo que el usuario debe revisar la pantalla. |
| Confirmación al iniciar y antes de cada propuesta de IA | El usuario ve el punto propuesto antes del clic. El modo automático se ofrece para rutinas y respeta las pausas. |
| Colab a través de un túnel SSH existente | Se aprovechó la infraestructura de visión que ya estaba en pruebas. El cliente usa un protocolo compatible con OpenAI en la interfaz local. No llama a la API comercial ni instala Ollama. |
| Capturas originales privadas | Del conjunto de 13 PNG se conservaron para Git los controles necesarios. El visor se representa mediante una plantilla de 83 × 40 píxeles con los iconos de descarga e impresión. Los documentos, RUC, razón social y rutas personales quedaron fuera de las escenas de prueba. |

La idea original contemplaba una IA que se ejecutara en el PC al agotarse los tokens. La prioridad posterior fue aprovechar el modelo disponible en Colab. El soporte de un modelo totalmente local y la conmutación automática entre proveedores siguen abiertos. Cuando Colab está apagado, la persona puede elegir **Rutinas**.

## Referencia académica

La base es la asignatura de Visión por Computador del Ing. Vladimir Robles Bykbaev. Se consultaron la [carpeta CODIGO VLADIMIR](https://drive.google.com/drive/folders/1Vp7FXozJDnQxNN0ecngmchV3whJY8QLO) y el [compilado de los ejemplos 0 a 9](https://docs.google.com/document/d/1ksLuK7IPyHaVRSvzs5HWD79lGfDud3Ib/edit?usp=drivesdk&ouid=111655680763829191556&rtpof=true&sd=true). Los materiales de Drive conservan sus permisos originales y no se necesitan para ejecutar el programa.

- **Ejemplo 2.** Conversión de BGR a gris para trabajar con intensidad.
- **Ejemplo 6.** Suavizado gaussiano de 5 × 5 con sigma 1,73 en ambos ejes. Derivadas de Sobel X e Y en `CV_16S`, conversión a magnitud con `convertScaleAbs` y mezcla ponderada 0,5 y 0,5.
- **Extensión de Vision Bot.** La correlación multiescala propone candidatos. El gradiente del ejemplo 6 y la diferencia de color comprueban su parecido. El control del ratón, la persistencia de rutinas y la integración multimodal son componentes propios del proyecto.

<a id="arquitectura"></a>
## Arquitectura

```mermaid
flowchart TD
    panel["Panel de Windows"] --> inicio["F8 vincula una ventana"]
    inicio --> grabar["Grabar los clics físicos"]
    grabar --> datos["JSON local con recortes y puntos"]
    datos --> rutina["Rutina de OpenCV"]
    inicio --> rutina
    inicio --> permiso["Asistente con autorización previa"]
    permiso --> tunel["127.0.0.1 y túnel SSH"]
    tunel --> modelo["Modelo visual en Colab"]
    modelo --> propuesta{"Propuesta válida"}
    propuesta -->|clic| confirmar["Confirmación con F8"]
    propuesta -->|fin o manual| usuario["Control del usuario"]
    rutina -->|manual| confirmar
    rutina -->|automática| verificar["Revisar ventana, punto y captura"]
    confirmar --> verificar
    verificar -->|estable| enviar["SendInput"]
    verificar -->|cambió| usuario
```

| Archivo | Responsabilidad |
| --- | --- |
| [Iniciar.cmd](../Iniciar.cmd) y [Instalar.cmd](../Instalar.cmd) | Inicio con el entorno de proyecto cuando existe e instalación opcional en `.venv`. |
| [app.py](../app.py) y [Vision Bot.pyw](../Vision%20Bot.pyw) | Los accesos comparten un evento con nombre de Windows. Solo el primer proceso crea la interfaz. Los siguientes piden activar la instancia existente y terminan. |
| [navegacion.py](../navegacion.py) | Alterna páginas dentro de una sola raíz Tk. El selector de PNG, los avisos y las confirmaciones conservan la vista anterior y el borrador activo. |
| [interfaz.py](../interfaz.py) | Panel, práctica y vista compacta. Durante la automatización se usa la misma ventana, con la marca en el recorte. Al terminar se restaura su tamaño y posición. Tk se actualiza en el hilo principal a través de una cola. |
| [edicion.py](../edicion.py), [recortes.py](../recortes.py) y [estilo.py](../estilo.py) | Constructor por nombres e imágenes, editor de pasos y JSON, transformador interactivo a PNG ≤ 500 × 500 y ≤ 1 MB (con compresión y cuantización garantizadas) y menús contextuales. |
| [motor.py](../motor.py) | Coordina el estado de una sesión, las pausas, la búsqueda, la verificación, los clics/doble clic/clic derecho/arrastre/teclas y las confirmaciones. El trabajador de red solo devuelve una propuesta. |
| [windows.py](../windows.py) | Captura mediante `PrintWindow` con respaldo `BitBlt` y modo de escritorio completo (`Pantalla`) enmascarando el propio panel, seguimiento de diálogos nativos (`#32770`), `WM_DROPFILES` nativo para soltar archivos, atajos globales y entrada segura con `SendInput`. |
| [vision.py](../vision.py) | Escala de grises, Sobel, búsqueda y comparación de recortes, selección del radio R.U.C. y comprobación de cambios. |
| [rutinas.py](../rutinas.py) | Tipos de paso, almacenamiento JSON, plantillas de la consulta y demostración. |
| [asistente.py](../asistente.py), [autodidacta.py](../autodidacta.py), [agente.py](../agente.py), [skills.py](../skills.py) y [entrenamiento.py](../entrenamiento.py) | Túnel loopback multimodelo a Colab/llama.cpp (`estado_rapido` con caché + JPEG `1184 px`), radar OpenCV acelerado y detector de sugerencia amarilla para RUC, manejo nativo `#32770` (`guardar_dialogo` + `resolver_ruta_guardado`), pausa/reanudación con `F8`/`F10` y finalización global con `F12` (`WH_KEYBOARD_LL`), y registro local de sesiones/capturas/`dataset_sft.jsonl` en `entrenamiento/` (excluido de Git). |
| [plantillas/](../plantillas/) | Siete controles de la rutina y un estado adicional del selector R.U.C. para pruebas. |

### Cómo se graba y reproduce

1. El usuario vincula una ventana mediante F8. Durante la grabación el programa mantiene en memoria los cuatro fotogramas más recientes. La pulsación izquierda se asocia con un fotograma anterior de antigüedad máxima de 0,55 segundos.
2. El recorte tiene hasta 144 × 64 píxeles. El punto del clic se guarda relativo al origen del recorte. Así se conservan los desplazamientos al pulsar cerca de un borde. Las zonas con muy poco contraste se omiten.
3. F9 guarda hasta 100 pasos en `datos/<identificador>.json`. El formato 2 separa imágenes en `datos/imagenes/` con nombres derivados del contenido. El JSON conserva nombre, objetivo, pasos, tipo, espera y, según la acción, imagen, punto dentro del recorte, posición de ventana y texto. El lector acepta el formato 1 con PNG en Base64. La conversión se realiza al guardar con reemplazo atómico del JSON.
4. La grabación conserva los intervalos entre clics con límites de 0,55 y 5 segundos para el modo fijo. Por defecto se elige una pausa uniforme nueva de 1 a 2,5 segundos entre acciones. El campo `espera_aleatoria` permite recuperar la duración fija. La búsqueda espera aproximadamente 12 segundos por control y rechaza coincidencias ambiguas. F8 confirma los clics en modo manual.
5. Antes de enviar la entrada se comprueban la ventana, su proceso, el tamaño, la posición, la estabilidad visual del objetivo y la ventana bajo el puntero. El movimiento deliberado y F10 permiten detener la reproducción. La acción ya emitida no se revierte.

Los tipos `radio`, `ruc` y `guardar` se usan en el ejemplo. El reconocimiento del centro azul permite omitir el radio cuando ya está marcado. El paso `ruc` pide confirmación y solo admite 13 dígitos ASCII. El paso `guardar` también requiere confirmación. El asistente de IA no tiene acceso a una acción de escritura general.

### Biblioteca y memoria por demostración

- El constructor resuelve los nombres conocidos con la biblioteca obtenida de las rutinas. Un nombre nuevo o ambiguo genera un paso `aprender`. Se captura el botón indicado con F8 y se guarda como `clic` tras la aprobación. F7 corrige una propuesta cuando el aviso lo ofrece.
- En modo visual, `punto` es el desplazamiento dentro del recorte. La detección recalcula las coordenadas para cada ventana y escala. La ubicación histórica `posicion_ventana` es informativa. El tipo `punto` usa la posición fija dentro del área cliente y requiere confirmación. No hay un clic fijo de respaldo ante fallos de detección.
- El editor permite una espera, una pausa manual y texto de una línea con confirmación. El texto se guarda sin cifrar. Los nombres de pasos con texto libre no se agregan a la biblioteca rápida.
- Los pasos de texto y RUC permiten `pegar` y `teclear`. [portapapeles.py](../portapapeles.py) guarda temporalmente el texto simple, usa el [formato de exclusión del historial de Windows](https://learn.microsoft.com/en-us/windows/win32/dataxchg/clipboard-formats) y comprueba propietario y número de secuencia antes de restaurar. Con otros formatos se teclea sin alterar el portapapeles. La escritura Unicode espera de 0,75 a 1,25 segundos entre caracteres y vuelve a verificar el destino. La aplicación no puede asegurar que un campo acepte el pegado.
- La opción de aprendizaje de IA conserva solo los clics aceptados, con sus recortes y el objetivo. Al solicitar un objetivo coincidente se reproduce localmente la secuencia con OpenCV y F8. La coincidencia normaliza acentos, espacios y mayúsculas. Si varios objetivos coinciden, el usuario selecciona la rutina. Una ejecución interrumpida puede dejar una secuencia parcial.
- El mecanismo reutiliza ejemplos visuales. No hay entrenamiento de pesos de Qwen ni servidor neuronal instalado en el PC. Una tarea nueva de IA sigue necesitando el túnel y la autorización de envío.

### Ajustes de reconocimiento

| Parámetro | Valor inicial |
| --- | --- |
| Escalas exploradas | 1,00 · 0,90 · 1,10 · 0,80 · 1,25 · 1,50 · 0,75 · 2,00 |
| Correlación inicial | `TM_CCOEFF_NORMED`, mínimo 0,80 y hasta tres candidatos por escala |
| Comprobación | Correlación de bordes ≥ 0,69 y error medio de color < 32 |
| Puntuación | 0,72 × intensidad + 0,28 × bordes, mínimo 0,84 |
| Ambigüedad | Dos candidatos separados con diferencia de puntuación < 0,055 provocan una parada. |
| Zona revisada antes del clic | Hasta 90 × 44 píxeles. Para la IA también se compara una muestra del resto de la ventana. |

OpenCL se inicializa por hilo. `cv.UMat` permite acelerar operaciones compatibles de gris y gradiente. La correlación de plantillas se ejecuta en CPU. Durante el desarrollo se detectó una NVIDIA GeForce RTX 3060 Laptop GPU. El equipo de destino puede usar otro dispositivo o CPU.

<a id="colab"></a>
## Conexión a Colab y contrato del modelo

La infraestructura comunicada para esta entrega usa Google Colab Pro con una NVIDIA L4, llama.cpp b13327 y una sola ranura de inferencia. El túnel SSH ya estaba activo. El proyecto no administra el notebook, las cuentas, las claves SSH ni el ciclo de vida del runtime.

La URL predeterminada es `http://127.0.0.1:8181/v1`. La variable `LLM_BASE_URL` solo admite HTTP en la dirección IPv4 de bucle local, con puerto explícito y ruta `/v1`. Se usa una cadena de autenticación de prueba para compatibilidad. El cliente no sigue redirecciones y no necesita claves comerciales. No se utiliza el proxy opcional de RAG.

| Ruta | Uso |
| --- | --- |
| `GET /health` | Espera el estado `ok`. |
| `GET /v1/models` | Descubre el identificador activo. Si se anuncian varios, se requiere `LLM_MODEL`. |
| `GET /props` | Lee `modalities.vision` y `default_generation_settings.n_ctx`. |
| `POST /v1/chat/completions` | Envía el objetivo, los pasos aceptados y una imagen PNG en una URL de datos Base64. La dimensión mayor se limita a 1600 píxeles. |

El servidor anunció `qwen3.8-27b-q4kp`, visión habilitada y 131 072 tokens de contexto. También se contempló `gemma-4-31b-heretic-q4km` con 65 536 tokens como alternativa del servidor. Solo se comprobó Qwen. Al cambiar el modelo, hay que consultar de nuevo su identificador y sus capacidades.

Se utiliza el modo rápido de JSON con `stream=true`, `max_tokens=4096`, `thinking_budget_tokens=0` y `chat_template_kwargs` con `enable_thinking=false`, `reasoning_effort="none"` y `preserve_thinking=false`. El cliente conserva únicamente `delta.content`, requiere un cierre normal del flujo y descarta respuestas vacías, incompletas o inválidas. Un semáforo limita a una las consultas simultáneas por proceso. La conexión tiene un margen de cinco segundos y la lectura del flujo tolera hasta 30 minutos de inactividad. F10 interrumpe la espera.

Un ejemplo del formato que puede devolver el modelo es el siguiente.

```json
{"accion": "clic", "x": 750, "y": 460, "motivo": "Abrir el siguiente paso"}
```

Las coordenadas son enteros entre 0 y 1000, medidos desde la esquina superior izquierda. Cada eje se convierte al intervalo de píxeles de la captura original. Las únicas acciones permitidas son `clic`, `manual` y `fin`. No se aceptan campos adicionales. La pantalla se trata como información visual y las instrucciones dentro de ella carecen de autoridad. Las recomendaciones del modelo pueden equivocarse, por lo que la confirmación humana sigue siendo necesaria.

<a id="verificacion"></a>
## Verificación

En Windows con Python 3.13, ejecuta [Instalar.cmd](../Instalar.cmd) y, desde PowerShell en la raíz del proyecto, utiliza el entorno instalado.

```powershell
.\.venv\Scripts\python.exe -B -m unittest -v test_bot test_editor test_tiempos test_mejoras test_agente test_autodidacta test_flujo_critico
.\.venv\Scripts\python.exe -B prueba_ventana.py
.\.venv\Scripts\python.exe -B prueba_editor.py
.\.venv\Scripts\python.exe -B prueba_unica.py
```

| Comprobación de esta entrega | Resultado y límite |
| --- | --- |
| Instalación aislada | Se instalaron las versiones fijadas de NumPy, OpenCV y Pillow en una carpeta que contenía solo archivos de Git. |
| [Pruebas unitarias](../test_bot.py) | Pasaron 48 casos entre la suite de base, las [pruebas del editor](../test_editor.py) y las [pruebas de tiempos y escritura](../test_tiempos.py). Las llamadas al portapapeles y a la entrada del escritorio se simulan. Las pruebas no requieren red ni credenciales. |
| [Prueba de ventana](../prueba_ventana.py) | Capturó el tablero de práctica dentro de la ventana principal y activó sus tres botones mediante eventos de Tk. Se comprobó el retorno al panel en modo manual y automático. |
| [Prueba del editor](../prueba_editor.py) | Verifica las vistas de edición, la lista por nombres, el orden, los PNG, el archivo JSON y la selección de una demostración local. Utiliza datos temporales. |
| [Prueba de instancia única](../prueba_unica.py) | Comprueba la señal de un segundo proceso, el identificador de ventana, los borradores, la cancelación de capturas y la restauración del tamaño normal y maximizado. |
| Modelo visual en Colab | En una escena sintética de 900 × 560 con dos botones, Qwen propuso el píxel (672, 257), dentro de «Continuar». La consulta tardó casi diez minutos mientras otra tarea ocupaba el servidor. No se enviaron pantallas de trabajo. |
| Portal real | El reconocimiento de los controles se verificó con ejemplos. No se realizó una consulta real, una impresión ni una descarga de certificado. |

### Datos y exclusiones de Git

Los archivos de instalación, las pruebas y los controles compartibles forman parte del repositorio. El [archivo de exclusiones](../.gitignore) deja fuera `recursos/` con las capturas originales, `datos/` con las grabaciones de cada usuario, `.tmp/`, `.ocl/`, `.venv/`, archivos de entorno, certificados y registros. Las imágenes de [docs/img/](img/) muestran exclusivamente la aplicación. No se necesita una copia del escritorio original para reproducir la práctica.

<a id="pendientes"></a>
## Próximos pasos

1. Validar en una sesión atendida el portal con un RUC autorizado, primero con confirmación individual. Registrar dónde cambia la ventana y comprobar el PDF guardado.
2. Revisar las plantillas para otros idiomas y niveles de zoom si el portal se actualiza. Repetir las pruebas de controles duplicados antes de variar los umbrales.
3. Acordar la fase de IA totalmente local. Faltan la elección del modelo, las pruebas de precisión y latencia y el criterio para pasar de Colab al equipo. Mantener la selección del proveedor visible y respetar el consentimiento de envío.

Para retomar el trabajo, lee primero el [manual](MANUAL.md), ejecuta las pruebas y comprueba el estado del servidor solo si vas a trabajar en la integración de IA. Las pruebas del portal y los cambios de infraestructura son independientes del uso normal de las rutinas.
