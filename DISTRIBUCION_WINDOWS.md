# Administración360 EDU · distribución para el curso VERI*FACTU

Versión candidata a distribución. El curso autorizado se denomina **VERI*FACTU y sistemas informáticos de facturación: aplicación práctica en Canarias**. 50 participantes, 30 horas, seis videoconferencias y seis entregables. Fechas pendientes de negociación.

## Distribución portátil Windows x64

El workflow [Distribución portátil Windows EDU](https://github.com/atreyu1968/Verifactu360/actions/workflows/portable-windows.yml) copia un entorno completo Python 3.12 x64 con Tcl/Tk y sus dependencias, conserva los avisos de licencia distribuidos con el entorno y los paquetes, registra versiones en DEPENDENCIAS.json y construye un ZIP únicamente si supera el diagnóstico y el recorrido integral sobre el paquete reubicado. No descargar los archivos fuente de GitHub pensando que son el ZIP autónomo: el ZIP es el artefacto Administracion360-EDU-Windows-x64 de una ejecución correcta. Los artefactos tienen caducidad; conservar una copia autorizada en el aula virtual o almacenamiento institucional.

## Instalador EXE (alternativa al ZIP)
El workflow incluye la compilación del instalador Inno Setup mediante `laboratorio/Administracion360.iss`. El artefacto `Administracion360-EDU-Instalador-x64` contiene `Administracion360_EDU_Setup_x64.exe` y su suma SHA-256; solo se publica si las pruebas del instalador finalizan correctamente. Es un instalador por usuario (sin elevación), en castellano, con accesos en menú Inicio y opcionalmente escritorio. Instala los programas en la carpeta local del usuario. En modo instalado, los datos se guardan por separado en `%LOCALAPPDATA%\\Administracion360 EDU\\datos-edu` y no se eliminan al desinstalar. Cerrar el lanzador y todas las herramientas antes de actualizar o desinstalar. La migración desde una edición portátil no es automática: guardar copia privada y trasladar datos solamente con los servicios detenidos; conservar las claves P12 y la contraseña de CA aparte. No instalar ambas versiones en ejecución simultánea. El instalador no lleva firma Authenticode; respetar los controles TIC del centro.

## Primer uso
1. Extraer todo el ZIP a una carpeta local de usuario con permiso de escritura. No ejecutar el BAT dentro de una vista de ZIP.
2. Abrir Iniciar360.bat. No requiere instalar Python, configurar PATH ni instalar dependencias en el equipo de destino.
3. Pulsar Iniciar laboratorio. Crear una contraseña exclusivamente educativa, al menos 12 caracteres, y guardarla en privado. Mantener la misma durante todo el curso.
4. Abrir las aplicaciones desde el lanzador. Para los certificados y Firma360 utilizar sus botones, no las utilidades BAT de la antigua edición.
5. Cerrar las aplicaciones de escritorio y pulsar Detener laboratorio. No eliminar datos-edu.

## Incidencias y actualización
- Diagnostico360.bat comprueba Python, dependencias, Tkinter, permisos de escritura y puertos 8765–8768. Ejecutar con laboratorio detenido.
- Si falla, revisar datos-edu/logs. No compartir claves ni contraseñas; revisar el contenido de los archivos de diagnóstico antes de enviarlos.
- No desactivar SmartScreen, antivirus o políticas del centro. El paquete no tiene firma Authenticode. Si hay bloqueo, solicitar aprobación al personal TIC.
- No instalar ninguna CA educativa en el almacén global de confianza.
- Antes de actualizar, detener servicios, cerrar ventanas y realizar copia privada protegida de datos-edu y de la carpeta de credenciales del participante. Conservar contraseñas por separado. Extraer la nueva versión a una carpeta distinta y recuperar allí los datos únicamente con servicios detenidos y después de comprobar compatibilidad. No sobrescribir una copia de seguridad.
- Las prácticas son locales (loopback); no publicar puertos ni introducir datos reales. Las referencias externas y el campus sí necesitan Internet.
- Una instalación por participante. No alojar como servicio multiusuario.

## Puerta de aceptación
1. Workflow portable completado en verde, ZIP descargable, entorno reubicado verificado, recorrido integral correcto.
2. Validación manual en un Windows 10/11 x64 de aula con usuario estándar: doble clic, visualización del lanzador, creación de contraseña, Configurador360 y Firma360, acceso a cada portal, apertura de PDF/QR, cierre y reinicio.
3. Comprobar que los manuales de la edición 2 indican el nuevo método de arranque o incluyen una nota sustitutiva. No es preciso rehacer contenidos ni evaluaciones.

No afirmar que el laboratorio está listo para despliegue general antes de confirmar estos puntos. No es un SIF reglamentariamente conforme ni un prestador cualificado de servicios de confianza.
