# UD03 · Facturación electrónica, registros, huellas digitales y QR

Versión 1.0 · 12/12/2026. Duración: 5 horas (120 minutos de sesión guiada y 180 de trabajo autónomo). Continuidad de Atlántico Gestión EDU, S.L. (EMP-EDU-0001), Canarias, con el P12 educativo de UD02.

## Materiales preparados
El paquete de distribución facilitado en la conversación contiene Manual_UD03.pdf (12 páginas), Infografias_UD03.pdf y cuatro PNG 1920 × 1080, Guion_docente_UD03.html, Guia_UD03.html (11 pantallas), SCORM_UD03_Guia.zip, Plantilla_U03.html y LEEME_UD03.txt. Este commit incorpora la documentación, no los archivos de distribución.

## Temporalización
Sesión guiada: documentos y registros 25 min; facturación gratuita 20 min; empresarial e IGIC 45 min; huella/XML/QR 20 min; síntesis y entrega 10 min.
Trabajo autónomo: ordinaria 40 min; gratuita 35 min; multilínea 60 min; XML/huella/QR 30 min; entrega 15 min.

## Práctica
1. Arrancar laboratorio e importar P12 de UD02 en Facturación empresarial > Certificado > Importar y verificar. El P12 no se conserva tras reiniciar. No adjuntar secretos al campus.
2. Emisión de facturas: Completa, Comercial Insular EDU, Servicios administrativos, 1 unidad, precio 1000.00, IGIC 7 %. No marcar error de transcripción. Base 1000,00 €, cuota 70,00 €, total 1070,00 €. Guardar PDF y XML originales. Conservar esta factura para UD05.
3. En Facturación gratuita, expedir una completa con los mismos cliente y concepto, 1 unidad, precio 250.00, IGIC 7 %. Base 250,00 €, cuota 17,50 €, total 267,50 €. Anotar referencia y comparar las aplicaciones educativas. Serie G-EDU independiente de V-EDU.
4. En ERP > Borradores y facturas multilínea > Nuevo borrador / presupuesto de trabajo: tipo Completa, Comercial Insular EDU. Línea 1 Servicios administrativos: 2 × 500,00 €, descuento 10 %, IGIC 7 %. Línea 2 Cuadernos EDU: 4 × 12,50 €, descuento 0 %, IGIC 3 %. Los tipos son didácticos, no clasificación fiscal. Dejar otras filas sin concepto. Guardar y calcular; base 950,00 €, cuota 64,50 €, total 1014,50 €. Confirmar y expedir. Guardar PDF y XML originales.
5. Contrastar PDF y XML: emisor, número, fecha, base, cuota y total. En multilínea LineasEDU contiene el detalle; TipoImpositivo=0 es un marcador interno, no una exención. HuellaRegistro es la propia, Huella la anterior. Comparar únicamente registros consecutivos de ERP-EDU-1. Auditoría local y cotejo mediante enlace del PDF o detalle. Si pendiente, procesar cola. El QR loopback no funciona desde otro dispositivo. No simular incidencias todavía.
6. Rellenar Plantilla_U03.html y guardar Ficha_U03.pdf. Comprimir Ordinaria.pdf, Ordinaria.xml, Multilinea.pdf, Multilinea.xml y Ficha_U03.pdf en U03.zip. Única entrega en el campus. No hay cuestionario, entrega parcial ni calificación SCORM.

## Criterios de conformidad
Importes correctos, coincidencia PDF/XML, series y huellas identificables, comprobación del enlace y comparación razonada con la gratuita. Conforme o pendiente de subsanación dentro de la misma tarea. No confundir número asignado con el ilustrativo; el número depende de operaciones previas.

## Referencias
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/cuestiones-generales/contenido-registro-facturacion-alta_.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/huella-hash.html
- https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/preguntas-frecuentes/posibilidad-remision-informacion-factura-parte-receptor.html
- https://www.boe.es/eli/es/rd/2012/11/30/1619/con
- https://www.boe.es/eli/es/rd/2023/12/05/1007/con
- https://www.boe.es/eli/es/o/2024/10/17/hac1177
- ../../laboratorio/GESTION.md (ruta desde el repositorio: laboratorio/GESTION.md)

## Validación
PDF renderizados y revisados. ZIP y referencias del manifest verificados. Pruebas Chromium mediante HTML cargado en memoria (navegación file:// bloqueada por el entorno), imágenes locales integradas para la prueba y API SCORM simulada: navegación, reanudación, ausencia de escrituras de puntuación/estado académico, anchuras 390–1366, temporizador, ficha de ejemplo impresa en una página. No se ha importado en AulaTIC ni realizado una nueva ejecución física del laboratorio Windows. Las infografías son esquemas, no capturas. No se modificó el laboratorio. Formatos XML, huellas y QR propios del simulador, sin validez fiscal.
