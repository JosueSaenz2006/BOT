# Manual de Vision Bot

[Inicio](../README.md) · [Instalación](#instalar) · [Práctica](#practica) · [Editor](#editor) · [JSON](#json) · [Grabación](#grabar) · [Consulta por RUC](#ruc) · [Asistente IA](#asistente) · [Problemas frecuentes](#problemas)

**Si el punto marcado no es el que quieres, pulsa F10.** Este atajo detiene la sesión. No revierte los clics que ya se hicieron.

<a id="instalar"></a>
## 1. Abrir el programa

En el equipo de desarrollo puedes abrir **Iniciar.cmd** directamente si ya tienes las dependencias. En otro equipo sigue estos pasos.

1. Usa Windows 10 u 11 de 64 bits con una sesión de escritorio desbloqueada. Instala Python 3.13 de 64 bits con el lanzador `py` y Tcl/Tk.
2. Desde la página del repositorio, elige **Code → Download ZIP**. Extrae el ZIP completo a una carpeta con permisos de escritura. Mantén los archivos `.cmd`, los módulos `.py` y la carpeta `plantillas` juntos.
3. Haz doble clic en **Instalar.cmd**. El programa crea `.venv` dentro de la carpeta e instala las versiones de [requirements.txt](../requirements.txt). Necesitas internet durante este paso.
4. Haz doble clic en **Vision Bot.pyw** para abrirlo sin consola. También puedes utilizar **Iniciar.cmd**. El panel abre la pestaña **Rutinas** en control manual.

### Una sola ventana

Si vuelves a abrir Vision Bot, la misma instancia conserva el paso, la pestaña y los cambios que estés editando. Para salir de una vista, usa **Volver**, **Cancelar** o **Esc**. En el editor, **Ctrl + Intro** confirma los cambios. La **X** cierra el programa completo.

Al grabar, capturar un botón, iniciar una rutina o pedir ayuda externa, la ventana se reduce para dejar espacio a la aplicación que vas a controlar. Activa esa aplicación y pulsa **F8**. Si el panel compacto tapa el botón que vas a enseñar, arrástralo por la barra de título antes de activar de nuevo la aplicación de destino.

El círculo aparece dentro de la vista previa del panel compacto. Debajo se muestran las coordenadas del punto en la pantalla. Si el panel tapa un destino detectado, se aparta. Pulsa **F10** o **Detener** para regresar a la vista anterior. Al cancelar una captura se conserva el borrador del paso.

![Panel compacto con el recorte, el punto propuesto y el botón Detener](img/compacto.png)

La esquina superior derecha muestra el dispositivo OpenCL detectado o el modo CPU. Puedes usar las rutinas en ambos casos. El programa no necesita permisos de administrador ni se inicia solo al encender el equipo.

![Panel con el selector de rutina, la secuencia de pasos y la vista previa](img/rutinas.png)

**Cómo leer el panel.** El selector superior cambia de rutina. Al elegir una fila de **Secuencia**, verás en **Objetivo visual** lo que el programa espera encontrar. El círculo indica el punto dentro del recorte. Si el paso es una pausa, lee la instrucción que aparece en su lugar.

<a id="practica"></a>
## 2. Probar los clics sin abrir el portal

1. Deja desactivada la casilla **Clics automáticos entre pausas** y pulsa **Probar en práctica**. El campo RUC puede quedar vacío.
2. Mantén activa la misma ventana. Ahora muestra la **Zona de práctica**.
3. Pulsa **F8** para comenzar. Espera a que aparezca la flecha sobre **Consultar**.
4. Comprueba el punto y pulsa **F8** para aprobarlo. Repite con **Imprimir certificado** y **Continuar**. Cada botón aparece en una ubicación distinta.
5. Al terminar los tres clics, la ventana muestra **Práctica completada** y vuelve al panel. Si quieres ver la secuencia seguida, activa los clics automáticos y repite la práctica.

![Primer botón de la práctica dentro de Vision Bot](img/demo.png)

| En este momento | Acción |
| --- | --- |
| El panel se reduce y pide una ventana | Activa la ventana correcta y pulsa **F8**. |
| Quieres corregir la marca y el aviso ofrece F7 | Apunta al lugar correcto sin hacer clic, pulsa **F7** y revisa el nuevo círculo antes de pulsar **F8**. |
| El panel compacto muestra un recorte con un círculo | Revisa el punto y pulsa **F8** si lo apruebas. |
| El aviso indica **Tu turno** | Completa la tarea manualmente. Pulsa **F8** cuando estés listo. |
| Aparece **Grabando** | Haz clic en los controles. Pulsa **F9** para guardar. |
| Necesitas detenerte | Pulsa **F10**. Si estás grabando, perderás esa grabación. |
| Se están ejecutando clics automáticos | Mover el ratón más de 10 píxeles desde la posición vigilada o pulsar un botón físico interrumpe la ejecución. |

En algunos portátiles hay que mantener **Fn** para usar las teclas de función. Las confirmaciones y las pausas caducan tras cinco minutos sin respuesta. Los atajos se liberan al salir de la sesión.

<a id="grabar"></a>
## 3. Enseñar una rutina propia

<a id="editor"></a>
### Crear una rutina por nombres o imágenes

1. En **Rutinas**, pulsa **+ Nueva** y escribe el nombre. Puedes usar **Usar ejemplo** para cargar una secuencia inicial.
2. Haz clic en los botones de la biblioteca o escribe, por ejemplo, `Consultar, Imprimir certificado, Continuar`. También puedes pegar una línea por botón. **Añadir PNG** permite seleccionar varios recortes guardados dentro de la carpeta del proyecto. El centro de cada recorte se usa como punto inicial.
3. Pulsa **Crear rutina**. Para insertar después de la fila seleccionada, utiliza **Por nombres** o **+ Paso**. Se admiten hasta 100 pasos.
4. Si el nombre es desconocido o hay varios controles distintos con ese nombre, la fila mostrará **Enseñar**. Durante la ejecución apunta al botón sin pulsarlo y usa **F8**. Una vez que veas el círculo, **F7** corrige la posición y **F8** autoriza el clic y guarda el recorte. En las siguientes ejecuciones esa fila será de tipo **Clic**.
5. Tras comprobar la secuencia, activa **Clics automáticos entre pausas** y pulsa **Iniciar rutina**. Vincula la ventana correcta con F8. Las acciones que necesitan confirmación siguen pidiéndola.

![Crear una rutina con la biblioteca de botones](img/nueva.png)

### Editar un paso

Haz doble clic en cualquier fila o selecciona **Editar paso**. Para mover un paso usa **↑** o **↓**. Puedes duplicarlo o quitarlo. El ejemplo integrado se conserva al editarlo y tus cambios se guardan en una copia.

![Editor de un paso con selector de acción y punto de clic](img/paso.png)

- **Capturar con F8** reduce el editor para que actives la ventana y apuntes al botón sin hacer clic. Al pulsar F8 vuelves al editor. Para sustituir el recorte por uno ya preparado usa **Cargar PNG**. En el selector interno, **Subir** lleva a la carpeta superior y **Plantillas** vuelve a los botones de ejemplo. El archivo debe estar en el proyecto y medir de 7 × 7 a 500 × 300 píxeles, con un máximo de 1 MB.
- Haz clic sobre la vista previa para ubicar la marca o introduce **X** e **Y** en píxeles. El origen es la esquina superior izquierda. **Centrar** coloca la marca en el centro.
- **Guardar paso** confirma la edición. También puedes usar Ctrl + Intro.

### Elegir el tiempo y la escritura

Cada acción tiene su propio selector **Espera**. Con **Aleatoria** el bot elige de nuevo un intervalo de **1 a 2,5 segundos** entre dos acciones consecutivas. Para fijarlo, abre el segundo paso, elige **Fija (s)** e introduce de 0 a 30 segundos. El modo aleatorio sustituye el valor fijo. Al iniciar o reanudar desde una fila no hay demora aleatoria inicial. Las acciones **Pausa** y **Espera** mantienen su duración propia sin añadir otra pausa aleatoria.

La búsqueda visual, el tiempo que tardes en confirmar y la respuesta de Colab pueden alargar el tiempo total entre clics. La vista compacta indica la demora elegida.

![Edición de la espera y del método de escritura en el paso de RUC](img/escritura.png)

En **Escribir RUC** o **Escribir texto**, abre **Escritura** y elige uno de estos modos.

- **Pegar · Ctrl+V** es el predeterminado. El bot utiliza temporalmente el portapapeles y restaura el texto anterior si no ha cambiado. Si copias algo durante el pegado, conserva la copia nueva. Si detecta imágenes, archivos, formatos especiales o un portapapeles ocupado al inicio, pasa a teclear. Si el campo bloquea Ctrl+V, selecciona **Teclear** antes de reintentar.
- **Teclear** escribe el primer carácter de inmediato y espera un intervalo nuevo de **0,75 a 1,25 segundos** entre caracteres, incluidos los espacios. Un RUC de 13 dígitos tiene 12 intervalos. Pulsa F10 para detener la escritura. Los caracteres enviados permanecen en el campo.

Las rutinas anteriores también usan estos valores predeterminados al abrirse. En el JSON, `"espera_aleatoria": false` recupera la duración fija de `espera`. En los pasos de escritura puedes usar `"escritura": "pegar"` o `"escritura": "teclear"`.

| Acción | Cómo funciona |
| --- | --- |
| Clic | Busca la imagen y aplica el desplazamiento X e Y dentro de ella. En modo manual puedes corregir la marca con F7. El clic aprobado sustituye la referencia de ese paso cuando hay una corrección. |
| Enseñar | Captura un ejemplo cuando se ejecuta por primera vez. Pide confirmación antes del clic. |
| Punto fijo | X e Y se miden en el área de la ventana, sin el marco ni el título. Funciona al mover la ventana. Si cambia el diseño, revisa el destino. Siempre pide F8. |
| Espera | Espera el tiempo indicado sin hacer clic. |
| Pausa | Muestra la instrucción y espera F8. |
| Selección | Omite el clic si detecta el centro azul característico de R.U.C. |
| Escribir RUC | Pide F8, pulsa en el campo y escribe los 13 dígitos del panel. |
| Escribir texto | Pide F8, pulsa en el campo y escribe hasta 200 caracteres visibles en una línea. El contenido queda en el JSON. Evita contraseñas o secretos. |
| Confirmar clic | Pide F8 aunque se haya activado la ejecución automática. |

<a id="json"></a>
### Editar el JSON

Pulsa **{ } JSON**. Cambia los valores y usa **Validar y guardar**. Si hay un error, corrige el paso indicado. Si editas desde un editor externo, usa **Rutina → Recargar desde JSON** antes de seguir. El botón **JSON** muestra el nombre del archivo de `datos/`.

![Edición de la secuencia en formato JSON](img/json.png)

Ejemplo completo para enseñar un botón y esperar un segundo. Pégalo en una rutina nueva para mantener tus otras secuencias intactas.

```json
{
  "version": 2,
  "nombre": "Aprender una búsqueda",
  "objetivo": "",
  "pasos": [
    {"nombre": "Buscar", "tipo": "aprender", "espera": 0.75},
    {"nombre": "Esperar resultado", "tipo": "espera", "espera": 1}
  ]
}
```

Después de la primera confirmación, la fila aprendida guarda `imagen`, `punto` dentro de la imagen y `posicion_ventana` observada al capturar. Para un clic visual cambia `punto`. El bot sigue buscando la imagen. Solo el tipo `punto` usa directamente `posicion_ventana`. Si la imagen no coincide, la app se detiene sin recurrir a una posición antigua.

### Grabar

Como primer ejercicio puedes usar la Calculadora de Windows en modo estándar. Abre una operación vacía y prepara los botones que quieres pulsar.

1. Vuelve a Vision Bot y pulsa **Grabar clics**. Lee el aviso y acepta.
2. Activa la Calculadora. Pulsa **F8** y espera a ver **Grabando** antes del primer clic.
3. Haz clic izquierdo sobre **2**, **+**, **3** y **=**. Espera a que la pantalla responda entre clics. El contador del aviso debe avanzar.
4. Pulsa **F9** con la Calculadora activa. Aparecerá una nueva grabación con fecha y hora en la lista.
5. Revisa las cuatro filas. Si el bot omitió un clic por falta de detalle, repite la grabación pulsando sobre el símbolo visible del botón.

Al cambiar de ventana, la grabación se pausa. Puedes volver a la ventana original y pulsar **F8** para reanudar, o guardar los pasos anteriores con **F9**. Al llegar a 100 pasos, el programa guarda la rutina.

Se registran los clics izquierdos y los pequeños recortes que permiten localizarlos. El programa no graba las teclas que escribes, desplazamientos ni arrastres. Si tienes que hacerlo durante una ejecución, inserta una pausa.

### Editar y repetir

- Abre **Rutina → Renombrar** y usa un nombre que indique la tarea.
- Selecciona una fila para cambiar su descripción, quitar el paso o insertar **+ Paso → Pausa** después. Escribe una instrucción concreta para la pausa, por ejemplo «Selecciona el periodo y pulsa F8». Cambiar la descripción conserva la imagen que se buscará.
- Editar la rutina de ejemplo crea una copia. Las modificaciones de una rutina grabada se guardan en esa misma rutina.
- Vuelve al estado inicial de la ventana. En la Calculadora, pulsa **C**. Vuelve al panel, elige tu grabación y pulsa **Iniciar rutina**. Activa la Calculadora, pulsa **F8** y aprueba los clics. Para este ejercicio el resultado esperado es **5**.
- Para reanudar una parte, prepara la pantalla que corresponde a ese punto, selecciona la fila y activa **Empezar en el paso … seleccionado**. Revísalo después de un error para evitar repetir pasos ya ejecutados.

### Conservar o retirar una grabación

En `datos/` encontrarás un JSON por rutina. Las imágenes se guardan en `datos/imagenes/` y pueden estar compartidas por varios pasos. Para transferir las rutinas, copia los JSON junto con esa subcarpeta. Usa **Rutina → Archivar rutina** para mover un JSON a `datos/papelera/`. Para restaurarlo, devuelve el archivo a `datos/` y vuelve a abrir el panel. Archivar conserva los PNG. Las grabaciones de versión 1 se convierten al guardarlas.

> Evita grabar contraseñas, documentos privados o formularios con datos sensibles. Un recorte puede contener lo que se veía cerca del clic. La carpeta `datos/` está excluida de Git.

<a id="ruc"></a>
## 4. Consultar una empresa por RUC

Abre manualmente el portal en la pantalla de búsqueda. Deja vacío el campo de identificación y usa el mismo idioma, tema y zoom que las plantillas cuando sea posible. En Vision Bot elige **Consulta por RUC**, escribe los 13 dígitos y pulsa **Iniciar rutina**. Activa el navegador y pulsa **F8**.

| Paso | Qué ocurre | Qué debes revisar |
| --- | --- | --- |
| 01 | Busca la opción **R.U.C.** | Si ya está marcada, el bot omite el clic. |
| 02 | Busca el campo vacío | Confirma el número con **F8** antes de escribirlo. Se comprueban los 13 dígitos, sin validar la identidad de la empresa. |
| 03 | Pausa para seleccionar la empresa | Elige la coincidencia correcta y completa las verificaciones del sitio. Pulsa **F8** con **Consultar** visible. |
| 04 a 06 | Busca **Consultar**, **Imprimir certificado** y **Continuar** | Revisa el resultado antes de confirmar cada botón. |
| 07 | Busca el icono de impresora del visor | Comprueba que corresponde al documento correcto. |
| 08 | Pausa antes de imprimir | Elige **Save as PDF** o su equivalente y comprueba que no esté elegida una impresora física. Pulsa **F8**. |
| 09 | Busca **Save** | Pulsa **F8** para abrir el diálogo de guardado. El botón puede verse diferente si el navegador está en otro idioma. |
| 10 | Pausa en el diálogo de Windows | Escribe el nombre, selecciona la carpeta y guarda tú el PDF. Comprueba el archivo y pulsa **F8** para finalizar. |

Incluso con clics automáticos, los pasos 02 y 09 piden confirmación y las tres pausas siguen activas. Si se abre una ventana independiente, detén la sesión y reanuda en el paso que corresponda vinculando esa ventana. Si ya estás en el diálogo de guardado, termina manualmente.

**Límite de la prueba.** Se verificó el reconocimiento con plantillas y escenas de prueba. Falta validar la secuencia completa en el portal real. El mensaje de fin indica que se recorrieron los pasos. Comprueba por separado que el PDF exista y tenga el contenido esperado.

<a id="asistente"></a>
## 5. Pedir ayuda al modelo en Colab

Las propuestas nuevas requieren una sesión de Colab con un modelo visual servido mediante llama.cpp y un túnel SSH ya activo. La instalación del bot no crea ese servicio ni incorpora credenciales. Si no tienes el túnel, **Rutinas** y la práctica siguen disponibles.

![Asistente IA con el modelo de visión detectado y el permiso de envío sin marcar](img/ia.png)

1. Abre **Asistente IA**. El panel consulta el servidor. Busca **Visión disponible** y confirma el nombre del modelo. Si acabas de reconectar el túnel, pulsa **Comprobar conexión**.
2. Escribe una acción concreta, por ejemplo «Haz clic en el botón 7 de la Calculadora». Empieza con **1** en **Máximo de propuestas**. Puedes elegir 1, 3, 5 u 8.
3. Asegúrate de que la ventana no muestre datos privados. Marca **Autorizo enviar la ventana elegida a mi Colab** y pulsa **Elegir ventana y pedir propuesta**.
4. Activa la ventana correcta y pulsa **F8**. Comprueba el círculo cuando llegue la respuesta. **F8** autoriza un clic. **F10** cancela. Si el modelo pide una acción manual o indica que terminó, el control vuelve a ti.
5. Si autorizaste varias propuestas, el programa toma una nueva captura después de cada clic confirmado hasta que el modelo termina, pide intervención o se alcanza el límite.

**Qué viaja al modelo.** El túnel comienza en este equipo y termina en Colab. Por cada propuesta se envían el área cliente completa de la ventana, el objetivo y las descripciones de clics confirmados en esa sesión. En el navegador pueden verse pestañas, direcciones y documentos. Una captura ya enviada no se puede retirar pulsando F10.

### Aprender de la IA y repetir sin conexión

Activa **Aprender de mis confirmaciones y guardar los recortes** antes de pedir una propuesta. Para consultar a Colab también debes marcar la autorización de envío. Si hace falta corregir un punto, mueve el cursor al lugar correcto y pulsa **F7** antes de confirmar con **F8**.

Tras cada clic aprobado se guarda una rutina editable con el objetivo y los recortes. Si cancelas, se mantienen los pasos ya confirmados. Para repetir los clics, abre la rutina guardada o escribe de nuevo el mismo objetivo en el asistente. Este último respeta el máximo de propuestas indicado. La consulta de estado del túnel al abrir la pestaña no envía imágenes.

El aprendizaje consiste en reutilizar ejemplos locales con OpenCV. El modelo de Colab conserva sus pesos originales. Si quieres pedir una propuesta diferente para el mismo objetivo, deja vacío el campo `objetivo` de la rutina anterior en el editor JSON o archívala. Cuando no quieras guardar nuevos recortes del asistente, deja desmarcada la opción de aprendizaje.

### Cambiar de puerto o modelo

Por defecto se usa `http://127.0.0.1:8181/v1`. Si hay un único modelo, el programa descubre su identificador. Para cambiarlo, cierra el panel y ejecuta lo siguiente en PowerShell desde la carpeta del proyecto. Ajusta el puerto y usa un identificador anunciado por tu servidor.

```powershell
$env:LLM_BASE_URL = "http://127.0.0.1:8181/v1"
$env:LLM_MODEL = "qwen3.8-27b-q4kp"
.\Iniciar.cmd
```

Estos valores solo afectan a esa sesión de PowerShell y a los programas que inicies desde ella. En una terminal nueva se vuelven a usar los valores predeterminados si no hay variables configuradas de forma permanente.

<a id="problemas"></a>
## 6. Resolver problemas

| Síntoma | Qué hacer |
| --- | --- |
| El panel no abre | Ejecuta **Instalar.cmd** y comprueba que `py -3.13 --version` responda. Para ver el error, abre PowerShell en el proyecto y ejecuta `.\.venv\Scripts\python.exe -B app.py`. |
| F8, F9 o F10 está ocupado | Termina la otra sesión que esté usando ese atajo. Comprueba el modo Fn del teclado. |
| No encuentra el botón | Comprueba la ventana activa, el idioma, la escala y el zoom. Si cambió el diseño, vuelve a grabar el control. La búsqueda espera unos 12 segundos por paso. |
| Detecta dos botones parecidos | Deja solo uno visible o graba un punto con texto o un icono distintivo. |
| Se detuvo al mover el ratón | Prepara la pantalla, selecciona el paso pendiente y reanuda desde esa fila. |
| La captura queda negra | Prueba una ventana normal, visible y sin elevación. Algunas aplicaciones bloquean la captura. |
| Colab no responde o está ocupado | Comprueba el runtime y el túnel. Hay un solo turno de inferencia. Puedes cancelar con F10 y volver a usar las rutinas. |
| El modelo o la pantalla cambió | Comprueba la conexión y solicita una propuesta nueva con la ventana correcta. |

Para revisar el funcionamiento interno o continuar el desarrollo, consulta el [contexto técnico](CONTEXTO.md).
