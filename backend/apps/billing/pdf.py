from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.inventory.models import UnitType, fmt_qty

CONTENT_WIDTH = 180 * mm  # A4 (210mm) minus 15mm left & right margins

BLACK = colors.black
GRAY_DARK = colors.HexColor("#222222")
GRAY_MUTED = colors.HexColor("#555555")
GRAY_BORDER = colors.HexColor("#888888")
GRAY_LIGHT_BORDER = colors.HexColor("#cccccc")
GRAY_TINT = colors.HexColor("#f2f2f2")

_ONES = (
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen",
)
_TENS = (
    "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety",
)


def _pdf_text(value: str) -> str:
    return escape(value or "").replace("\n", "<br/>")


def _two_digit_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return f"{_TENS[n // 10]} {_ONES[n % 10]}".strip()


def _int_to_indian_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1_000)
    hundred, rem = divmod(n, 100)

    if crore:
        parts.append(f"{_int_to_indian_words(crore)} Crore")
    if lakh:
        parts.append(f"{_two_digit_words(lakh)} Lakh")
    if thousand:
        parts.append(f"{_two_digit_words(thousand)} Thousand")
    if hundred:
        parts.append(f"{_ONES[hundred]} Hundred")
    if rem:
        parts.append(_two_digit_words(rem))
    return " ".join(parts)


def _amount_in_words(amount: Decimal) -> str:
    quantized = Decimal(amount or 0).quantize(Decimal("0.01"))
    if quantized < 0:
        quantized = -quantized
    rupees = int(quantized)
    paise = int((quantized - rupees) * 100)
    words = f"Rupees {_int_to_indian_words(rupees)}"
    if paise:
        words += f" and Paise {_two_digit_words(paise)}"
    return f"{words} Only"


def _unit_label(item) -> str:
    product = item.product
    if item.unit_type == UnitType.SUB_PACK and product.sub_pack_unit:
        return product.sub_pack_unit
    if item.unit_type == UnitType.PACK and product.pack_unit:
        return product.pack_unit
    return product.base_unit or "Piece"


def _money(value) -> str:
    return f"Rs. {Decimal(value or 0):,.2f}"


def generate_bill_pdf(bill) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Invoice {bill.bill_number}",
    )

    base_styles = getSampleStyleSheet()
    style_shop = ParagraphStyle(
        "ShopName", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=BLACK,
    )
    style_shop_meta = ParagraphStyle(
        "ShopMeta", parent=base_styles["Normal"],
        fontName="Helvetica", fontSize=9, leading=13, textColor=GRAY_DARK,
    )
    style_inv_title = ParagraphStyle(
        "InvTitle", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=18, leading=22, alignment=TA_RIGHT, textColor=BLACK,
    )
    style_inv_meta = ParagraphStyle(
        "InvMeta", parent=base_styles["Normal"],
        fontName="Helvetica", fontSize=9, leading=13, alignment=TA_RIGHT, textColor=GRAY_DARK,
    )
    style_section_lbl = ParagraphStyle(
        "SectionLabel", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=GRAY_MUTED,
    )
    style_section_lbl_r = ParagraphStyle(
        "SectionLabelRight", parent=style_section_lbl, alignment=TA_RIGHT,
    )
    style_cust_name = ParagraphStyle(
        "CustomerName", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=11, leading=15, textColor=BLACK,
    )
    style_body = ParagraphStyle(
        "Body", parent=base_styles["Normal"],
        fontName="Helvetica", fontSize=9, leading=13, textColor=GRAY_DARK,
    )
    style_body_r = ParagraphStyle("BodyRight", parent=style_body, alignment=TA_RIGHT)
    style_item = ParagraphStyle(
        "ItemText", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=BLACK,
    )
    style_item_sub = ParagraphStyle(
        "ItemSub", parent=base_styles["Normal"],
        fontName="Helvetica", fontSize=7.5, leading=10, textColor=GRAY_MUTED,
    )
    style_th_l = ParagraphStyle(
        "ThLeft", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=BLACK, alignment=TA_LEFT,
    )
    style_th_c = ParagraphStyle("ThCenter", parent=style_th_l, alignment=TA_CENTER)
    style_th_r = ParagraphStyle("ThRight", parent=style_th_l, alignment=TA_RIGHT)
    style_words = ParagraphStyle(
        "AmountWords", parent=base_styles["Normal"],
        fontName="Helvetica", fontSize=8.5, leading=12, textColor=GRAY_DARK,
    )
    style_footer_bold = ParagraphStyle(
        "FooterBold", parent=base_styles["Normal"],
        fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=BLACK,
    )
    style_footer_sub = ParagraphStyle(
        "FooterSub", parent=base_styles["Normal"],
        fontName="Helvetica", fontSize=8, leading=11, textColor=GRAY_MUTED,
    )
    style_footer_r = ParagraphStyle("FooterRight", parent=style_footer_sub, alignment=TA_RIGHT)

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

    story = []

    # Top solid black rule
    story.append(HRFlowable(width="100%", thickness=1.5, color=BLACK, spaceBefore=0, spaceAfter=5 * mm))

    # Header: Shop info on left, Invoice title & metadata on right
    shop_lines = [Paragraph(_pdf_text(shop_name), style_shop)]
    if shop_address:
        shop_lines.append(Paragraph(_pdf_text(shop_address), style_shop_meta))
    contact_parts = []
    if shop_phone:
        contact_parts.append(f"Phone: {_pdf_text(shop_phone)}")
    if shop_gstin:
        contact_parts.append(f"GSTIN: {_pdf_text(shop_gstin)}")
    if contact_parts:
        shop_lines.append(Paragraph(" &nbsp;|&nbsp; ".join(contact_parts), style_shop_meta))

    created_local = timezone.localtime(bill.created_at) if timezone.is_aware(bill.created_at) else bill.created_at
    due_val = Decimal(bill.due_total or 0)
    status_label = "DUE PENDING" if due_val > 0 else "PAID IN FULL"

    inv_title = "TAX INVOICE" if bill.is_gst else "INVOICE"
    inv_lines = [
        Paragraph(inv_title, style_inv_title),
        Spacer(1, 1.5 * mm),
        Paragraph(f"<b>Invoice No:</b> {_pdf_text(bill.bill_number)}", style_inv_meta),
        Paragraph(f"<b>Date:</b> {created_local.strftime('%d %b %Y, %I:%M %p')}", style_inv_meta),
        Paragraph(f"<b>Status:</b> <b>{status_label}</b>", style_inv_meta),
    ]

    header_table = Table([[shop_lines, inv_lines]], colWidths=[112 * mm, 68 * mm])
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 5 * mm))

    # Customer & Invoice summary card (white background + crisp B&W border)
    bill_to_block = [
        Paragraph("BILL TO", style_section_lbl),
        Spacer(1, 1 * mm),
        Paragraph(_pdf_text(bill.customer.name), style_cust_name),
    ]
    if bill.customer.phone:
        bill_to_block.append(Paragraph(f"Phone: {_pdf_text(bill.customer.phone)}", style_body))
    if bill.customer.address:
        bill_to_block.append(Paragraph(_pdf_text(bill.customer.address), style_body))
    if bill.customer.gstin:
        bill_to_block.append(Paragraph(f"GSTIN: {_pdf_text(bill.customer.gstin)}", style_body))

    details_block = [
        Paragraph("BILL DETAILS", style_section_lbl_r),
        Spacer(1, 1 * mm),
        Paragraph(f"<b>Bill Type:</b> {'GST Invoice' if bill.is_gst else 'Non-GST Bill'}", style_body_r),
        Paragraph(f"<b>Invoice Amount:</b> {_money(bill.grand_total)}", style_body_r),
    ]
    cust_due = Decimal(getattr(bill.customer, "current_due_balance", 0) or 0)
    if cust_due > 0:
        details_block.append(
            Paragraph(f"<b>Total Account Due:</b> {_money(cust_due)}", style_body_r)
        )

    info_table = Table([[bill_to_block, details_block]], colWidths=[105 * mm, 75 * mm])
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.75, BLACK),
        ("LINEAFTER", (0, 0), (0, -1), 0.5, GRAY_LIGHT_BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 6 * mm))

    # Full-width items table (180mm total), ink-saving B&W style
    if bill.is_gst:
        col_widths = [9 * mm, 65 * mm, 23 * mm, 22 * mm, 15 * mm, 21 * mm, 25 * mm]
        rows = [[
            Paragraph("#", style_th_c),
            Paragraph("Item Description", style_th_l),
            Paragraph("Qty", style_th_r),
            Paragraph("Rate", style_th_r),
            Paragraph("Tax %", style_th_r),
            Paragraph("Tax Amt", style_th_r),
            Paragraph("Total", style_th_r),
        ]]
    else:
        col_widths = [10 * mm, 86 * mm, 28 * mm, 26 * mm, 30 * mm]
        rows = [[
            Paragraph("#", style_th_c),
            Paragraph("Item Description", style_th_l),
            Paragraph("Qty", style_th_r),
            Paragraph("Rate", style_th_r),
            Paragraph("Total", style_th_r),
        ]]

    items = list(bill.items.select_related("product").all())
    for index, item in enumerate(items, start=1):
        desc_parts = [Paragraph(_pdf_text(item.product.name), style_item)]
        if getattr(item.product, "hsn_code", ""):
            desc_parts.append(Paragraph(f"HSN: {_pdf_text(item.product.hsn_code)}", style_item_sub))
        qty_str = f"{fmt_qty(item.quantity)} {_unit_label(item)}"
        if bill.is_gst:
            rows.append([
                str(index),
                desc_parts,
                qty_str,
                _money(item.selling_rate),
                f"{Decimal(item.tax_rate or 0):.1f}%",
                _money(item.tax_amount),
                _money(item.line_total),
            ])
        else:
            rows.append([
                str(index),
                desc_parts,
                qty_str,
                _money(item.selling_rate),
                _money(item.line_total),
            ])

    if not items:
        empty_row = ["-", "No items recorded", "", "", ""]
        if bill.is_gst:
            empty_row.extend(["", ""])
        rows.append(empty_row)

    items_table = Table(rows, repeatRows=1, colWidths=col_widths)
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), GRAY_TINT),
        ("BOX", (0, 0), (-1, -1), 0.75, BLACK),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, BLACK),
        ("LINEBELOW", (0, 1), (-1, -2), 0.4, GRAY_LIGHT_BORDER),
        ("LINEBEFORE", (1, 0), (-1, -1), 0.4, GRAY_LIGHT_BORDER),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTNAME", (-1, 1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("TEXTCOLOR", (0, 1), (-1, -1), BLACK),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ("TOPPADDING", (0, 1), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 6 * mm))

    # Bottom two-column section: Amount in Words + Notes (left), Totals Summary (right)
    left_bottom = [
        Paragraph("AMOUNT IN WORDS", style_section_lbl),
        Spacer(1, 1 * mm),
        Paragraph(_pdf_text(_amount_in_words(bill.grand_total)), style_words),
    ]
    if bill.note:
        left_bottom.append(Spacer(1, 4 * mm))
        left_bottom.append(Paragraph("NOTE", style_section_lbl))
        left_bottom.append(Spacer(1, 1 * mm))
        left_bottom.append(Paragraph(_pdf_text(bill.note), style_words))

    summary_rows = [["Subtotal", _money(bill.subtotal)]]
    if bill.is_gst:
        summary_rows.append(["Tax", _money(bill.tax_total)])
    grand_row = len(summary_rows)
    summary_rows.append(["Grand Total", _money(bill.grand_total)])
    paid_row = len(summary_rows)
    summary_rows.append(["Amount Paid", _money(bill.paid_total)])
    due_row = len(summary_rows)
    summary_rows.append(["Balance Due", _money(bill.due_total)])

    totals_table = Table(summary_rows, colWidths=[38 * mm, 40 * mm])
    totals_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.75, BLACK),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), GRAY_DARK),
        ("BACKGROUND", (0, grand_row), (-1, grand_row), GRAY_TINT),
        ("TEXTCOLOR", (0, grand_row), (-1, grand_row), BLACK),
        ("FONTNAME", (0, grand_row), (-1, grand_row), "Helvetica-Bold"),
        ("FONTSIZE", (0, grand_row), (-1, grand_row), 10),
        ("LINEABOVE", (0, grand_row), (-1, grand_row), 0.8, BLACK),
        ("LINEBELOW", (0, grand_row), (-1, grand_row), 0.8, BLACK),
        ("TEXTCOLOR", (0, paid_row), (-1, paid_row), GRAY_DARK),
        ("FONTNAME", (0, due_row), (-1, due_row), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, due_row), (-1, due_row), BLACK),
        ("LINEABOVE", (0, due_row), (-1, due_row), 0.5, GRAY_BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]))

    bottom_table = Table([[left_bottom, totals_table]], colWidths=[102 * mm, 78 * mm])
    bottom_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 8 * mm),
    ]))
    story.append(bottom_table)

    # Footer
    story.append(Spacer(1, 10 * mm))
    story.append(HRFlowable(width="100%", thickness=0.6, color=GRAY_BORDER, spaceBefore=0, spaceAfter=4 * mm))
    footer_left = [
        Paragraph("Thank you for your business!", style_footer_bold),
        Paragraph("This is a computer-generated invoice.", style_footer_sub),
    ]
    footer_right = [
        Paragraph(f"For {_pdf_text(shop_name)}", ParagraphStyle("ForShop", parent=style_footer_bold, alignment=TA_RIGHT)),
        Spacer(1, 5 * mm),
        Paragraph("Authorized Signatory", style_footer_r),
    ]
    footer_table = Table([[footer_left, footer_right]], colWidths=[110 * mm, 70 * mm])
    footer_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(footer_table)

    doc.build(story)
    return buffer.getvalue()
