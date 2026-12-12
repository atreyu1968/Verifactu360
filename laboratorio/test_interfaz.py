"""Comprobación de interfaz con un único contexto de navegador. Genera capturas reales."""
import os,tempfile,unittest,re
from pathlib import Path
from playwright.sync_api import sync_playwright
import arranque
import configurador as cfg

class Interfaz(unittest.TestCase):
    def test_sedes(self):
        with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
            root=Path(tmp);data=root/"datos";client=root/"cliente";client.mkdir()
            out=Path(os.environ.get("EDU_CAPTURAS",str(root/"capturas")));out.mkdir(parents=True,exist_ok=True)
            server=arranque.Supervisor(data)
            browser=pw.chromium.launch(headless=True)
            context=browser.new_context(viewport={"width":1366,"height":768},locale="es-ES")
            try:
                server.start("CA-interfaz-EDU-123")
                ca=context.new_page();billing=context.new_page()
                base="http://127.0.0.1:8765";erp="http://127.0.0.1:8767"
                def show(page,url,name=None):
                    r=page.goto(url,wait_until="domcontentloaded")
                    self.assertEqual(r.status,200,url)
                    self.assertIn("SIMULACIÓN EDUCATIVA",page.locator("body").inner_text())
                    if name:page.screenshot(path=out/(name+".png"),full_page=True)
                show(ca,base,"01-certifica-inicio")
                show(ca,base+"/solicitud")
                token=ca.locator('input[name="csrf"]').input_value()
                show(billing,erp+"/libre/certificado","02-identificacion")
                self.assertNotEqual(token,billing.locator('input[name="csrf"]').first.input_value())
                csr=cfg.request_files(client,"clave-interfaz-123")
                ca.locator("summary").click()
                ca.locator('select[name="empresa"]').select_option("EMP-EDU-0001")
                ca.locator('select[name="tipo"]').select_option("representante")
                ca.locator('input[name="csr"]').set_input_files(str(csr))
                ca.get_by_role("button",name="Generar código de solicitud").click()
                ca.wait_for_url("**/acreditacion")
                sid=re.search(r"SOL-EDU-[A-F0-9]{12}",ca.locator("body").inner_text())[0]
                ca.screenshot(path=out/"03-acreditacion.png",full_page=True)
                ca.locator('input[name="confirmar"]').check()
                ca.get_by_role("button",name="Acreditar",exact=True).click()
                ca.wait_for_url("**/certificados")
                ca.get_by_role("button",name="Emitir X.509").click()
                ca.wait_for_url("**/certificados")
                show(ca,base+"/estado/"+sid,"04-certificado-vigente")
                cert=cfg.local_get("/certificado/"+sid);capem=cfg.local_get("/ca.pem");crl=cfg.local_get("/crl.pem")
                password="p12-interfaz-123"
                raw=cfg.package_bytes(client,"clave-interfaz-123",password,cert,capem,crl)
                p12=client/"prueba.p12";p12.write_bytes(raw)
                billing.locator('input[name="p12"]').set_input_files(str(p12))
                billing.locator('input[name="password"]').fill(password)
                billing.get_by_role("button",name="Importar y verificar").click()
                self.assertIn("Certificado educativo verificado",billing.locator("body").inner_text())
                show(billing,erp+"/libre","05-sede-facturacion-gratuita")
                show(billing,erp+"/libre/nueva","06-emision-gratuita")
                billing.locator('input[name="price"]').fill("250.00")
                billing.get_by_role("button",name="Expedir factura educativa").click()
                billing.wait_for_url("**/detalle/*")
                self.assertIn("267.50",billing.locator("body").inner_text())
                billing.screenshot(path=out/"07-factura-emitida.png",full_page=True)
                show(billing,erp+"/erp","08-erp-inicio")
                show(billing,erp+"/erp/borrador/nuevo","09-borrador")
                show(billing,erp+"/no-vf","10-archivo-local")
                show(billing,erp+"/inspeccion","11-inspeccion")
                show(billing,"http://127.0.0.1:8768/cotejo","12-cotejo")
                for width in (768,390):
                    billing.set_viewport_size({"width":width,"height":800})
                    for url in (base,erp+"/libre",erp+"/libre/nueva",erp+"/erp",erp+"/no-vf",erp+"/inspeccion","http://127.0.0.1:8768/cotejo"):
                        show(billing,url)
                        w=billing.evaluate("document.documentElement.scrollWidth")
                        self.assertLessEqual(w,width+2,url)
                billing.screenshot(path=out/"13-cotejo-movil.png",full_page=True)
            finally:
                browser.close();server.stop()
if __name__=="__main__":unittest.main()
