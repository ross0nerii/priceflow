"""Generate fictional spreadsheet and PDF supplier fixtures (no private data)."""
from pathlib import Path
from openpyxl import Workbook
from reportlab.pdfgen import canvas
HERE=Path(__file__).parent
rows=[["SKU","Product","Unit price","Currency","MOQ","Unit"],
      ["HX-100","Hex bolt M8",0.15,"USD",100,"ea"],
      ["HX-200","Hex bolt M10",0.31,"USD",100,"ea"],
      ["BR-10","Brass washer",0.10,"USD",100,"ea"],
      ["WB-05","Wall bracket",3.50,"USD",20,"ea"]]
w=Workbook();s=w.active;s.title="Price list"
for row in rows:s.append(row)
w.save(HERE/"atlas.xlsx")
p=canvas.Canvas(str(HERE/"summit.pdf"));p.setFont("Helvetica",11)
for i,line in enumerate(["SKU | Product | Unit price | Currency | MOQ | Unit","HX100 | Hex bolt M8 | 0.17 | USD | 100 | ea","HX200 | Hex bolt M10 | 0.22 | USD | 100 | ea","BR10 | Brass washer | 0.08 | USD | 100 | ea","NEW-1 | Safety goggles | 2.45 | USD | 1 | ea","BAD-9 | Invalid offer | n/a | USD | 1 | ea"]):
 p.drawString(40,760-22*i,line)
p.save()
