# Laboratorio de incidencias · fase 9A

Acceder desde Facturación EDU > Laboratorio de incidencias después de importar un P12 educativo. Se puede preparar una incidencia por empresa y sistema. Se aplica una sola vez a la siguiente petición con certificado autorizado, XML válido e identidad de emisor coincidente. La cola automática puede consumirla; preparar el ejercicio con la conexión interrumpida si es necesario. Restablecer la conexión y procesar la cola.

| Supuesto | Receptor | Estado local |
|---|---|---|
| Indisponibilidad temporal | HTTP 503 sin guardar | Pendiente; reintento automático |
| Pérdida de respuesta | Guarda y cierra conexión sin respuesta HTTP | Pendiente hasta reintento idempotente |
| Advertencia educativa | Guarda y devuelve AceptadoConErrores, EDU-AVISO | Aceptada, detalle de advertencia |
| Rechazo controlado | No guarda; EDU-SIM-RECHAZO | Rechazada; bloquea siguientes registros de la cadena |
| Representación insuficiente simulada | HTTP 403 sin guardar | Pendiente; reintento automático |

La advertencia se conserva en el receptor y se devuelve también al reenviar el mismo registro. No representa un error fiscal real ni implica una subsanación obligatoria. Para el rechazo inducido, pulsar Reintentar rechazo simulado; se reenvía exactamente el XML original, sin alterar sus huellas. Esta opción no está disponible para rechazos normales de validación. Los intentos de remisión y las respuestas se conservan desde esta versión, sin reconstruir artificialmente los anteriores.

## Práctica recomendada: pérdida de respuesta
1. Preparar la incidencia y expedir una factura.
2. Procesar la cola. Verificar que permanece pendiente.
3. Cotejar el QR: el alta está realmente almacenada.
4. Procesar otra vez. El receptor reconoce el duplicado y no crea otra alta.
5. Examinar los intentos y la cadena.

## Límites
Consola del único operador local; no es todavía Docente360 multiusuario. Los códigos y estados simulados son propios, no los oficiales. Las incidencias no modifican permisos ni certificados reales, no alteran XML ni requieren acceso externo. El certificado revocado real se obtiene revocándolo en Certifica360; la caducidad inducida y los errores de XML, huella y cadena mediante copias de prueba quedan pendientes de integrar en una consola única. La advertencia no se presenta como subsanación fiscal. Los registros rechazados de verdad requieren un futuro procedimiento de corrección, no reintentos indiscriminados. SQLite de control separado; no es auditoría reglamentaria ni registro de eventos NO VERI*FACTU. No desplegar en Internet.
