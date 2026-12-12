# Facturación educativa · piloto gráfico

No es un SIF reglamentariamente conforme. Solo identidades, importes y certificados ficticios. El XML SOAP es propio del laboratorio.

## Arranque
Instalar dependencias y emitir el P12 educativo conforme a README.md. Abrir tres terminales con el intérprete de la misma instalación virtual y el mismo directorio EDU_DATA:
1. `python app.py` (Certifica360, puerto 8765, requiere EDU_CA_PASSWORD).
2. `python aeat360.py` (receptor mTLS, puerto 8766).
3. `python facturacion.py` (aplicaciones gráficas, puerto 8767).

Accesos:
- http://127.0.0.1:8767/libre — facturación gratuita educativa.
- http://127.0.0.1:8767/erp — facturación empresarial.
- http://127.0.0.1:8765/ — certificación.

Los servidores solo escuchan en localhost. No publicar los puertos, ni instalar la CA en la confianza global del sistema. No introducir certificados reales.

## Práctica
1. Importar certificado-edu.p12 y contraseña educativa en la pantalla Certificado.
2. Emitir una factura completa: servicios administrativos, una unidad a 1000,00 €, IGIC 7 %; total 1070,00 €.
3. Abrir Comunicaciones y procesar la cola o esperar el siguiente ciclo automático de diez segundos; actualizar la página.
4. Abrir detalle: factura imprimible desde navegador, XML, huellas, cadena de cálculo y respuesta.
5. Simular desconexión desde Comunicaciones, emitir una segunda factura y comprobar estado Pendiente.
6. Restablecer conexión y procesar. Verificar Aceptada y auditoría.
7. Emitir una factura desde la otra interfaz: numeración y encadenamiento independientes.
8. Revocar el certificado desde Certifica360; la expedición se bloquea, y la remisión de registros pendientes no se autentica.

## Persistencia y seguridad
SQLite conserva facturas, XML, respuestas y cola. Las facturas expedidas no tienen acción de edición o borrado. El P12 y la contraseña se mantienen solo en memoria de este proceso; al reiniciar hay que volver a importarlos. Si se rechaza un registro, se bloquean los posteriores de esa cadena. El destino de remisión es fijo y local.

## Pendiente
- Validación mediante XSD oficial, campos fiscales completos (el XML actual no transmite cliente ni concepto), múltiples líneas y tipos de impuesto, rectificaciones, anulaciones y subsanaciones.
- Borradores y edición del catálogo, PDF directo, QR, portal público de cotejo y filtros avanzados.
- Asistente gráfico de generación CSR/P12, instalador y gestión real de usuarios/roles, protección de claves multiusuario y despliegue central.
- Reintentos con política de espera progresiva y visualización actualizada automáticamente. El piloto reintenta cada 10 segundos con certificado en memoria.
- La desconexión simulada afecta a la cola del operador local. No es una caída física de red.
- La impresión HTML permite guardar PDF desde el navegador; no se genera PDF en servidor.
- Las tasas fiscales son supuestos de ejemplo, no un motor completo de reglas tributarias.

## Pruebas
`python -m unittest -v test_facturacion.py`
