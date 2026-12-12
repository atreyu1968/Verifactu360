# Alcance del curso VERI*FACTU · 30 horas

Se congela la ampliación funcional. Prioridad: funcionamiento fiable, instalación sencilla y material didáctico. No se pretende construir un ERP comercial ni una réplica jurídica de la Administración.

## Laboratorio mínimo
- Empresa ficticia, solicitud, acreditación y emisión de P12, renovación y revocación.
- Facturación gratuita y empresarial con IGIC/IVA, borradores, facturas, rectificativas de una línea, anulación y subsanación educativa.
- Registro XML, huellas, QR y cotejo, envío autenticado a receptor local, cola e incidencias.
- Firma CMS, PDF y XML para comprender las diferencias.
- NO VERI*FACTU: archivo y eventos firmados, exportación e inspección del ZIP.
- Inspección en /inspeccion del programa Facturación. No necesita P12 de la empresa ni lee su archivo; usa CA fijada y CRL actual. El manifiesto firmado permite detectar alteraciones o supresiones después de exportar, no demostrar que el archivo original estaba completo antes de exportar. No se confía en informe.json ni en la CRL aportada dentro del ZIP. Expedientes antiguos sin manifiesto deben volver a exportarse. Máximo ZIP 8 MiB, 250 entradas y 256 KiB por entrada, pensado para ejercicios pequeños.

## Pendiente imprescindible antes de impartir
1. Instalación/arranque de los servicios locales sin comandos para el participante, prueba en Windows limpio y procedimiento de cierre y copia de seguridad.
2. Auditoría de extremo a extremo desde solicitud hasta inspección y revisión visual en pantallas pequeñas. Resolver errores bloqueantes, no añadir módulos.
3. Separar prácticas educativas de procedimientos oficiales: contrastar normativa y especificaciones vigentes antes de redactar materiales. Los XML, algoritmos extendidos, códigos, roles y perfiles de firma son educativos. NO VERI*FACTU sigue sin PDF/QR propios ni catálogo reglamentario completo de eventos; abordar mediante explicación y material de referencia salvo que sean imprescindibles para una práctica seleccionada.
4. Cada participante en su ordenador con instalación local y datos aislados. No diseñar servicio central multiusuario hasta que exista una necesidad concreta. No publicar los puertos.
5. Preparar secuencia de 30 horas, manuales, guion docente, actividades y evaluación. Usar evidencia exportada y ejercicios seleccionados; no construir plataforma docente nueva si el campus permite la entrega.

## Propuesta de reparto (no programación definitiva)
6 bloques de 5 horas: marco y modalidades; certificados; facturación y registros; remisión/cotejo e incidencias; rectificaciones y firma; NO VERI*FACTU, inspección y caso integrador. Ajustar metodología y evaluación después de probar el circuito completo.

## Fuera de alcance por ahora
ERP integral, presupuestos avanzados, integración de aplicaciones externas, plataforma multiusuario central, OCSP, sellado de tiempo, cofirmas, equivalencia completa con los esquemas oficiales y otros organismos públicos. No presentar el laboratorio como SIF conforme o herramienta utilizable en producción.
