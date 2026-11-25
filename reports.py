"""Compact branded PDF reports for property decisions and market snapshots."""

from pathlib import Path
from tempfile import TemporaryDirectory

from analysis import format_currency


def _require_reportlab():
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import Image, SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        return colors, A4, getSampleStyleSheet, cm, SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    except ImportError as exc:
        raise RuntimeError("PDF reporting needs reportlab. Run: pip install -r requirements.txt") from exc


def generate_property_report(path, properties, title="Property Report", match=None, statistics=None):
    """Generate a readable report for one or more selected properties."""
    colors, A4, get_styles, cm, Doc, Paragraph, Spacer, Table, TableStyle, Image = _require_reportlab()
    path = Path(path)
    styles = get_styles()
    story = [Paragraph("<b>PROPINTEL</b>", styles["Title"]), Paragraph(title, styles["Heading2"]), Spacer(1, 0.35 * cm)]
    if statistics:
        rows = [["Market summary", "Value"],
                ["Listings", str(statistics.get("property_count", "-"))],
                ["Average price", _currency(statistics.get("average_price"))],
                ["Median price", _currency(statistics.get("median_price"))],
                ["Average price / sq ft", _currency(statistics.get("average_price_per_sqft"))]]
        story.extend([_table(rows, Table, TableStyle, colors), Spacer(1, 0.35 * cm)])
    # Keep the temporary image beside the requested report. This is more
    # reliable on Windows sandboxes than the system temporary directory.
    with TemporaryDirectory(dir=path.parent) as chart_directory:
        chart_path = _comparison_chart(properties, Path(chart_directory))
        if chart_path:
            story.extend([Paragraph("<b>Selected property price comparison</b>", styles["Heading3"]), Image(str(chart_path), width=16.5 * cm, height=7 * cm), Spacer(1, 0.3 * cm)])
        for index, item in enumerate(properties, start=1):
            name = f"{item.get('bhk') or '-'} BHK {item.get('property_type') or 'Property'}"
            story.append(Paragraph(f"<b>{index}. {name}</b>", styles["Heading3"]))
            rows = [["Price", _currency(item.get("price_inr"))], ["Location", " / ".join(str(item.get(k) or "-") for k in ("locality", "city"))],
                    ["Area", f"{item.get('carpet_area_sqft') or '-'} sq ft"], ["Status", str(item.get("listing_status") or "Available")],
                    ["Bathrooms", str(item.get("bathrooms") or "-")], ["Property ID", str(item.get("property_id") or "-")]]
            if match and index == 1:
                rows.append(["Matching score", f"{match.get('score', 0):.1f}%"])
                rows.append(["Why it matches", "; ".join(match.get("explanation", []))])
            story.extend([_table(rows, Table, TableStyle, colors), Spacer(1, 0.25 * cm)])
        document = Doc(str(path), pagesize=A4, rightMargin=1.5 * cm, leftMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.8 * cm)
        document.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return path


def _comparison_chart(properties, directory):
    """Create a compact report image; silently omit it when Matplotlib is unavailable."""
    try:
        from matplotlib import pyplot as plt
        labels = [f"Property {item.get('property_id', index)}" for index, item in enumerate(properties, start=1)]
        prices = [float(item.get("price_inr") or 0) / 100000 for item in properties]
        if not any(prices):
            return None
        figure, axis = plt.subplots(figsize=(7, 3))
        axis.bar(labels, prices, color="#16B981")
        axis.set_ylabel("Price (INR lakh)")
        axis.set_title("Selected properties")
        axis.spines[["top", "right"]].set_visible(False)
        figure.tight_layout()
        output = directory / "property_prices.png"
        figure.savefig(output, dpi=150)
        plt.close(figure)
        return output
    except (ImportError, ValueError, TypeError):
        return None


def _currency(value):
    """Use PDF-safe ASCII currency text; ReportLab's standard Helvetica lacks ₹."""
    return format_currency(value).replace("₹", "INR ")


def _table(rows, Table, TableStyle, colors):
    table = Table(rows, colWidths=[170, 330])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8F8F2")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#171A19")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8DEDA")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def _draw_footer(canvas, document):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor("#6B716D")
    canvas.drawString(document.leftMargin, 1.0 * 28.35, "Generated by PropIntel - desktop real-estate intelligence")
    canvas.drawRightString(595 - document.rightMargin, 1.0 * 28.35, f"Page {document.page}")
    canvas.restoreState()
