# Configurador Certifica360 EDU

Aplicación gráfica nativa Tkinter, inspirada en las etapas de obtención de certificados de la FNMT. No usa sus marcas ni servicios, ni instala la CA en Windows. Solo para identidades ficticias.

## Uso en Windows
Iniciar el laboratorio y abrir «Configurador de certificados» desde el lanzador. Tanto la distribución portable como la instalada incluyen el entorno necesario. En Linux puede requerirse python3-tk.

1. Pulsar «Solicitar certificado automáticamente», elegir la empresa educativa y el tipo de certificado, y seleccionar una carpeta privada de destino. Elegir una contraseña educativa de al menos 12 caracteres. El configurador crea una subcarpeta nueva, genera y cifra la clave RSA, y transmite únicamente solicitud.pem a la sede local.
2. El código SOL-EDU aparece automáticamente en el configurador y se conserva en expediente.txt. La sede abre Acreditación. No hay que adjuntar archivos. Si se interrumpe la comunicación, conservar la carpeta y revisar Acreditación antes de repetir. La generación y carga manual siguen disponibles como alternativa.
3. Abrir Acreditación y confirmar identidad ficticia. En Emisión, pulsar Emitir X.509.
4. Volver al configurador y pulsar Obtener P12 (el código ya está rellenado; al reabrir el programa seleccionar la carpeta de credenciales para recuperar el expediente). Introducir contraseña de clave y una contraseña para la copia. Elegir un archivo nuevo. El programa comprueba CA, firma, vigencia, CRL y coincidencia de clave.
5. Importar ese archivo en Facturación EDU. Puede comprobar el certificado desde el inspector.
6. Para renovar, seleccionar una carpeta nueva y generar otra CSR. En la sede, Certificados > Solicitar renovación del certificado anterior. Seleccionar la nueva CSR, acreditar y emitir. Obtener P12 con el nuevo código. La renovación queda vinculada al expediente anterior. El certificado anterior no se revoca automáticamente; puede revocarse explícitamente en Certificados.
7. Revocar y volver a verificar. El inspector informa de revocación y bloquea la exportación de nuevas copias.

## Límites
- El configurador se ejecuta en el mismo ordenador que la instalación local. Fija la CA mediante el archivo local ca-cert.pem y consulta exclusivamente loopback. No es un cliente remoto multiusuario.
- La solicitud inicial es automática; la acreditación y emisión son gestiones separadas de la sede educativa. La renovación mantiene el procedimiento manual. El configurador nunca envía la clave privada ni la contraseña a la CA. La importación en el programa de facturación sí entrega el P12 al proceso local de facturación.
- Renovación educativa con nueva solicitud y acreditación, no renovación autenticada remota ni reproducción completa de las condiciones de la FNMT.
- El instalador y la edición portable incorporan Tkinter y las dependencias.
- No emplear credenciales reales, no publicar el piloto en Internet ni instalar su CA en el almacén global de confianza.
