"""Cálculo didáctico: redondeo de base por línea y cuota por grupo impositivo."""
import json,re
from decimal import Decimal, ROUND_HALF_UP
RATES={"IGIC":("0","3","7","9.5","15","20"),"IVA":("0","4","10","21")}
def money(v):return str(v.quantize(Decimal(".01"),rounding=ROUND_HALF_UP))
def dec(v,pattern):
    if not isinstance(v,str) or not re.fullmatch(pattern,v):raise ValueError("Número inválido")
    return Decimal(v)
def calculate(lines,tax):
    if tax not in RATES or not isinstance(lines,list) or not 1<=len(lines)<=10:raise ValueError("Entre una y diez líneas")
    out=[];groups={}
    for l in lines:
        if not isinstance(l,dict) or set(l)!={"concepto","cantidad","precio","descuento","tipo"}:raise ValueError("Campos de línea")
        name=l["concepto"]
        if not isinstance(name,str) or not re.fullmatch(r"[\w .,/-]{1,70}",name):raise ValueError("Concepto")
        qty=dec(l["cantidad"],r"[0-9]{1,4}(\.[0-9]{1,3})?")
        price=dec(l["precio"],r"[0-9]{1,6}(\.[0-9]{1,2})?")
        discount=dec(l["descuento"],r"[0-9]{1,3}(\.[0-9]{1,2})?")
        rate=l["tipo"]
        if qty<=0 or discount>100 or rate not in RATES[tax]:raise ValueError("Cantidad, descuento o impuesto")
        base=Decimal(money(qty*price*(100-discount)/100))
        groups[rate]=groups.get(rate,Decimal(0))+base
        out.append({**l,"base":money(base)})
    breakdown=[]
    for rate,base in sorted(groups.items(),key=lambda x:Decimal(x[0])):
        breakdown.append({"tipo":rate,"base":money(base),"cuota":money(base*Decimal(rate)/100)})
    b=sum((Decimal(x["base"]) for x in breakdown),Decimal(0))
    q=sum((Decimal(x["cuota"]) for x in breakdown),Decimal(0))
    return {"lineas":out,"desglose":breakdown,"base":money(b),"cuota":money(q),"total":money(b+q)}
def pack(lines):
    return json.dumps(lines,ensure_ascii=True,sort_keys=True,separators=(",",":"))
def unpack(payload,tax):
    if not isinstance(payload,str) or len(payload)>16000:raise ValueError("Líneas demasiado extensas")
    lines=json.loads(payload)
    result=calculate(lines,tax)
    if pack(lines)!=payload:raise ValueError("Formato de líneas no canónico")
    return result
