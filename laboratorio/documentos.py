"""PDF didáctico. No contiene QR tributarios oficiales."""
from io import BytesIO
from urllib.parse import urlencode
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
from aeat360 import parse
import calculos

BASE="http://127.0.0.1:8768/cotejo"
def cotejo_url(d):
    return BASE+"?"+urlencode({"nif":d["IDEmisorFactura"],"numserie":d["NumSerieFactura"],"fecha":d["FechaExpedicionFactura"],"importe":d["ImporteTotal"]})
def invoice_pdf(row,empresa):
    d=parse(row["xml"])
    out=BytesIO();c=canvas.Canvas(out,pagesize=A4)
    w,h=A4
    c.setTitle("Factura educativa "+row["numero"])
    c.setAuthor("VeriFactu360 EDU")
    c.setFillColor(colors.HexColor("#173853"))
    c.rect(0,h-108,w,108,fill=1,stroke=0)
    c.setFillColor(colors.white);c.setFont("Helvetica-Bold",22)
    c.drawString(40,h-42,"FACTURA")
    c.setFont("Helvetica",11);c.drawString(40,h-65,row["numero"])
    c.drawString(40,h-83,"VeriFactu360 EDU | Formación Profesional")
    c.setFillColor(colors.HexColor("#FCE8B5"));c.rect(0,h-140,w,32,fill=1,stroke=0)
    c.setFillColor(colors.HexColor("#654500"));c.setFont("Helvetica-Bold",10)
    c.drawCentredString(w/2,h-128,"SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL NI JURÍDICA")
    def text(x,y,value,size=11,bold=False):
        c.setFillColor(colors.HexColor("#24374A"));c.setFont("Helvetica-Bold" if bold else "Helvetica",size);c.drawString(x,y,str(value))
    def fit(x,y,value,width=250):
        value=str(value);size=11
        while size>7 and c.stringWidth(value,"Helvetica",size)>width:size-=.5
        text(x,y,value,size)
    text(40,h-178,"EMISOR",10,True);fit(40,h-198,empresa);text(40,h-216,row["empresa"],10)
    text(315,h-178,"DESTINATARIO",10,True);fit(315,h-198,row["cliente"],235)
    text(315,h-216,"Fecha: "+d["FechaExpedicionFactura"],10)
    text(40,h-244,"Tipo: "+("Completa" if d["TipoFactura"]=="F1" else "Simplificada" if d["TipoFactura"]=="F2" else "Rectificativa "+d["TipoFactura"]+" / "+d["TipoRectificativa"]))
    if d.get("TipoRectificativa"):
        text(40,h-260,"Original: "+d["FacturaRectificada"]+" | Base: "+d["BaseRectificada"]+" | Cuota: "+d["CuotaRectificada"],9)
        if d["TipoRectificativa"]=="S":
            from decimal import Decimal
            delta=Decimal(d["ImporteTotal"])-Decimal(d["BaseRectificada"])-Decimal(d["CuotaRectificada"])
            text(40,h-272,"Efecto neto de la sustitución: "+str(delta)+" EUR",9)
    if "LineasEDU" in d:
        return multiline_pdf(row,empresa,d)
    y=h-293
    c.setFillColor(colors.HexColor("#E8F0F6"));c.rect(40,y-10,w-80,30,fill=1,stroke=0)
    for x,label in [(48,"Concepto"),(310,"Unidades"),(385,"Precio EUR"),(480,"Base EUR")]:text(x,y,label,10,True)
    fit(48,y-35,row["concepto"],250);text(325,y-35,row["cantidad"]);text(385,y-35,row["precio"]);text(480,y-35,d["Base"])
    for yy,label,value in [(y-84,"Base imponible",d["Base"]),(y-106,d["Impuesto"]+" "+d["TipoImpositivo"]+" %",d["CuotaTotal"]),(y-142,"TOTAL FACTURA",d["ImporteTotal"])]:
        text(310,yy,label,12,yy==y-142);c.setFont("Helvetica-Bold" if yy==y-142 else "Helvetica",12);c.drawRightString(w-48,yy,value+" EUR")
    c.setStrokeColor(colors.HexColor("#CCD7E0"));c.line(40,y-165,w-40,y-165)
    url=cotejo_url(d);qr=QrCodeWidget(url);x1,y1,x2,y2=qr.getBounds();size=120
    drawing=Drawing(size,size,transform=[size/(x2-x1),0,0,size/(y2-y1),-x1*size/(x2-x1),-y1*size/(y2-y1)])
    drawing.add(qr);renderPDF.draw(drawing,c,40,130)
    text(180,229,"QR DE COTEJO EDUCATIVO",12,True)
    text(180,210,"Comprueba si el receptor recibió el registro.",10)
    text(180,192,"Solo accesible en el ordenador del laboratorio.",10)
    text(180,174,"Abrir servicio de cotejo",11,True)
    c.linkURL(url,(180,169,330,186),relative=0)
    text(40,102,"Huella SHA-256 del registro:",9,True);text(40,87,d["HuellaRegistro"],9)
    text(40,49,"Documento ficticio. No acredita una operación real ni una remisión a Hacienda.",9)
    c.showPage();c.save();return out.getvalue()

def multiline_pdf(row,empresa,d):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from xml.sax.saxutils import escape
    out=BytesIO();styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="EDU",parent=styles["Normal"],fontSize=9,leading=12))
    def p(value):return Paragraph(escape(str(value)),styles["EDU"])
    def tab(rows,widths):
        t=Table(rows,colWidths=widths,repeatRows=1,hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#E8F0F6")),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),9),("VALIGN",(0,0),(-1,-1),"TOP"),("LINEBELOW",(0,0),(-1,-1),.3,colors.HexColor("#CCD7E0")),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))
        return t
    totals=calculos.unpack(d["LineasEDU"],d["Impuesto"])
    story=[Paragraph("FACTURA "+escape(row["numero"]),styles["Title"]),p("SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL NI JURÍDICA"),Spacer(1,12),p("Emisor: "+empresa+" | "+row["empresa"]),p("Destinatario: "+row["cliente"]),p("Fecha: "+d["FechaExpedicionFactura"]+" | Tipo: "+d["TipoFactura"]),Spacer(1,12)]
    rows=[["Concepto","Cantidad","Precio EUR","Dto. %","Tipo %","Base EUR"]]
    for l in totals["lineas"]:rows.append([p(l["concepto"]),l["cantidad"],l["precio"],l["descuento"],l["tipo"],l["base"]])
    story.extend([tab(rows,[172,60,78,56,55,90]),Spacer(1,12),Paragraph("Desglose "+d["Impuesto"],styles["Heading3"])])
    rows=[["Tipo %","Base EUR","Cuota EUR"]]+[[g["tipo"],g["base"],g["cuota"]] for g in totals["desglose"]]
    story.extend([tab(rows,[100,160,160]),Spacer(1,8),p("Base total: "+d["Base"]+" EUR | Cuota total: "+d["CuotaTotal"]+" EUR"),Paragraph("TOTAL: "+d["ImporteTotal"]+" EUR",styles["Heading2"])])
    url=cotejo_url(d);qr=QrCodeWidget(url);x1,y1,x2,y2=qr.getBounds();size=100
    drawing=Drawing(size,size,transform=[size/(x2-x1),0,0,size/(y2-y1),-x1*size/(x2-x1),-y1*size/(y2-y1)])
    drawing.add(qr)
    link=Paragraph('<link href="'+escape(url, {'"':'&quot;'})+'" color="#245d84">Abrir servicio de cotejo educativo</link>',styles["EDU"])
    story.append(KeepTogether([drawing,link,p("Huella SHA-256: "+d["HuellaRegistro"])]))
    def page_footer(c,doc):
        c.setFont("Helvetica",8);c.setFillColor(colors.HexColor("#654500"))
        c.drawString(40,24,"SIMULACIÓN EDUCATIVA · SIN VALIDEZ FISCAL")
        c.drawRightString(A4[0]-40,24,"Página "+str(doc.page))
    SimpleDocTemplate(out,pagesize=A4,leftMargin=40,rightMargin=40,topMargin=35,bottomMargin=40,title="Factura educativa "+row["numero"]).build(story,onFirstPage=page_footer,onLaterPages=page_footer)
    return out.getvalue()
