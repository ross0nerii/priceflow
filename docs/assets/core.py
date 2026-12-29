"""Untrusted document ingestion, normalization, comparison, and audit reports."""
from __future__ import annotations
import csv, io, re, json, os, unicodedata, urllib.request, zipfile
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from openpyxl import load_workbook, Workbook
from pypdf import PdfReader

MAX_BYTES=5*1024*1024
MAX_ROWS=5000
MAX_FILES=12
CURRENCY={"USD","EUR","RUB","KZT","GBP"}
ALIASES={
 "sku":{"sku","item code","product code","article","артикул","код","part number","part no","item"},
 "name":{"name","product","product name","description","наименование","товар","название"},
 "price":{"price","unit price","unit cost","cost","цена","цена за единицу","стоимость"},
 "currency":{"currency","ccy","валюта"},
 "supplier":{"supplier","vendor","поставщик"},
 "moq":{"moq","minimum order","мин заказ","minimum quantity"},
 "unit":{"unit","uom","ед","единица"},
}
def clean(x): return unicodedata.normalize("NFKC",str(x or "")).strip()
def header(v): return re.sub(r"\s+"," ",clean(v).lower())
def sku_key(v): return re.sub(r"[\s-]+","",clean(v).upper())
def money(v):
    s=clean(v).replace("\u00a0","").replace(" ","")
    if "," in s and "." in s:
        if s.rfind(",")>s.rfind("."): s=s.replace(".","").replace(",",".")
        else: s=s.replace(",","")
    elif "," in s:
        if re.fullmatch(r"[1-9][0-9]{0,2},[0-9]{3}",s): raise ValueError("ambiguous thousands or decimal separator")
        s=s.replace(",",".")
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,6})?",s): raise ValueError("invalid or ambiguous price")
    try: q=Decimal(s)
    except InvalidOperation: raise ValueError("invalid price")
    if q<=0 or q>Decimal("1000000000"): raise ValueError("price outside allowed range")
    return q
def format_money(q): return str(q.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP))
def parse_rows(rows, source, supplier, default_currency):
    iterator=iter(rows); issues=[]; valid=[]
    for row_number, row in enumerate(iterator,1):
        col={k:i for i,v in enumerate(row) for k,options in ALIASES.items() if header(v) in options}
        if "sku" in col and "name" in col and "price" in col: break
        if row_number>=20: raise ValueError("header not found in first 20 rows; need SKU, product name and price")
    else: raise ValueError("empty document or header missing")
    for idx,row in enumerate(iterator,row_number+1):
        if idx>MAX_ROWS+row_number: raise ValueError("too many rows")
        if not any(clean(x) for x in row): continue
        def get(k,default=""):
            i=col.get(k); return clean(row[i]) if i is not None and i<len(row) and clean(row[i]) else default
        try:
            code=get("sku"); name=get("name")
            if not code or not name or not sku_key(code): raise ValueError("missing SKU or name")
            if len(code)>100 or len(name)>300: raise ValueError("SKU or name too long")
            cur=get("currency",default_currency).upper()
            if cur not in CURRENCY: raise ValueError("unsupported or missing currency")
            vendor=get("supplier",supplier)
            if not vendor or len(vendor)>120: raise ValueError("missing or invalid supplier")
            unit=get("unit","ea").lower()
            unit={"each":"ea","pcs":"ea","шт":"ea","piece":"ea"}.get(unit,unit)
            if not unit or len(unit)>32: raise ValueError("invalid unit")
            moq=int(get("moq","1"))
            if not 1<=moq<=100000: raise ValueError("invalid minimum order quantity")
            p=money(get("price"))
            valid.append({"sku":code,"key":sku_key(code),"name":name,"supplier":vendor,"price":str(p),"currency":cur,"unit":unit,"moq":moq,"source":source,"row":idx})
        except (ValueError,TypeError) as e:
            issues.append({"source":source,"row":idx,"reason":str(e)})
    return valid,issues

def extract_pdf(raw):
    reader=PdfReader(io.BytesIO(raw))
    if reader.is_encrypted: raise ValueError("encrypted PDF not supported")
    if len(reader.pages)>30: raise ValueError("PDF exceeds 30 pages")
    lines=[]
    for page in reader.pages:
        content=page.extract_text(extraction_mode="layout") or ""
        if len(content)>100000: raise ValueError("PDF page has too much text")
        for line in content.splitlines():
            line=line.strip()
            if not line: continue
            if "|" in line: tokens=[x.strip() for x in line.split("|")]
            else: tokens=re.split(r"\s{2,}",line)
            if len(tokens)>=3: lines.append(tokens)
    if not lines: raise ValueError("no table text found (scanned PDFs need OCR)")
    return lines

def import_file(filename, raw, supplier, currency="USD"):
    if not raw or len(raw)>MAX_BYTES: raise ValueError("file empty or exceeds 5 MiB")
    ext=Path(filename).suffix.lower()
    if ext==".csv":
        data=raw.decode("utf-8-sig")
        try: d=csv.Sniffer().sniff(data[:4096], delimiters=",;\t")
        except csv.Error: d=csv.excel
        return parse_rows(csv.reader(io.StringIO(data),d),filename,supplier,currency)
    if ext==".xlsx":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>40*1024*1024: raise ValueError("expanded workbook too large")
        book=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            if len(book.sheetnames)>10: raise ValueError("workbook exceeds 10 sheets")
            valid=[]; issues=[]
            for sheet in book:
                try:
                    v,i=parse_rows(sheet.values,f"{filename}:{sheet.title}",supplier,currency)
                    valid+=v; issues+=i
                except ValueError as e: issues.append({"source":f"{filename}:{sheet.title}","row":None,"reason":str(e)})
            return valid,issues
        finally: book.close()
    if ext==".pdf": return parse_rows(extract_pdf(raw),filename,supplier,currency)
    raise ValueError("only XLSX, CSV and text-based PDF are accepted")

def compare(offers):
    groups=defaultdict(list)
    for o in offers: groups[(o["key"],o["currency"],o["unit"])].append(o)
    result=[]; review=[]
    for (key,cur,unit), rows in sorted(groups.items()):
        # Duplicate supplier quotes are never silently selected.
        by_vendor=defaultdict(list)
        for o in rows: by_vendor[o["supplier"].casefold()].append(o)
        duplicates=[o for r in by_vendor.values() if len(r)>1 for o in r]
        if duplicates:
            review.append({"sku":key,"currency":cur,"unit":unit,"reason":"duplicate supplier quote; verify current version","offers":rows})
            continue
        # Compare unit prices only where order minimums agree.
        if len(set(o["moq"] for o in rows))>1:
            review.append({"sku":key,"currency":cur,"unit":unit,"reason":"minimum order quantities differ","offers":rows})
            continue
        names={re.sub(r"[^\w]+","",o["name"].casefold()) for o in rows}
        if len(names)>1:
            review.append({"sku":key,"currency":cur,"unit":unit,"reason":"product names differ for same SKU; verify match","offers":rows})
            continue
        ranked=sorted(rows,key=lambda x:(Decimal(x["price"]),x["supplier"]))
        best=ranked[0]; spread=Decimal(ranked[-1]["price"])-Decimal(best["price"])
        pct=spread/Decimal(ranked[-1]["price"])*100 if len(ranked)>1 else Decimal(0)
        result.append({"sku":best["sku"],"name":best["name"],"currency":cur,"unit":unit,"moq":best["moq"],"best_supplier":best["supplier"],"best_price":format_money(Decimal(best["price"])),"quote_count":len(ranked),"price_spread":format_money(spread),"spread_pct":format_money(pct),"offers":ranked})
    # Identical SKU across currencies or units gets separated and clearly flagged.
    variants=defaultdict(set)
    for key,cur,unit in groups: variants[key].add((cur,unit))
    for key,vs in variants.items():
        if len(vs)>1: review.append({"sku":key,"reason":"currency or unit mismatch; groups kept separate","variants":[list(v) for v in sorted(vs)]})
    return result,review

def analyze(documents):
    offers=[]; issues=[]
    if not documents or len(documents)>MAX_FILES: raise ValueError("provide 1–12 files")
    for name,raw,supplier,currency in documents:
        try: v,i=import_file(name,raw,supplier,currency); offers+=v;issues+=i
        except Exception as e: issues.append({"source":name,"row":None,"reason":str(e)[:250]})
    results,review=compare(offers)
    return {"summary":{"files":len(documents),"valid_offers":len(offers),"comparable_products":len(results),"multi_supplier_products":sum(x["quote_count"]>1 for x in results),"review_items":len(review),"rejected_rows":len(issues)},"products":results,"review":review,"issues":issues}

def spreadsheet_safe(v):
    return "'" + v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@","\t","\r")) else v

def workbook(report):
    w=Workbook(); s=w.active;s.title="Comparison"
    keys=["sku","name","currency","unit","moq","best_supplier","best_price","quote_count","price_spread","spread_pct"]
    s.append(keys)
    for p in report["products"]: s.append([spreadsheet_safe(p[k]) for k in keys])
    a=w.create_sheet("Audit"); ak=["sku","name","supplier","price","currency","unit","moq","source","row"]; a.append(ak)
    for p in report["products"]:
        for v in p["offers"]: a.append([spreadsheet_safe(v.get(k)) for k in ak])
    e=w.create_sheet("Review"); e.append(["type","detail"])
    for kind in ("review","issues"):
        for item in report[kind]:e.append([kind,spreadsheet_safe(json.dumps(item,ensure_ascii=False))])
    from openpyxl.styles import Font, PatternFill
    for sheet in w:
        sheet.freeze_panes="A2";sheet.auto_filter.ref=sheet.dimensions
        for cell in sheet[1]:cell.font=Font(color="FFFFFF",bold=True);cell.fill=PatternFill("solid",fgColor="173C50")
        for c in sheet.columns:
            letter=c[0].column_letter;sheet.column_dimensions[letter].width=min(65,max(14,len(str(c[0].value))+3))
    b=io.BytesIO();w.save(b);return b.getvalue()

def summarize_ai(report):
    """Optional opt-in, sends only aggregated metrics, never document text or supplier names."""
    key=os.getenv("PRICEFLOW_AI_API_KEY")
    base=os.getenv("PRICEFLOW_AI_BASE_URL","https://api.openai.com/v1").rstrip("/")
    model=os.getenv("PRICEFLOW_AI_MODEL")
    if not key or not model: raise ValueError("AI requires PRICEFLOW_AI_API_KEY and PRICEFLOW_AI_MODEL")
    counts={k:int(report["summary"][k]) for k in ("files","valid_offers","comparable_products","multi_supplier_products","review_items","rejected_rows")}
    if any(v<0 or v>1000000 for v in counts.values()):raise ValueError("invalid summary counts")
    payload={"model":model,"messages":[{"role":"system","content":"Write a 3-bullet procurement operations summary based only on the supplied aggregate metrics. No invented numbers, savings or recommendations to make purchases. Explain review before orders."},{"role":"user","content":json.dumps(counts)}],"max_tokens":250}
    req=urllib.request.Request(base+"/chat/completions",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
    with urllib.request.urlopen(req,timeout=20) as res: result=json.load(res)
    return str(result["choices"][0]["message"]["content"])[:3000]
