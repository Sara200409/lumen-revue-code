import sys, fitz
d = fitz.open(r"..\Guide_Interface_Lumen.pdf")
out = r"C:\Users\hp\AppData\Local\Temp\claude\s\226090116343\scratchpad\prev"
pages = [int(x) for x in sys.argv[1:]] or range(1, len(d) + 1)
for n in pages:
    d[n - 1].get_pixmap(dpi=int(80)).save(f"{out}\p{n:02}.png")
print(len(d), "pages")
