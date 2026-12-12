# Firma360 EDU · fases 8A y 8B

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
- No es AutoFirma oficial ni un producto de firma cualificada. El modo CMS separado conserva el PDF original y un fichero .p7s. Los nuevos modos PDF y XML generan una copia con firma incrustada de perfil educativo restringido.
- No implementa firmas múltiples, contrafirmas, certificados de terceros, firmas cualificadas ni validación a largo plazo.
- Máximo 20 MiB por documento y 256 KiB por firma o P12. La exportación evita sobrescribir archivos existentes.
- El laboratorio es local y de un operador. Las comprobaciones de confianza requieren el servicio Certifica360 iniciado. No publicar los servicios en Internet.
- Para NO VERI*FACTU todavía se deberá implementar el formato oficial de firma de registros y el registro de eventos correspondiente; no reutilizar este perfil como si fuese reglamentariamente conforme.

## Pruebas
python -m unittest -v test_firma360.py

Se incluye una comprobación independiente con OpenSSL CMS cuando su ejecutable está disponible. Las pruebas no abren la interfaz Tkinter.

## Fase 8B: PDF y XML incrustados
Actualizar dependencias en el entorno virtual. En Firma360.bat, seleccionar PDF incrustado (PAdES) o XML incrustado (XAdES). Elegir el original y P12 educativo. Firmar y guardar una copia con sufijo -firmado-EDU. Para verificar, seleccionar la copia firmada y el mismo formato; no se necesita .p7s ni clave privada.
- PDF: pyHanko, subfiltro ETSI.CAdES.detached, una firma incrustada, sin apariencia visible. Validación con CA fijada, sin consultas externas y comprobación independiente de CRL. El laboratorio exige cobertura de todo el fichero y rechaza incluso actualizaciones incrementales posteriores.
- XML: SignXML XAdES enveloped, RSA-SHA256 y referencias a raíz completa, propiedades firmadas y certificado. No admite DTD, referencias externas, transformaciones ajenas al perfil, documentos ya firmados o raíz con atributo Id/ID en la expedición. La canonicalización XML no equivale a comprobar cada byte del fichero.
- No se añaden sellos de tiempo de confianza, validación a largo plazo, firmas múltiples ni sellos gráficos. No se afirma conformidad integral ETSI ni compatibilidad con el formato obligatorio de NO VERI*FACTU. La verificación utiliza la política educativa actual.
- No se modifica el archivo original. La aplicación bloquea sobrescrituras; guardar siempre con otro nombre.
- Los errores de verificación estructural/criptográfica se muestran como error de operación, nunca como firma válida. Mantener el servicio de certificación local activo para consultar la CRL.
- Pruebas automáticas: PDF válido, alteración de contenido, actualización incremental, XAdES válido, alteraciones y revocación. No sustituyen pruebas visuales Windows o auditoría de seguridad.
Referencias de implementación: https://docs.pyhanko.eu/en/v0.29.1/ y https://xml-security.github.io/signxml/
