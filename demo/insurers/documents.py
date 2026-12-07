"""The payers' PDF settlement letters (one claim each), in each Saudi payer's house style. Returns the PDF as bytes.
Bupa Arabia: a letter with a details box. Arabian Shield: a typed letter, no claim number, name variation.
Also the shared letterhead/table helpers that statements.py (multi-claim PDFs) builds on."""
from fpdf import FPDF
from fpdf.fonts import FontFace

# The hospital's name and address, printed at the top of every letter.
TO = ["The Medical Director", "Al Noor Medical Group", "King Fahd Road, Riyadh 12345, Saudi Arabia"]


# Splits a name into first and last. Example: 'Nouf Al-Otaibi' -> ('Nouf', 'Al-Otaibi').
def split_name(name):
    """'Nouf Al-Otaibi' -> ('Nouf', 'Al-Otaibi'); the surname is the last word, and a one-word name has none."""
    first, _, last = name.strip().rpartition(" ")
    return (first, last) if first else (last, "")


# Writes a number in Saudi/international format. Example: 311600 -> '311,600'.
def sar(x):
    """311600 -> '311,600' (international digit grouping)."""
    return f"{int(x):,}"


# Starts a PDF page with the payer's colour band, logo, name, address and the hospital's address.
def letterhead(name, colour, address, ref, date):
    """Coloured band, logo mark, company name and address, then reference/date and the hospital's address."""
    pdf = FPDF()
    pdf.set_margins(15, 12, 15)
    pdf.add_page()
    pdf.set_auto_page_break(False)
    pdf.set_fill_color(*colour)
    pdf.rect(0, 0, 210, 5, "F")                                         # colour band
    pdf.ellipse(176, 11, 18, 18, "F")                                   # logo mark: a circle with the Arabic-styled initial
    pdf.set_xy(176, 15.5)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(255)
    pdf.cell(18, 9, name[0], align="C")
    pdf.set_xy(15, 12)
    pdf.set_text_color(*colour)
    pdf.cell(0, 8, name.upper(), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(95)
    pdf.multi_cell(0, 4, "\n".join(address), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*colour)
    pdf.line(15, 36, 195, 36)
    pdf.set_xy(15, 42)
    pdf.set_text_color(20)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(120, 5, f"Ref: {ref}")
    pdf.cell(0, 5, f"Date: {date}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.multi_cell(0, 5, "\n".join(TO), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    return pdf


# Adds one paragraph of text to the PDF.
def para(pdf, text, bold=False, gap=3):
    pdf.set_font("Helvetica", "B" if bold else "", 10)
    pdf.multi_cell(0, 5.5, text, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(gap)


# Adds a bordered table to the PDF.
def table(pdf, rows, widths, shade):
    """A bordered table; the first row is the heading."""
    pdf.set_font("Helvetica", "", 9)
    pdf.set_fill_color(255, 255, 255)
    with pdf.table(col_widths=widths, headings_style=FontFace(emphasis="BOLD", fill_color=shade)) as t:
        for row in rows:
            cells = t.row()
            for value in row:
                cells.cell(str(value))
    pdf.ln(4)


# Adds the signature and footer, and returns the finished PDF as bytes.
def finish(pdf, company, team, colour):
    """Sign-off and footer, then the PDF as bytes."""
    para(pdf, f"\nFor {company}", gap=8)
    para(pdf, f"Authorised Signatory\n{team}", bold=True)
    pdf.set_draw_color(*colour)
    pdf.line(15, 278, 195, 278)
    pdf.set_xy(15, 280)
    pdf.set_font("Helvetica", "I", 7)
    pdf.cell(0, 4, "This is a computer-generated letter and does not require a physical signature.", align="C")
    return bytes(pdf.output())


# Bupa Arabia's PDF letter: a details table, patient written surname first ('AL-OTAIBI NOUF').
def bupa(c):
    blue = (0, 102, 178)
    first, last = split_name(c.patient_name)
    pdf = letterhead("Bupa Arabia for Cooperative Insurance", blue, ["King Fahd Road, Riyadh 12345, Saudi Arabia",
                     "CHI Reg. No. SA-129 | Toll free: 800 124 9000 | claims@bupaarabia.sa"],
                     f"BA/CS/2026/{c.claim_id[4:]}-{int(c.paid) % 9000 + 1000}", c.paid_on)
    para(pdf, f"Sub: Settlement of cashless claim - Claim No. {c.claim_id.replace('-', '')}", bold=True)
    para(pdf, "Dear Sirs,\nWe have processed the above claim per the terms and conditions of the policy. "
              "The settlement details are given below:")
    table(pdf, [["Particulars", "Details"], ["Claim No", c.claim_id.replace("-", "")],
                ["Patient", f"{last} {first}".strip().upper()], ["Amount claimed", f"{sar(c.amount_claimed)}"],
                ["Amount approved", f"{sar(c.paid)}"], ["Deduction", f"{sar(c.amount_claimed - c.paid)}"],
                ["Reason", c.reason or "-"]], (50, 130), (220, 232, 245))
    para(pdf, "The approved amount has been credited to your registered bank account by bank transfer.")
    return finish(pdf, "Bupa Arabia for Cooperative Insurance", "Claims Settlement Department", blue)


# Arabian Shield's PDF letter: typed text, no claim number, name with Arabic-influenced variation ('Nouf Al-Otaibi' -> 'nouf al otaibe').
def arabianshield(c):
    golddark = (0, 51, 102)
    name = c.patient_name.lower().replace("a", "a", 1)  # typed with variation
    name = name.replace("otaibi", "otaibe").replace("harbi", "harbe").replace("zahrani", "zahrany")
    pdf = letterhead("Arabian Shield Cooperative Insurance", golddark,
                     ["Cooperative Insurance Company | CHI Licence No. SA-018",
                      "King Abdulaziz Road, Riyadh 11461 | Provider desk: +966 11 455 7000"],
                     f"AC/SA/{c.paid_on[5:7]}/{c.paid}", c.paid_on)
    para(pdf, "Sub: Settlement Advice", bold=True)
    para(pdf, f"Dear Sirs,\nWe have processed the claim of {name} (admitted on {c.admission_date}). Bill amount SAR "
              f"{sar(c.amount_claimed)} ; approved SAR {sar(c.paid)}. Disallowance: {c.reason or 'NIL'}.")
    para(pdf, "The amount will be remitted to your registered bank account within 7 working days. "
              "For any clarification please contact our provider desk, quoting the reference above.")
    return finish(pdf, "Arabian Shield Cooperative Insurance", "Claims Team", golddark)
