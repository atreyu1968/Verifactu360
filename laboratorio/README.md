# Certifica360 EDU · piloto funcional local

Autoridad privada exclusivamente educativa. No afiliada a FNMT. No instalar su CA en el almacén global de confianza. No utilizar identidades, claves o certificados reales. No publicar el servidor en Internet.

## Acceso recomendado para el curso (Windows)
Descargar el ZIP de la rama main y extraerlo en una carpeta local del usuario. Instalar previamente Python 3.12 para Windows (con Tkinter y el lanzador py). En la carpeta laboratorio, abrir Instalar360.bat mediante doble clic; requiere Internet para descargar dependencias Python. Después abrir Iniciar360.bat, pulsar Iniciar laboratorio e introducir la contraseña de CA educativa. El portal permite acceder a los cuatro servicios, Configurador360 y Firma360. Al terminar, pulsar Detener laboratorio y cerrar las aplicaciones de escritorio. No iniciar dos instancias a la vez. Si falla el arranque, consultar datos-edu/logs. Los puertos 8765 a 8768 deben estar libres. Los datos se conservan; hacer copias con todos los servicios detenidos y conservar la contraseña por separado. El lanzador no instala Python ni es un instalador EXE. Está pendiente su prueba visual en Windows limpio.
Consultar [ALCANCE_CURSO.md](ALCANCE_CURSO.md) para el alcance congelado.

## Instalación alternativa Windows (PowerShell)

Requiere Python 3.11 o superior, Git y OpenSSL para los ejercicios de cliente (alternativamente puede utilizarse la herramienta cliente.py).

```powershell
git clone https://github.com/atreyu1968/Verifactu360.git
cd Verifactu360/laboratorio
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:EDU_CA_PASSWORD = Read-Host "Contraseña de la CA educativa (mínimo 12 caracteres)"
.\.venv\Scripts\python.exe app.py
```

Abrir http://127.0.0.1:8765/ . Para el primer arranque se crean una base SQLite y una CA privada con clave RSA cifrada. Para posteriores arranques debe utilizarse la misma contraseña y directorio de datos.

Linux: utilizar `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, `read -rs EDU_CA_PASSWORD; export EDU_CA_PASSWORD`, y `.venv/bin/python app.py`.

## Procedimiento gráfico (recomendado)

Una vez iniciado Certifica360, haga doble clic en `Configurador360.bat` (Windows). El asistente genera una CSR local, abre la sede de solicitud y acreditación, obtiene el certificado, valida la CRL y crea el archivo P12 cifrado. Véase [CONFIGURADOR.md](CONFIGURADOR.md). La instalación inicial y el arranque de los servicios todavía requieren la preparación del entorno virtual.

## Procedimiento de práctica mediante terminal

1. Abrir Empresa360 y seleccionar la empresa ficticia inicial o crear otra.
2. En un segundo terminal, ejecutar `python cliente.py solicitud` usando el intérprete del entorno virtual. Se crearán una clave privada local cifrada y una CSR.
3. En Certifica360, seleccionar empresa y tipo de certificado, y adjuntar únicamente `solicitud.pem`. Nunca adjuntar la clave.
4. En Acredita360, acreditar el expediente.
5. En Certificados, pulsar Emitir X.509 y descargar el certificado PEM y el certificado público de CA.
6. Ejecutar `python cliente.py empaquetar SOL-EDU-XXXX.pem certifica360-edu-ca.pem` con las rutas de los archivos descargados. Se genera un PKCS#12 cifrado.
7. Consultar el inspector X.509, revocar el certificado y descargar la CRL firmada.
8. Con OpenSSL opcionalmente: `openssl verify -CAfile certifica360-edu-ca.pem -CRLfile certifica360-edu-crl.pem -crl_check SOL-EDU-XXXX.pem`. Tras revocar debe rechazar el certificado.

## Límites deliberados

- Es una aplicación local de un único operador, con roles representados por pantallas; no hay autenticación multiusuario ni separación de roles real.
- CA de un solo nivel, en línea y cifrada; no es aún la PKI raíz fuera de línea + intermedia de la arquitectura definitiva.
- Certificados de autenticación de cliente con identificadores ficticios; no cualificados ni utilizables en trámites reales.
- Existe renovación educativa con nueva solicitud y acreditación, y un receptor SOAP educativo separado con mTLS. No hay OCSP, renovación remota autenticada ni modo producción.
- Los registros de auditoría SQLite son de seguimiento, no constituyen una auditoría inalterable reglamentaria.
- La CA no realiza ninguna solicitud de red externa. El servidor escucha exclusivamente en loopback.
- Conservar una copia cifrada de datos-edu y la contraseña de CA por separado. No subirlos al repositorio.

## Pruebas

`python -m unittest -v test_app.py` desde este directorio. Las pruebas utilizan un directorio temporal y certificados ficticios, no el almacén de práctica.
