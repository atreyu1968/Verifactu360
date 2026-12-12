# UD02 · Certificación digital e identidad electrónica

Versión 1.0 · 12/12/2026. 5 horas: 120 minutos de sesión guiada y 180 de trabajo autónomo. Continuidad del caso Atlántico Gestión EDU, S.L. (EMP-EDU-0001), Canarias.

## Materiales
Paquete de distribución facilitado en la conversación: Manual_UD02.pdf (12 páginas), Infografias_UD02.pdf y cuatro PNG 1920 × 1080, Guion_docente_UD02.html, Guia_UD02.html, SCORM_UD02_Guia.zip, Plantilla_U02.html y LEEME_UD02.txt. Este commit incorpora la documentación, no los binarios.

## Sesión guiada
20 min identidad y representación; 25 min claves, CSR y P12; 50 min solicitud, acreditación y emisión; 15 min importación; 10 min inspector y entrega.

## Práctica autónoma
35 min preparación y claves; 65 min solicitud, acreditación y emisión; 45 min exportación e importación; 20 min inspector; 15 min entrega.
1. Iniciar el laboratorio de UD01 con la misma contraseña CA. Confirmar empresa EMP-EDU-0001.
2. Abrir Configurador de certificados; seleccionar carpeta privada nueva; Generar CSR. Conservar clave-edu.pem cifrada. Adjuntar exclusivamente solicitud.pem en Solicitar certificado, seleccionar Representante, obtener código SOL-EDU.
3. En Acreditación, confirmar identidad y representación ficticias. En Emisión, pulsar Emitir X.509. Verificar estado.
4. En el configurador, introducir código y pulsar Obtener P12. Usar contraseña de clave y nueva contraseña de copia P12. Guardar en privado.
5. Facturación empresarial > Certificado > Importar y verificar. Captura recortada del resultado sin datos reales, rutas o secretos.
6. Consultar titular, emisor, vigencia, fecha y huella SHA-256. No revocar certificado principal: se conserva para UD03–UD06. Revocación y renovación solo demostración del ponente con otro expediente. Tras reiniciar, reimportar P12.
7. Rellenar plantilla y guardar U02.pdf. Única entrega en el campus.

## Comprobación docente
Expediente y empresa correctos; certificado emitido y vigente con huella pública; evidencia de importación; explicación de protección del P12 y ausencia de secretos. Conforme o pendiente de subsanación dentro de la misma tarea. No cuestionario, calificación SCORM ni entrega parcial.

## Referencias
- https://www.sede.fnmt.gob.es/certificados/certificado-de-representante
- https://www.sede.fnmt.gob.es/certificados/certificado-de-representante/administrador-unico-solidario
- https://eur-lex.europa.eu/eli/reg/2014/910/oj
- https://www.boe.es/eli/es/l/2020/11/11/6/con
- https://github.com/atreyu1968/Verifactu360/blob/main/laboratorio/CONFIGURADOR.md

El piloto no es un prestador cualificado. No usar credenciales reales, no instalar CA global ni exponer puertos. Los procedimientos oficiales varían según el tipo de certificado.

## Validación de materiales
Se comprobaron los recursos del manifest, navegación, reanudación con API SCORM simulada, ausencia de escrituras de puntuación y estado de superación, temporizador, ajuste horizontal a varias anchuras y ficha de ejemplo impresa en una página. PDF renderizado y revisado. Pendiente importación efectiva en AulaTIC y revisión visual de Windows. Las infografías no son capturas reales de las aplicaciones. No se modificó el laboratorio.
