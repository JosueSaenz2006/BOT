# Vision Bot para Windows

Crea una secuencia escribiendo los botones en orden, importando recortes PNG o grabando tus clics. Edita las acciones, las esperas y las coordenadas en el panel o en JSON. El panel busca los controles con OpenCV, muestra el punto elegido y te deja confirmar cada clic. Para una tarea nueva puedes pedir una propuesta visual a un modelo en tu Colab.

**[Manual ilustrado](docs/MANUAL.md)** · **[Contexto del proyecto y decisiones técnicas](docs/CONTEXTO.md)** · **[Pruebas](docs/CONTEXTO.md#verificacion)**

![Panel de Vision Bot con la secuencia por RUC y la vista previa del punto de clic](docs/img/rutinas.png)

## Empieza con una práctica

1. En GitHub, abre **Code → Download ZIP** y extrae la carpeta completa. También puedes usar `git clone https://github.com/JosueSaenz2006/BOT.git`.
2. En Windows 10 u 11 de 64 bits, prepara Python 3.13 con Tkinter y el lanzador `py`. En un equipo nuevo ejecuta **Instalar.cmd** una vez. Requiere internet para descargar las dependencias a `.venv`.
3. Abre **Vision Bot.pyw** o **Iniciar.cmd** y selecciona **Probar en práctica**. No necesitas RUC, Colab ni credenciales para este ejercicio.
4. Pulsa **F8** para empezar. Comprueba el botón que señala la flecha y confirma cada uno de los tres clics con **F8**. **F10** detiene la sesión.

Vision Bot utiliza una sola ventana por sesión de Windows. Si vuelves a abrirlo, recuperas la vista que estabas usando. El editor, las confirmaciones, la selección de PNG y la práctica se muestran dentro del panel. Al trabajar con otra aplicación, ese mismo panel se reduce y muestra el punto de clic en la vista previa.

| Quiero… | Opción | Dónde se procesa |
| --- | --- | --- |
| Crear una secuencia por nombres | [+ Nueva y biblioteca](docs/MANUAL.md#editor) | En Windows, con aprendizaje por ejemplos |
| Ajustar el punto de clic o el orden | [Editar paso y JSON](docs/MANUAL.md#json) | Archivos locales en `datos/` |
| Repetir mis propios clics | [Grabar y reproducir](docs/MANUAL.md#grabar) | En Windows con OpenCV |
| Probar la secuencia del portal | [Consulta por RUC](docs/MANUAL.md#ruc) | En Windows, con pausas para revisar los datos |
| Indicar un objetivo en español | [Asistente IA](docs/MANUAL.md#asistente) | En tu Colab mediante el túnel SSH, con autorización previa |

> **F7** corrige un punto cuando el aviso lo permite. **F8** vincula, confirma o reanuda. **F9** guarda una grabación. **F10** cancela la sesión y descarta una grabación en curso. No deshace acciones anteriores.

## Alcance

El bot trabaja con una ventana visible a la vez. Las rutinas funcionan sin conexión a modelos. Las propuestas nuevas de IA requieren el servidor de visión y el túnel que describe el [manual](docs/MANUAL.md#asistente). Puedes conservar clics aprobados como ejemplos locales y repetirlos sin Colab. Los clics de la IA siempre se confirman.

La práctica y las pruebas de reconocimiento usan controles de ejemplo. **La consulta completa en el portal real y la creación de un PDF siguen pendientes de validación.** Comprueba la empresa y el destino de impresión antes de continuar.

Las grabaciones privadas permanecen en `datos/`. El repositorio incluye solo los controles necesarios para la demostración y las pruebas, junto con capturas del propio panel. Los documentos originales, el entorno Python y las cachés quedan fuera de Git.
