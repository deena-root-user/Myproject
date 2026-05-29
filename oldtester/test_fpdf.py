from fpdf import FPDF

pdf = FPDF()
pdf.add_page()
pdf.set_font("helvetica", "B", 16)
pdf.multi_cell(0, 10, "Hello World")
out = pdf.output()
print(type(out))
