# UD05 · Rectificaciones, anulaciones, subsanaciones y firma electrónica

Versión 1.0 · 12/12/2026. Duración 5 horas: 120 minutos de sesión guiada y 180 de trabajo autónomo. Continuidad del caso Atlántico Gestión EDU, S.L., EMP-EDU-0001, Canarias.

## Materiales
Paquete facilitado en la conversación: Manual_UD05.pdf (12 páginas), Infografias_UD05.pdf y cuatro PNG 1920 × 1080, Guion_docente_UD05.html, Guia_UD05.html (11 pantallas), SCORM_UD05_Guia.zip, Plantilla_U05.html y LEEME_UD05.txt. Este commit incorpora documentación, no los archivos de distribución.

## Temporalización
Sesión guiada: distinguir procedimientos 25 min; rectificación, anulación y subsanación 40 min; firma y comprobación 40 min; síntesis y entrega 15 min. Trabajo autónomo: rectificativa 50 min; anulación y subsanación 45 min; firma y comprobación 65 min; entrega 20 min.

## Práctica
1. Iniciar laboratorio, reimportar P12 de UD02, restablecer conexión y resolver pendientes. Localizar factura ordinaria UD03 de 1070 EUR, completa, de una sola línea, aceptada y sin rectificación anterior. Supuesto: descuento posterior justificado de 200 EUR.
2. Emitir rectificativa: R1 didáctica, Por diferencias (I), Nueva base correcta 800.00. Diferencia base -200 EUR, IGIC -14 EUR, total -214 EUR; efecto final 856 EUR. Remitir, cotejar y descargar Rectificativa.pdf y Rectificativa.xml. No expedir además por sustitución; el piloto solo admite una rectificativa por original y no rectifica multilínea.
3. Expedir una nueva factura independiente completa, Comercial Insular EDU, Servicios administrativos, 1 unidad a 100 EUR, IGIC 7 %, total 107 EUR. Operación inexistente simulada. Remitir, generar Anulación: operación inexistente, confirmar y remitir. Descargar Anulacion.xml; cotejar el alta original: Registro anulado.
4. Expedir otra factura independiente del mismo cliente y concepto, 1 unidad a 200 EUR, IGIC 7 %, total 214 EUR. Marcar error de transcripción simulado. Remitir, generar Subsanación: error de transcripción simulado, confirmar y remitir. Descargar Subsanacion.xml; comparar descripción correcta y cotejo Factura localizada. En el procedimiento oficial se genera alta de subsanación con datos completos; el registro OP-EDU es propio del piloto.
5. Firma360 > PDF incrustado (PAdES); seleccionar Rectificativa.pdf y P12 educativo. Firmar y guardar Firmado.pdf sin alterar el original. Verificar: firma válida, cobertura completa, estado vigente. Guardar captura Valida.png/jpg.
6. Crear copia Alterado.pdf fuera de ENTREGA; anotar y guardar con un lector PDF. Verificar: puede fallar integridad o cobertura, o desaparecer la firma si el editor la elimina. En ese último caso, demostrar fallo de integridad con CMS separado: firmar Nota.txt ficticia y verificar una copia modificada con el mismo .p7s. Guardar captura Alterada.png/jpg y consignar resultado literal. No firmar otra vez el alterado ni revocar P12 principal. No se entrega la copia alterada.
7. Completar Plantilla_U05.html y guardar Ficha_U05.pdf. Entregar un único U05.zip con Rectificativa.pdf, Rectificativa.xml, Anulacion.xml, Subsanacion.xml, Firmado.pdf, Ficha_U05.pdf, Valida.png/jpg y Alterada.png/jpg. Sin P12, claves, contraseñas ni bases de datos.

## Comprobación docente
Rectificación -214 EUR, efecto 856 EUR; anulación y subsanación independientes; firma PDF válida y fallo de integridad/cobertura en copia modificada (o alternativa CMS); distinción razonada de procedimientos. Conforme o subsanar el mismo ZIP. Sin cuestionario, calificación SCORM ni entrega parcial.

## Referencias
- https://www.boe.es/eli/es/rd/2012/11/30/1619/con (art. 15)
- https://www.boe.es/eli/es/l/1991/06/07/20/con (art. 22)
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/procedimientos-facturacion.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/caracteristicas-requisitos-sif-integridad-inalterabilidad.html
- ../../laboratorio/FIRMA360.md
- ../../laboratorio/OPERACIONES.md

## Validación
PDF renderizados y revisados. ZIP y recursos del manifest comprobados. Pruebas Chromium mediante HTML cargado en memoria y API SCORM simulada: navegación, reanudación, ausencia de escrituras de puntuación/estado académico, anchuras 390–1366, temporizador, ficha de ejemplo impresa en una página, sin errores JavaScript. No se ha importado en AulaTIC ni probado la anotación PDF en Edge real; la alternativa CMS evita depender de cómo el editor guarde las firmas. Las infografías son esquemas, no capturas. No se modificó el laboratorio. Formatos y firmas educativos; sin validez fiscal ni jurídica.
