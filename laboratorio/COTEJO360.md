# Coteja360 EDU y PDF de facturación

El circuito es local y no se comunica con la AEAT real. Los PDF se generan con ReportLab y contienen un QR vectorial educativo y un enlace pulsable. Se identifica de forma visible la ausencia de validez fiscal.

## Arranque
Actualizar el repositorio y las dependencias con el intérprete de la instalación virtual:
```
python -m pip install -r requirements.txt
```
Mantener los tres servicios descritos en FACTURACION.md y arrancar en otro terminal:
```
python cotejo360.py
```
Acceso: http://127.0.0.1:8768/cotejo

## Práctica
En Facturación EDU, importar un certificado educativo, simular desconexión y expedir una factura. En el detalle pulsar Descargar factura PDF y QR. Abrir el PDF y pulsar Abrir servicio de cotejo, o utilizar el enlace Cotejar en AEAT360 EDU del detalle.

Antes de remitir, el portal muestra Registro no localizado. Restablecer conexión, procesar cola y repetir el cotejo. Ahora debe aparecer Factura localizada. Cambiar el importe en la consulta manual y comprobar que deja de coincidir.

El portal lee exclusivamente la base independiente del receptor en modo de solo lectura. No consulta el estado de la factura en el ERP. Solo muestra identificador de emisor, número, fecha e importe; no publica cliente, concepto, XML ni claves. No puede distinguir una factura pendiente de una rechazada que no haya sido aceptada.

## Límites
- El QR apunta a loopback, por lo que un teléfono independiente no puede consultar el servidor del ordenador mediante ese QR. El uso desde móviles queda para la versión centralizada con URL educativa fija y controles de acceso.
- El QR y XML no son los oficiales ni certifican conformidad reglamentaria.
- PDF de una sola línea, acorde con las facturas actuales. Pendientes rectificaciones, anulaciones y múltiples líneas.
- Los servicios continúan siendo locales, no multiusuario ni preparados para publicación en Internet.
- Las pruebas comprueban generación PDF y URL de cotejo, aceptación y ausencia de datos de destinatario. No incluyen lectura del QR con cámara real ni revisión de impresión física.
