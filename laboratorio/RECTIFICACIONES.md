# Rectificaciones educativas (fase 6A)
Desde el detalle de una factura aceptada, pulsar Emitir rectificativa. Seleccionar R1–R4 para factura completa o R5 para simplificada, motivo aplicable al caso y modalidad I (diferencias) o S (sustitución). Introducir la nueva base correcta. Se mantiene el tipo impositivo original, se calcula la cuota y se genera una nueva factura en serie rectificativa separada. No se modifica la original.

Ejemplo: base original 1000,00 EUR, IGIC 7 %, total 1070,00 EUR; base correcta 800,00 EUR, cuota 56,00 EUR, total 856,00 EUR.
- I: base -200,00, cuota -14,00, total -214,00.
- S: base 800,00, cuota 56,00, total 856,00, base rectificada 1000,00, cuota rectificada 70,00. Efecto neto -214,00.

El receptor comprueba la referencia a la factura original aceptada, empresa, sistema, tipo de factura, importes originales y encadenamiento. El PDF identifica la rectificación; el QR consulta su propio registro. En este piloto solo se admite una rectificación por original, con igual impuesto y tipo, y un único desglose. Las claves R1–R4 se seleccionan según el supuesto fiscal; el laboratorio no decide si legalmente procede cada motivo.

La anulación y la subsanación educativas están implementadas en el procedimiento descrito en [OPERACIONES.md](OPERACIONES.md). No deben confundirse con una rectificativa. La factura rectificativa es un documento nuevo; la subsanación corrige datos de un registro, y la anulación se utiliza en los supuestos procedentes. No usar la rectificación como sustituto universal.

El XML y la huella extendida de rectificativas son propios del laboratorio (incluyen metadatos educativos adicionales), no equivalen a los esquemas o algoritmos oficiales. Las facturas ordinarias anteriores mantienen su huella. No utilizar en producción.

Referencias: https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/procedimientos-facturacion.html
https://sede.agenciatributaria.gob.es/Sede/ayuda/consultas-informaticas/presentacion-declaraciones-ayuda-tecnica/aplicacion-gratuita-verifactu-aeat/emision-facturas.html

Pruebas: python -m unittest -v test_facturacion.py
