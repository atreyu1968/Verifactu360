# Gestión comercial EDU · fase 7A

Desde Facturación gratuita EDU o VeriFactu360 empresarial, tras importar el P12 educativo:
1. Abrir Cartera de clientes o Catálogo de artículos. Introducir un código nuevo para alta o uno existente para modificar. Usar solo datos ficticios EDU.
2. Abrir Borradores y facturas multilínea. Crear borrador y seleccionar cliente y tipo.
3. Introducir hasta diez líneas. El catálogo ofrece sugerencias de concepto y precios/tipos de referencia; se introducen manualmente precio y tipo. Las filas sin concepto no se incluyen.
4. Guardar y calcular. Se muestra el desglose por tipo. El borrador puede editarse y no consume numeración.
5. Confirmar expedición definitiva: asignación de número, XML, huella y cola, en una misma transacción. Repetir la acción no crea otra factura.
6. Descargar el PDF con todas las líneas, descuentos y QR. Remitir y cotejar.

## Ejercicio Canarias
- Servicios: 2 × 500,00 €, descuento 10 %, IGIC 7 %. Base 900,00 €, cuota 63,00 €.
- Cuadernos: 4 × 12,50 €, sin descuento, IGIC 3 %. Base 50,00 €, cuota 1,50 €.
- Total base 950,00 €, total cuota 64,50 €, total factura 1.014,50 €.
Los tipos son elegidos para ilustrar el cálculo; no constituyen una clasificación fiscal oficial de productos.

## Implementación
Decimal, redondeo de bases por línea y cuotas por grupo impositivo, instantánea de líneas y cliente en XML propio del laboratorio (LineasEDU y ClienteEDU). TipoImpositivo=0 es un marcador interno del protocolo cuando existe LineasEDU; los tipos efectivos se encuentran en cada línea. No significa exención ni tipo cero. Huella educativa incluye estos campos, conservando el algoritmo de registros anteriores. El receptor recalcula los importes y comprueba la huella. Los cambios de catálogo no alteran las facturas emitidas. SQLite persiste los borradores y catálogos por empresa.

## Límites
- Borrador editable utilizable como documento preparatorio; no existe aún módulo de presupuesto con numeración propia, aceptación, PDF o conversión formal.
- Máximo diez líneas, cantidades de hasta tres decimales, un impuesto por territorio y varios tipos; no hay suplidos, exenciones, inversión del sujeto pasivo, retenciones, recargo, divisas ni portes especiales.
- Las rectificativas multilínea no están implementadas: el programa y receptor las bloquean. La expedición de una sola línea anterior sigue disponible para las prácticas de rectificación y subsanación.
- Catálogo y clientes personalizados se usan en el circuito de borradores; la pantalla rápida anterior mantiene sus datos predefinidos.
- XML y QR educativos, no oficiales. Uso local de un único operador. No desplegar en Internet.
- Pruebas automáticas no sustituyen la comprobación visual en navegadores, PDF impresos y móvil.
