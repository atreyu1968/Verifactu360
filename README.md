# VeriFactu360 EDU

Laboratorio de administración electrónica para Formación Profesional de Administración y Gestión de Canarias. **Proyecto independiente, exclusivamente educativo, no afiliado a FNMT ni AEAT. Sin validez jurídica, fiscal o administrativa.**

## Prototipo visual
Abrir `prototipo/index.html` localmente en un navegador moderno. El prototipo no contiene un motor criptográfico ni tributario; solo reproduce flujos de navegación y estados de demostración con datos ficticios. No introduce credenciales ni documentos personales y no realiza conexiones externas.

## Aplicaciones
- Certifica360: configuración, solicitud, acreditación, descarga, renovación y revocación.
- Acredita360: expedientes y acreditación educativa.
- AEAT360: gestiones, registros, respuestas y representación.
- Facturación gratuita EDU: interfaz de sede para emisión, borradores, consultas y cartera de clientes.
- VeriFactu360: aplicación empresarial independiente.
- Coteja360: portal de cotejo.
- Firma360: selección de documentos y verificación educativa.
- Empresa360 y Docente360: censo ficticio y seguimiento.

## Referencias oficiales de diseño y procedimiento
- [FNMT: obtención de certificado](https://www.sede.fnmt.gob.es/certificados/persona-fisica/obtener-certificado-software/)
- [AEAT: guía de aplicación gratuita](https://sede.agenciatributaria.gob.es/Sede/iva/sistemas-informaticos-facturacion-verifactu/guia-aplicacion-gratuita-verifactu.html)
- [AEAT: emisión de facturas](https://sede.agenciatributaria.gob.es/Sede/ayuda/consultas-informaticas/presentacion-declaraciones-ayuda-tecnica/aplicacion-gratuita-verifactu-aeat/emision-facturas.html)
- [AEAT: consulta de facturas](https://sede.agenciatributaria.gob.es/Sede/ayuda/consultas-informaticas/presentacion-declaraciones-ayuda-tecnica/aplicacion-gratuita-verifactu-aeat/consulta-facturas.html)

## Principios de interfaz
Navegación lateral, migas de pan, formularios administrativos por fases, tablas filtrables, respuestas y justificantes claros. Identidad gráfica propia y aviso educativo persistente. No usar logos institucionales, formularios de credenciales reales ni destinos de producción. Accesibilidad con teclado, etiquetas y foco visible; adaptable a pantallas de 13 pulgadas.

## Hoja de ruta
1. Prototipo navegable y sistema visual.
2. Censo, grupos, usuarios y permisos.
3. PKI privada X.509, CSR, PKCS#12, acreditación y revocación.
4. Facturación y receptor SOAP separado, validación XSD, huella y cotejo.
5. Incidencias, auditoría, evaluación y portafolio.
6. Docker, versión local, pruebas de seguridad y concurrencia.
7. Diseño del curso de 30 horas tras validar el circuito completo.

La confianza de la CA educativa se restringirá al laboratorio. Los servicios de remisión tendrán destinos internos fijos y bloqueo de salida a sistemas oficiales. No publicar secretos ni claves privadas.
