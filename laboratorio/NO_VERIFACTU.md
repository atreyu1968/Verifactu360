# NO VERI*FACTU EDU · fase 10A

## Uso
Actualizar dependencias y arrancar Certifica360 y Facturación como en README.md y FACTURACION.md. Importar P12 RSA educativo de representante en Facturación. Abrir http://127.0.0.1:8767/no-vf o el enlace NO VERI*FACTU EDU del menú. El receptor AEAT360 no es necesario para expedir aquí; sí se requiere la autoridad local disponible para verificar CA y CRL. El código consulta el registro local de certificados, no remite facturas.

- Seleccionar cliente ficticio, base y tipo. Expedir dos facturas, por ejemplo 1000,00 y 200,00 EUR al 7 % de IGIC. Se generan registros N-EDU-000001 y N-EDU-000002 y eventos de expedición en una transacción.
- Descargar XML firmado; examinar DatosCanonicos, Huella y ds:Signature. Las huellas SHA-256 se calculan sobre JSON canónico educativo. Los dos tipos de registro (factura y evento) poseen cadenas separadas por empresa.
- Pulsar Comprobar archivo: se verifica secuencia, referencia anterior, identidad, firma, vigencia actual y cálculo de importes. Se añade evento firmado de auditoría con número de fallos.
- Pulsar Exportar expediente: ZIP con XML firmados, CA pública, CRL e informe JSON informativo; se añade evento firmado de exportación. No hay claves ni contraseñas en el ZIP.
- Comparar con VERI*FACTU EDU: la cola y la base de registros recibidos por AEAT360 no contienen estas altas.

## Alcance
El programa es un piloto local de un operador, con una factura de una línea, clientes predefinidos y certificados RSA privados. El archivo firmado y las facturas transmitidas se almacenan en bases separadas. No se puede convertir una factura de una modalidad a otra.

No genera aún un PDF de factura NO VERI*FACTU ni su QR. No incluye rectificativas, anulaciones, eventos reglamentarios completos, resumen obligatorio cada seis horas de funcionamiento, alarmas automáticas, requerimiento telemático ni declaración responsable definitiva. El XML, JSON, huella y perfil XAdES son educativos; no son los formatos reglamentarios AEAT. El ZIP incorpora manifiesto.xml con inventario firmado de los registros y un informe JSON informativo. Inspeccion360 (/inspeccion) comprueba el inventario, las firmas y las cadenas sin acceder a la base del emisor. El inspector confía en la CA conocida y la CRL actual del laboratorio, no en las aportadas por un ZIP arbitrario. El manifiesto detecta omisiones o modificaciones posteriores a la exportación, no acredita la completitud previa. No se afirma que la firma tenga validez jurídica.

La inspección comprueba integridad y vigencia actual, no validez histórica. Se necesita un certificado vigente para registrar el evento de auditoría o exportación; puede renovarse el certificado para examinar los anteriores. La cadena permite detectar cambios y omisiones internas; no garantiza detectar por sí sola el borrado del último registro o de la base completa. SQLite no es almacenamiento inmutable frente a un administrador del equipo. No editar bases reales; las pruebas de manipulación se realizan en directorios temporales.

## Referencias oficiales
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/cuestiones-generales/modalidades-cumplimiento-obligaciones.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/firma.html
- https://www.boe.es/buscar/act.php?id=BOE-A-2024-22138

Pruebas: python -m unittest -v test_facturacion.py
