# Configurador Certifica360 EDU

Aplicación gráfica nativa Tkinter, inspirada en las etapas de obtención de certificados de la FNMT. No usa sus marcas ni servicios, ni instala la CA en Windows. Solo para identidades ficticias.

## Uso en Windows
Con el entorno virtual ya instalado y Certifica360 iniciado, hacer doble clic en Configurador360.bat. En Linux puede requerirse python3-tk y ejecutar el módulo configurador.py mediante el entorno virtual.

1. Elegir carpeta nueva de trabajo y pulsar Generar CSR. Elegir contraseña educativa de al menos 12 caracteres. La clave RSA se genera localmente y queda cifrada en clave-edu.pem.
2. Pulsar Solicitar certificado, seleccionar empresa y tipo, adjuntar solo solicitud.pem. Guardar el código de solicitud SOL-EDU.
3. Abrir Acreditación y confirmar identidad ficticia. En Emisión, pulsar Emitir X.509.
4. Volver al configurador, introducir el código y pulsar Obtener P12. Introducir contraseña de clave y una contraseña para la copia. Elegir un archivo nuevo. El programa comprueba CA, firma, vigencia, CRL y coincidencia de clave.
5. Importar ese archivo en Facturación EDU. Puede comprobar el certificado desde el inspector.
6. Para renovar, seleccionar una carpeta nueva y generar otra CSR. En la sede, Certificados > Solicitar renovación del certificado anterior. Seleccionar la nueva CSR, acreditar y emitir. Obtener P12 con el nuevo código. La renovación queda vinculada al expediente anterior. El certificado anterior no se revoca automáticamente; puede revocarse explícitamente en Certificados.
7. Revocar y volver a verificar. El inspector informa de revocación y bloquea la exportación de nuevas copias.

## Límites
- El configurador se ejecuta en el mismo ordenador que la instalación local. Fija la CA mediante el archivo local ca-cert.pem y consulta exclusivamente loopback. No es un cliente remoto multiusuario.
- La obtención se reparte entre ventana gráfica y sede web; el código y la CSR se trasladan manualmente. El configurador nunca envía la clave privada ni la contraseña a la CA. La importación en el programa de facturación sí entrega el P12 al proceso local de facturación.
- Renovación educativa con nueva solicitud y acreditación, no renovación autenticada remota ni reproducción completa de las condiciones de la FNMT.
- No hay instalador integral todavía. Tkinter suele acompañar a Python para Windows.
- No emplear credenciales reales, no publicar el piloto en Internet ni instalar su CA en el almacén global de confianza.
