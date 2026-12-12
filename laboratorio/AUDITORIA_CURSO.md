# Auditoría de aceptación · curso VERI*FACTU de 30 horas

Alcance congelado: no introducir módulos nuevos. Corregir únicamente errores que impidan el aprendizaje, confundan conceptos o comprometan el aislamiento del laboratorio.

## Prueba automática de extremo a extremo
El archivo test_recorrido.py arranca cuatro procesos reales en un directorio temporal, usando el mismo Supervisor que el lanzador. Usa HTTP y la remisión HTTPS/mTLS del programa. La matriz Windows/Linux se ejecuta en GitHub Actions, workflow test-recorrido.yml. No usa el archivo de trabajo del docente.
1. Arrancar los servicios y comprobar las respuestas HTTP.
2. Generar CSR local y cursar solicitud; acreditar y emitir X.509.
3. Obtener P12, importar en facturación.
4. Expedir factura de 1000 EUR más 7 % de IGIC; total 1070 EUR.
5. Descargar XML y PDF, remitir y comprobar cotejo.
6. Firmar y verificar el PDF con el certificado educativo.
7. Rectificar por diferencias con nueva base 800 EUR; importe -214 EUR.
8. Remitir y cotejar la rectificativa.
9. Expedir factura NO VERI*FACTU, exportar ZIP y comprobarlo en el inspector.
10. Comprobar que solo dos registros llegaron a AEAT360.
11. Detener y arrancar de nuevo con la misma contraseña; comprobar CA, factura y cotejo conservados.
La prueba no automatiza pulsaciones en Tkinter, escaneo QR por cámara, ni captura de pantalla.

## Lista de aceptación visual (pendiente en equipo Windows de aula)
- [ ] Windows 10/11, usuario sin privilegios de administrador, Python 3.12 con Tkinter. Extraer ZIP en carpeta local, preferentemente sin sincronización de nube.
- [ ] Ejecutar Instalar360.bat; comprobar que crea el entorno virtual y descarga dependencias. Registrar errores de proxy o permisos. No instalar una CA global.
- [ ] Ejecutar Iniciar360.bat. Pulsar iniciar, usar contraseña exclusivamente ficticia, comprobar botones deshabilitados durante arranque.
- [ ] Comprobar los cuatro servicios, Configurador360 y Firma360 desde el lanzador.
- [ ] A resolución 1366x768 y 1920x1080, revisar etiquetas, navegación, tablas, formularios, botones de guardar y contraste; probar zoom 100 % y 125 %.
- [ ] Generar P12 desde las ventanas reales y comprobar que la clave privada no se adjunta a la sede.
- [ ] Emitir factura y abrir PDF; comprobar que se visualizan todos los datos y que el enlace QR abre el cotejo local en el mismo ordenador.
- [ ] Practicar la pérdida de respuesta y el reintento sin duplicidad.
- [ ] Rectificar, subsanar y anular únicamente los supuestos didácticos soportados.
- [ ] Firmar PDF y XML; probar original y copia modificada.
- [ ] Exportar expediente NO VERI*FACTU, verificarlo y comprobar que no se ha remitido a AEAT360.
- [ ] Detener laboratorio y cerrar las aplicaciones de escritorio. Reiniciar; reimportar P12, comprobar datos conservados.
- [ ] Probar contraseña CA errónea y puerto ocupado en un entorno de prueba, sin alterar los datos de trabajo.
- [ ] Con todos los servicios detenidos, realizar copia de datos-edu y mantener la contraseña fuera de la copia y del repositorio. La clave CA está cifrada, pero el directorio completo no lo está. Guardar la copia en almacenamiento privado protegido.
- [ ] Revisar el material didáctico para distinguir formatos, códigos y procedimientos educativos de los oficiales vigentes.

## Criterio de liberación para docencia
Todos los recorridos obligatorios deben completarse sin terminal tras la instalación inicial. Las pruebas automáticas no sustituyen la revisión visual. No considerar el laboratorio un SIF reglamentariamente conforme. Cada participante trabaja en su propio ordenador, no se usan identidades reales, no se exponen puertos ni se envían facturas a organismos reales.

## Entregables del curso
Una vez verificado el recorrido visual: guía de instalación, seis unidades de cinco horas, guion docente, actividades y evaluación. Seleccionar solo ejercicios imprescindibles, reutilizar campus para entregas y evitar desarrollos ajenos al curso.
