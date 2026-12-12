# UD04 · Comunicaciones tributarias y resolución de incidencias

Versión 1.0 · 12/12/2026. 5 horas (120 minutos de sesión guiada y 180 de trabajo autónomo). Continuidad del caso Atlántico Gestión EDU, S.L. (EMP-EDU-0001), Canarias.

## Materiales
Paquete facilitado en la conversación: Manual_UD04.pdf (12 páginas), Infografias_UD04.pdf y cuatro PNG 1920 × 1080, Guion_docente_UD04.html, Guia_UD04.html (11 pantallas), SCORM_UD04_Guia.zip, Plantilla_U04.html, LEEME_UD04.txt. Este commit incorpora documentación, no los archivos de distribución.

## Temporalización
Sesión guiada: arquitectura 20 min; cotejo y envío normal 30 min; pérdida de respuesta y recuperación 45 min; otros fallos 15 min; cierre 10 min. Trabajo autónomo: envío normal 30 min; pérdida de respuesta 75 min; recuperación e historial 55 min; entrega 20 min.

## Práctica
1. Iniciar el laboratorio e importar P12 de UD02. Comprobar la aceptación y el cotejo de la factura ordinaria UD03. Resolver pendientes anteriores antes de preparar incidencias.
2. En Comunicaciones pulsar Simular desconexión. Expedir una sola factura nueva completa: Comercial Insular EDU, Servicios administrativos, 1 unidad, precio 500.00, IGIC 7 %, total 535,00 €. Guardar Registro.xml y anotar huella. No marcar error de transcripción.
3. Abrir cotejo y preparar en Laboratorio de incidencias el supuesto Recepción correcta, pero pérdida de respuesta. Restablecer conexión. Procesar cola si no lo ha hecho el ciclo automático.
4. Cotejar: Factura localizada. En el primer intento el ERP puede seguir Pendiente mientras el receptor ya ha almacenado el registro. Reintentar el mismo XML si sigue pendiente. Confirmar Aceptada y EDU-DUP.
5. Descargar Respuesta.xml, abrir Historial de envíos y obtener capturas del historial (sin respuesta y HTTP 200 EDU-DUP) y del cotejo. El enlace al historial se ha incorporado al detalle ordinario (commit 1c8bf461723d367f54695c3b69889218db053831); si no está disponible en una instalación anterior, sustituir detalle por intentos en la URL de la misma factura. No se modifica la base de datos.
6. La cola automática puede recuperar la factura antes de observar Pendiente. En tal caso, el historial es evidencia equivalente del intervalo; no repetir la factura.
7. Verificar número, huella, auditoría y conexión restablecida. Completar Plantilla_U04.html e imprimir Ficha_U04.pdf. Entregar un único U04.zip con Registro.xml, Respuesta.xml, Ficha_U04.pdf, Cotejo.png/jpg e Historial.png/jpg. Sin P12, claves, contraseñas ni bases de datos.
8. HTTP 503, advertencia, rechazo inducido y HTTP 403 se reservan para demostración del ponente, sin entregables extra.

## Comprobación docente
Misma factura y huella; total correcto; cotejo localizado; historial sin respuesta seguido de EDU-DUP y estado Aceptada; conclusión sobre reintento sin duplicidades. Conforme o subsanar el mismo ZIP. Sin cuestionario, calificación SCORM ni entrega parcial.

## Referencias
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/sistemas-verifactu.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/posibilidad-remision-informacion-factura-parte-receptor.html
- https://www.boe.es/eli/es/rd/2023/12/05/1007/con
- https://www.boe.es/eli/es/o/2024/10/17/hac1177
- ../../laboratorio/INCIDENCIAS.md

La AEAT exige reintentos según sus especificaciones, incluido el campo Incidencia cuando procede. El laboratorio no reproduce los códigos oficiales ni dicho campo; diez segundos es solo el intervalo del piloto.

## Validación
PDF renderizados y revisados. ZIP y recursos del manifest comprobados. Pruebas Chromium mediante HTML cargado en memoria y API SCORM simulada: navegación, reanudación, ausencia de escrituras de puntuación/estado de superación, anchuras 390–1366, temporizador, ficha de ejemplo impresa en una página, sin errores JavaScript. No se ha importado en AulaTIC ni realizado una nueva prueba física del laboratorio Windows. Infografías son esquemas, no capturas. No se añaden módulos; únicamente se corrige el acceso a un historial existente.
