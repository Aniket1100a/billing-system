from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def generate_bill_pdf(bill):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Invoice {bill.bill_number}",
    )

    styles = getSampleStyleSheet()
    title = ParagraphStyle("InvoiceTitle", parent=styles["Title"], alignment=TA_RIGHT, fontSize=20)
    right = ParagraphStyle("Right", parent=styles["Normal"], alignment=TA_RIGHT)

    story = []

    shop_name = "Shop Billing"
    shop_address = ""
    shop_phone = ""
    shop_gstin = ""
    try:
        from apps.accounts.models import ShopSettings
        shop = ShopSettings.load()
        shop_name = shop.shop_name or shop_name
        shop_address = shop.address
        shop_phone = shop.phone
        shop_gstin = shop.gstin
    except Exception:
        pass

    story.append(Paragraph(shop_name, styles["Title"]))
    if shop_address:
        story.append(Paragraph(shop_address.replace("\n", "<br/>"), styles["Normal"]))
    if shop_phone:
        story.append(Paragraph(f"Phone: {shop_phone}", styles["Normal"]))
    if shop_gstin:
        story.append(Paragraph(f"GSTIN: {shop_gstin}", styles["Normal"]))

    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("INVOICE", title))
    story.append(Paragraph(bill.bill_number, right))
    story.append(Paragraph(bill.created_at.strftime("%d-%m-%Y %I:%M %p"), right))
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("Bill To", styles["Heading3"]))
    story.append(Paragraph(bill.customer.name, styles["Normal"]))
    if bill.customer.phone:
        story.append(Paragraph(f"Phone: {bill.customer.phone}", styles["Normal"]))
    if bill.customer.address:
        story.append(Paragraph(bill.customer.address, styles["Normal"]))
    story.append(Spacer(1, 6 * mm))

    headers = ["#", "Item", "Qty", "Rate", "Tax", "Total"] if bill.is_gst else ["#", "Item", "Qty", "Rate", "Total"]
    rows = [headers]
    for index, item in enumerate(bill.items.select_related("product").all(), start=1):
        qty = f"{item.quantity:.2f} {item.unit_type}"
        if bill.is_gst:
            rows.append([
                str(index), item.product.name, qty,
                f"Rs {item.selling_rate:.2f}",
                f"{item.tax_rate:.1f}%",
                f"Rs {item.line_total:.2f}",
            ])
        else:
            rows.append([
                str(index), item.product.name, qty,
                f"Rs {item.selling_rate:.2f}",
                f"Rs {item.line_total:.2f}",
            ])

    table = Table(rows, repeatRows=1, colWidths=None)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(table)
    story.append(Spacer(1, 8 * mm))

    summary = [["Subtotal", f"Rs {bill.subtotal:.2f}"], ["Grand Total", f"Rs {bill.grand_total:.2f}"], ["Paid", f"Rs {bill.paid_total:.2f}"], ["Balance Due", f"Rs {bill.due_total:.2f}"]]
    if bill.is_gst:
        summary.insert(1, ["Tax", f"Rs {bill.tax_total:.2f}"])

    summary_table = Table(summary, colWidths=[95 * mm, 45 * mm])
    summary_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("LINEABOVE", (0, 1), (-1, 1), 1, colors.black),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(summary_table)

    if bill.note:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph(f"Note: {bill.note}", styles["Normal"]))

    story.append(Spacer(1, 12 * mm))
    story.append(Paragraph("Thank you for your business!", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()
