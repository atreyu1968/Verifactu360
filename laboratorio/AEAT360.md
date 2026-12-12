# AEAT360 EDU · receptor independiente

Piloto local para formación. No conectado a AEAT real. No es un SIF reglamentariamente conforme ni un servicio oficial. Los códigos EDU-* y el namespace urn:fp360:aeat:educativo:v1 son propios.

## Arranque
Seguir laboratorio/README.md para instalar dependencias, inicializar Certifica360 y obtener certificado-edu.p12. Mantener el mismo directorio de datos para los dos servicios. En un segundo terminal desde laboratorio, con el intérprete del entorno virtual:
```
python aeat360.py
```
Escucha exclusivamente en 127.0.0.1:8766. Genera un certificado TLS propio de servidor y una clave privada local. No instalar certificados de confianza globalmente. El cliente confía explícitamente en datos-edu/aeat-server.pem, y el receptor solo en la CA educativa. Custodiar este certificado público mediante un canal de confianza.

## Ejercicio de remisión
```
python envio.py preparar factura1.xml --numero EDU-0001 --base 1000.00 --tipo 7 --impuesto IGIC
python envio.py enviar factura1.xml
python envio.py consultar consulta.html
```
Se solicita la contraseña del P12 al enviar o consultar. Abrir consulta.html en el navegador; es una copia local de la vista de registros devuelta por el receptor autenticado. No necesita instalar certificados en el navegador.

Volver a enviar exactamente factura1.xml para demostrar idempotencia. Crear la segunda factura con --numero EDU-0002 --anterior HUELLA_DE_FACTURA1 (copiar la huella completa que mostró el comando preparar). Revocar el certificado en Certifica360 y repetir el envío; el servidor debe devolver 403 incluso si TLS acepta el certificado durante el handshake.

## Qué implementa
- Conexión HTTPS con certificado de cliente (mTLS), validación de firma, vigencia, número de serie, huella y estado en el registro de CA.
- Autorización directa por empresa; aún no hay apoderamientos.
- XML SOAP educativo, control de campos, impuestos e importes, huella SHA-256 y cadena por empresa y sistema.
- Persistencia separada de registros, reintento idempotente y conflictos de identificador.
- Consulta HTML de registros de la empresa autenticada, estética administrativa y aviso educativo.
- Pruebas automatizadas con conexión TLS local real.

## Diferencias y límites
El formato XML es plano, propio y simplificado, no el WSDL/XSD oficial. La función de huella sigue la idea de concatenar campos de alta, pero la fecha ISO, identificadores y estructura son propios; no se garantiza coincidencia con vectores AEAT. El receptor exige orden de llegada de la cadena como ejercicio, no reproduce exactamente el catálogo de validaciones de la AEAT. Una factura tiene un solo desglose de impuesto. No hay todavía rectificaciones, anulaciones, subsanación, QR ni cola persistente automática. Se conservan XML locales para reintento manual. El servidor es local, de un solo operador, no debe exponerse a Internet. La clave TLS del servidor se guarda con permisos de archivo restrictivos; no se sube a GitHub.

Referencia: https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/informacion-tecnica.html

## Pruebas
`python -m unittest -v test_aeat360.py`
