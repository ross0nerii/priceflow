import base64, io, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app.core import analyze, workbook, money, import_file
from app.main import app

CSV=b"SKU,Product,Price,Currency,MOQ,Unit\nA-1,Widget,10,USD,1,ea\n"
CSV2=b"SKU,Product,Price,Currency,MOQ,Unit\nA1,Widget,8,USD,1,ea\n"

class PriceFlowTest(unittest.TestCase):
    def setUp(self):self.c=TestClient(app)
    def test_demo_formats(self):
        r=self.c.get("/api/demo")
        self.assertEqual(r.status_code,200)
        d=r.json();self.assertEqual(d["summary"],{"files":3,"valid_offers":12,"comparable_products":4,"multi_supplier_products":3,"review_items":1,"rejected_rows":1})
        self.assertEqual(next(p for p in d["products"] if p["sku"].replace("-","")=="HX100")["best_supplier"],"Atlas")
    def test_base64_api(self):
        d={"documents":[{"filename":"a.csv","supplier":"A","content_base64":base64.b64encode(CSV).decode()},{"filename":"b.csv","supplier":"B","content_base64":base64.b64encode(CSV2).decode()}]}
        r=self.c.post("/api/compare",json=d);self.assertEqual(r.status_code,200)
        p=r.json()["products"][0];self.assertEqual(p["best_price"],"8.00");self.assertEqual(p["spread_pct"],"20.00")
    def test_upload_api(self):
        r=self.c.post("/api/upload",files=[("files",("a.csv",CSV,"text/csv")),("files",("b.csv",CSV2,"text/csv"))])
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()["products"][0]["best_supplier"],"b")
    def test_export(self):
        r=self.c.post("/api/export",json={"report":self.c.get("/api/demo").json()})
        self.assertEqual(r.status_code,200);w=load_workbook(io.BytesIO(r.content));self.assertEqual(w.sheetnames,["Comparison","Audit","Review"])
        self.assertEqual(w["Comparison"].max_row,5)
    def test_currency_not_mixed(self):
        r=analyze([("a.csv",CSV,"A","USD"),("b.csv",CSV2.replace(b"USD",b"EUR"),"B","EUR")]);self.assertEqual(len(r["products"]),2);self.assertIn("currency",r["review"][0]["reason"])
    def test_moq_and_name_mismatch(self):
        for other in (CSV2.replace(b",1,ea",b",10,ea"),CSV2.replace(b"Widget",b"Other")):
            r=analyze([("a.csv",CSV,"A","USD"),("b.csv",other,"B","USD")]);self.assertEqual(r["products"],[]);self.assertEqual(len(r["review"]),1)
    def test_duplicate_supplier(self):
        r=analyze([("a.csv",CSV,"A","USD"),("b.csv",CSV2,"A","USD")]);self.assertEqual(r["products"],[]);self.assertIn("duplicate",r["review"][0]["reason"])
    def test_invalid_rows(self):
        r=analyze([("a.csv",CSV.replace(b"10",b"-10"),"A","USD")]);self.assertEqual(r["summary"]["rejected_rows"],1)
    def test_local_number(self): self.assertEqual(str(money("1 234,56")),"1234.56")
    def test_ambiguous_price(self):
        with self.assertRaises(ValueError):money("1,000")
    def test_empty_normalized_sku(self):
        r=analyze([("a.csv",CSV.replace(b"A-1",b"---"),"A","USD")]);self.assertEqual(r["summary"]["rejected_rows"],1)
    def test_browser_core_parity(self):
        root=Path(__file__).resolve().parents[1];self.assertEqual((root/"docs/assets/core.py").read_bytes(),(root/"app/core.py").read_bytes())
    def test_formula_injection(self):
        r=analyze([("a.csv",CSV.replace(b"Widget",b"=2+2"),"A","USD")]);w=load_workbook(io.BytesIO(workbook(r)));self.assertEqual(w["Comparison"]["B2"].value,"'=2+2")
    def test_bad_file(self):
        r=analyze([("a.exe",b"abc","A","USD")]);self.assertEqual(r["summary"]["rejected_rows"],1)
    def test_health_and_ui(self):
        self.assertEqual(self.c.get("/health").json()["status"],"ok")
        self.assertIn("PriceFlow",self.c.get("/").text)
        self.assertEqual(self.c.get("/static/app.js").status_code,200)
    def test_invalid_base64(self):
        r=self.c.post("/api/compare",json={"documents":[{"filename":"a.csv","supplier":"A","content_base64":"!!!"}]});self.assertEqual(r.status_code,422)

if __name__=="__main__":unittest.main()
