# Fase 6B · Anulaciones y subsanaciones educativas

## Práctica A: operación inexistente
Expedir una factura ficticia que represente una operación inexistente, remitirla y comprobar el QR. En el detalle, seleccionar Anulación o subsanación, elegir Anulación y confirmar el supuesto. Se genera un nuevo registro con referencia a la clave de la factura original y un identificador técnico OP-EDU, sin numeración fiscal nueva. Antes de remitir la anulación el cotejo sigue localizando el alta; tras la aceptación indica Registro anulado. Se conservan el alta, PDF, XML, huellas y respuestas. No se elimina ni se reasigna el número original. El siguiente registro encadena con el último generado, también si es una anulación.

## Práctica B: error de transcripción
Al emitir una factura ordinaria, marcar la casilla de error de transcripción simulado. La factura conserva el concepto correcto, pero el XML inicial lleva una descripción errónea ficticia. Remitir el alta. Abrir la acción de subsanación: genera un registro nuevo con la descripción correcta, identificación de la factura original y referencia a la huella original. Remitirlo y revisar el historial. No se expide una nueva factura ni cambia la base, impuesto o total. El cotejo continúa localizando la factura.

## Alcance
El protocolo SOAP educativo utiliza un registro adicional simplificado para la subsanación, no el alta completa de subsanación con los campos y códigos oficiales. En la AEAT real se genera un nuevo registro de alta con la misma clave original y todos los datos completos correctos. Pendiente implementar ese formato, subsanación tras rechazo, anulación sin registro previo, múltiples correcciones y catálogo oficial de validaciones. Se admite una subsanación y una anulación posterior por alta ordinaria aceptada, sin rectificaciones previas. Los casos con rectificación previa, anulaciones repetidas y originales pendientes no están soportados. Las facturas creadas antes de esta fase no tienen descripción en su XML y no admiten esta práctica de subsanación. El estado Aceptada en la tabla de facturación significa recepción de ese registro histórico, no que la factura siga vigente; consultar el historial y el cotejo para conocer la anulación.

El identificador OP-EDU es interno, no una serie de facturas. Los registros de operación se muestran en el listado histórico compartido y no tienen PDF de factura ni QR propios. El QR de la factura original permite comprobar la anulación. Todos los destinos siguen siendo locales.

Referencia oficial: https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/caracteristicas-requisitos-sif-integridad-inalterabilidad.html
