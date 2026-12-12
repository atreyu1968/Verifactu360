# UD06 · NO VERI*FACTU, inspección tributaria y aplicación didáctica

Versión 1.0 · 12/12/2026. 5 horas (120 minutos de sesión guiada y 180 de trabajo autónomo). Continuidad de Atlántico Gestión EDU, S.L., EMP-EDU-0001, Canarias.

## Materiales
Paquete facilitado en la conversación: Manual_UD06.pdf (12 páginas), Infografias_UD06.pdf y cuatro PNG 1920 × 1080, Guion_docente_UD06.html, Guia_UD06.html (11 pantallas), SCORM_UD06_Guia.zip, Plantilla_U06.html y LEEME_UD06.txt. También se ofrece ZIP consolidado de las seis unidades con corrección de los enlaces a la plantilla UD05. Este commit incorpora documentación, no los archivos de distribución.

## Temporalización
Sesión guiada: requisitos 25 min; archivo y eventos 45 min; inspección 35 min; transferencia al aula 15 min.
Trabajo autónomo: expedición y auditoría 45 min; exportación e inspección 55 min; comparación y adaptación al aula 60 min; entrega 20 min.

## Práctica
1. Iniciar el laboratorio y reimportar P12 de UD02. Resolver pendientes de comunicaciones. Abrir NO VERI*FACTU desde el lanzador.
2. Cliente Comercial Insular EDU, base 1000.00, IGIC 7 %. Pulsar Expedir y firmar registro local una vez. Cuota 70 EUR, total 1070 EUR. Anotar referencia N-EDU. Examinar XML y evento EXPEDICION; comprobar que no entra en cola del ERP.
3. Pulsar Comprobar archivo, interpretar integridad, vigencia y resultado; se registra evento AUDITORIA. Exportar expediente ZIP, que registra EXPORTACION. Conservar Expediente_original.zip sin alteraciones.
4. Abrir Inspección en http://127.0.0.1:8767/inspeccion; importar el original y pulsar Comprobar expediente. Resultado esperado: Comprobación superada, sin archivos ausentes, adicionales o alterados. Guardar Integro.png/jpg.
5. Copiar el ZIP en carpeta privada, retirar un XML de factura/ de la copia sin modificar el manifiesto. Si se extrae y recomprime, conservar rutas relativas y evitar carpeta contenedora adicional. Importar copia: Incidencias detectadas, ruta en Ausentes. Guardar Incidencia.png/jpg. Nunca modificar la base ni el original.
6. Comparar N-EDU con V-EDU de UD03. Explicar alcance y límites del manifiesto y proponer una actividad breve aplicable a un módulo profesional. Rellenar Plantilla_U06.html y guardar Ficha_U06.pdf.
7. Único U06.zip: Expediente_original.zip, Integro.png/jpg, Incidencia.png/jpg y Ficha_U06.pdf. No entregar copia de prueba, P12, claves, contraseñas ni bases de datos. No hay séptima entrega, examen ni cuestionario.

## Criterios de conformidad
Registro local de 1070 EUR e inventario firmado; verificación correcta del original; omisión detectada; comparación razonada y adaptación didáctica; identificación de limitaciones. Conforme o subsanar el mismo ZIP. El inspector confía en CA y CRL conocidas de la instalación, no en las aportadas por el ZIP. No demuestra completitud antes de exportar ni validez jurídica histórica. Los registros y firmas son educativos. El piloto no produce PDF/QR NO VERI*FACTU ni catálogo reglamentario completo, resumen de seis horas o alarmas.

## Referencias oficiales
Consultadas el 12/12/2026, revisar antes de impartir.
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/cuestiones-generales/modalidades-cumplimiento-obligaciones.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/firma.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/caracteristicas-requisitos-sif-registro-eventos_.html
- https://www.boe.es/eli/es/rd/2023/12/05/1007/con
- https://www.boe.es/eli/es/o/2024/10/17/hac1177/con

## Validación
PDF renderizados y revisados. ZIP y recursos del manifiesto comprobados. Chromium: navegación, reanudación con API SCORM simulada, ausencia de escrituras de puntuación y estado de superación, anchuras 390–1366, temporizador, ficha de ejemplo impresa en una página, sin errores JavaScript. Paquete consolidado: integridad ZIP y enlaces relativos de guías y paquetes comprobados. Pendiente importación real en AulaTIC, prueba visual Windows y revisión final de normativa. No se modificó el código del laboratorio.
