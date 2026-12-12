# Firma360 EDU · fase 8A

Aplicación gráfica de escritorio inspirada en el flujo de AutoFirma, con identidad visual propia. Solo documentos ficticios y certificados de Certifica360 EDU. No se conecta a servicios oficiales ni instala autoridades en el almacén global de confianza.

## Instalación y práctica
1. Actualizar el repositorio y las dependencias de la instalación virtual: python -m pip install -r requirements.txt.
2. Iniciar Certifica360 y obtener un P12 educativo RSA mediante el configurador (CONFIGURADOR.md).
3. En Windows, hacer doble clic en Firma360.bat. En Linux, ejecutar firma360.py con el entorno virtual y Tkinter disponible.
4. Seleccionar un documento ficticio (por ejemplo, un PDF de VeriFactu360) y el P12 educativo.
5. Pulsar Firmar documento, introducir la contraseña del P12 y elegir un archivo .p7s nuevo.
6. Pulsar Verificar firma con el documento original y el fichero .p7s. Se muestran integridad, confianza, estado actual del certificado, titular, emisor, serie y SHA-256 del documento.
7. Crear una copia modificada del documento y verificarla con la firma anterior: debe fallar la integridad.
8. Revocar el certificado en Certifica360 y volver a verificar el original: la integridad puede continuar siendo correcta, pero la política educativa de validez actual lo rechaza.

## Formato
CMS SignedData DER separado, RSA PKCS#1 v1.5 con SHA-256, sin atributos firmados ni no firmados. El original permanece intacto y debe conservarse junto con el .p7s. Se valida exclusivamente el perfil restringido producido por Firma360, no cualquier firma CMS externa. La autoridad de confianza está fijada por el fichero local de instalación; se consulta la CRL firmada del servicio local. Los documentos y claves no se transmiten al servidor de certificación. No hay sello de tiempo de confianza: se comprueba la vigencia y revocación en el momento de verificar, no la validez jurídica en una fecha histórica.

## Alcance y límites
- No es AutoFirma oficial, CAdES reglamentario, PAdES ni XAdES. Un PDF firmado con este modo conserva su PDF original y un fichero CMS separado; no contiene una firma visible o incrustada.
- No implementa firmas múltiples, contrafirmas, certificados de terceros, firmas cualificadas ni validación a largo plazo.
- Máximo 20 MiB por documento y 256 KiB por firma o P12. La exportación evita sobrescribir archivos existentes.
- El laboratorio es local y de un operador. Las comprobaciones de confianza requieren el servicio Certifica360 iniciado. No publicar los servicios en Internet.
- Para NO VERI*FACTU todavía se deberá implementar el formato oficial de firma de registros y el registro de eventos correspondiente; no reutilizar este perfil como si fuese reglamentariamente conforme.

## Pruebas
python -m unittest -v test_firma360.py

Se incluye una comprobación independiente con OpenSSL CMS cuando su ejecutable está disponible. Las pruebas no abren la interfaz Tkinter.
