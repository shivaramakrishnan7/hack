from fpdf import FPDF
import io

pdf = FPDF()
pdf.add_page()
pdf.set_font("Helvetica", size=12)
pdf.cell(200, 10, txt="Test", ln=True, align='C')
res = pdf.output()
print(f"Result type: {type(res)}")
if isinstance(res, (bytes, bytearray)):
    print(f"Length: {len(res)}")
else:
    print(f"Content: {res[:50]}...")
