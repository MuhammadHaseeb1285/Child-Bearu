"""Printable PDF reports."""
import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TEAL = colors.HexColor("#0f6b66")


def build(title, blocks):
    """blocks: [(heading, [(label, value), ...]), ...]"""
    styles = getSampleStyleSheet()
    body, head = styles["BodyText"], styles["Heading3"]
    head.textColor = TEAL
    story = [Paragraph("Child Bearu", styles["Normal"]), Paragraph(escape(title), styles["Title"]),
             Paragraph(f"Confidential. Printed {datetime.now():%d %B %Y}.", styles["Normal"]), Spacer(1, 14)]
    for heading, rows in blocks:
        story.append(Paragraph(escape(heading), head))
        table = Table([[Paragraph(f"<b>{escape(label)}</b>", body), Paragraph(escape(value or "-").replace("\n", "<br/>"), body)]
                       for label, value in rows], colWidths=[150, 330])
        table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor("#dddddd"))]))
        story += [table, Spacer(1, 10)]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=title).build(story)
    buffer.seek(0)
    return buffer
