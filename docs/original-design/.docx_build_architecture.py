from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "CloudGuardian_Architecture_Design.docx"
ASSET_DIR = ROOT / ".docx_assets"
ASSET_DIR.mkdir(exist_ok=True)

NAVY = "183B5B"
LIGHT_BLUE = "EAF2F8"
PALE_BLUE = "F5F9FC"
LIGHT_GRAY = "D9D9D9"
BLACK = RGBColor(0, 0, 0)


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_border(cell, color=LIGHT_GRAY, size="6"):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + side
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_margins(cell, top=95, start=110, bottom=95, end=110):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin_type, margin_value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn("w:" + margin_type))
        if node is None:
            node = OxmlElement("w:" + margin_type)
            tc_mar.append(node)
        node.set(qn("w:w"), str(margin_value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_width(cell, inches):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(inches * 1440)))
    tc_w.set(qn("w:type"), "dxa")


def apply_font(run, name="Aptos", size=10.5, bold=False, color=BLACK):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:ascii"), name)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), name)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def set_paragraph_spacing(paragraph, before=0, after=6, line=1.12):
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.line_spacing = line


def add_paragraph(doc, text="", style=None, before=0, after=6):
    p = doc.add_paragraph(style=style)
    r = p.add_run(text)
    apply_font(r)
    set_paragraph_spacing(p, before, after)
    return p


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.paragraph_format.left_indent = Inches(0.22 + level * 0.22)
    p.paragraph_format.first_line_indent = Inches(-0.16)
    r = p.add_run(text)
    apply_font(r)
    set_paragraph_spacing(p, after=3)
    return p


def add_labeled_bullet(doc, label, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.paragraph_format.left_indent = Inches(0.22 + level * 0.22)
    p.paragraph_format.first_line_indent = Inches(-0.16)
    r = p.add_run(label)
    apply_font(r, bold=True)
    r = p.add_run(text)
    apply_font(r)
    set_paragraph_spacing(p, after=3)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    r = p.add_run(text)
    apply_font(r, size=15 if level == 1 else 12.5, bold=True)
    set_paragraph_spacing(p, before=16 if level == 1 else 10, after=6)
    p.paragraph_format.keep_with_next = True
    return p


def add_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.autofit = False
    table.style = "Table Grid"
    header = table.rows[0]
    set_repeat_table_header(header)
    for idx, title in enumerate(headers):
        cell = header.cells[idx]
        set_width(cell, widths[idx])
        set_cell_shading(cell, NAVY)
        set_cell_border(cell)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(title)
        apply_font(r, size=9.2, bold=True, color=RGBColor(255, 255, 255))
        set_paragraph_spacing(p, after=0, line=1.0)
    for row_num, values in enumerate(rows):
        cells = table.add_row().cells
        for idx, value in enumerate(values):
            cell = cells[idx]
            set_width(cell, widths[idx])
            set_cell_border(cell)
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if row_num % 2 == 1:
                set_cell_shading(cell, PALE_BLUE)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(value)
            apply_font(r, size=9.15)
            set_paragraph_spacing(p, after=0, line=1.05)
    return table


def load_font(size, bold=False):
    candidates = [
        r"C:\\Windows\\Fonts\\arialbd.ttf" if bold else r"C:\\Windows\\Fonts\\arial.ttf",
        r"C:\\Windows\\Fonts\\calibrib.ttf" if bold else r"C:\\Windows\\Fonts\\calibri.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def arrow(draw, start, end, color="#183B5B", width=5):
    draw.line([start, end], fill=color, width=width)
    x1, y1 = start
    x2, y2 = end
    if abs(x2 - x1) >= abs(y2 - y1):
        direction = 1 if x2 > x1 else -1
        points = [(x2, y2), (x2 - 16 * direction, y2 - 10), (x2 - 16 * direction, y2 + 10)]
    else:
        direction = 1 if y2 > y1 else -1
        points = [(x2, y2), (x2 - 10, y2 - 16 * direction), (x2 + 10, y2 - 16 * direction)]
    draw.polygon(points, fill=color)


def draw_centered_text(draw, box, text, font, fill=(20, 35, 50)):
    left, top, right, bottom = box
    max_width = right - left - 24
    words = text.split()
    lines = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if draw.textbbox((0, 0), trial, font=font)[2] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    line_height = draw.textbbox((0, 0), "Ag", font=font)[3] + 7
    total_height = line_height * len(lines)
    y = top + ((bottom - top - total_height) / 2)
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        x = left + ((right - left - (bbox[2] - bbox[0])) / 2)
        draw.text((x, y), line, font=font, fill=fill)
        y += line_height


def box(draw, xy, label, fill, outline="#183B5B", font=None, radius=16):
    if isinstance(fill, str) and not fill.startswith("#"):
        fill = "#" + fill
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=4)
    draw_centered_text(draw, xy, label, font)


def label(draw, position, text, font, fill=(75, 85, 95)):
    draw.text(position, text, font=font, fill=fill)


def application_diagram(path):
    image = Image.new("RGB", (1800, 820), "white")
    draw = ImageDraw.Draw(image)
    normal = load_font(38)
    small = load_font(30)
    nodes = {
        "client": (70, 290, 300, 430),
        "api": (390, 240, 710, 480),
        "lambda": (800, 240, 1130, 480),
        "db": (1240, 190, 1530, 340),
        "logs": (1240, 450, 1530, 600),
        "unauth": (800, 620, 1130, 780),
        "denied": (1240, 620, 1530, 780),
        "health": (70, 620, 300, 780),
        "health_lambda": (390, 640, 710, 760),
    }
    arrow(draw, (300, 360), (390, 360))
    arrow(draw, (710, 360), (800, 360))
    arrow(draw, (1130, 310), (1240, 265))
    arrow(draw, (1130, 415), (1240, 525))
    arrow(draw, (550, 480), (965, 620))
    arrow(draw, (1130, 480), (1240, 700))
    arrow(draw, (300, 700), (390, 700))
    box(draw, nodes["client"], "Client", "EAF2F8", font=normal)
    box(draw, nodes["api"], "API Gateway\nCognito JWT authorizer", "DCEAF7", font=normal)
    box(draw, nodes["lambda"], "Lambda handlers\ncreate get list update delete", "DCEAF7", font=normal)
    box(draw, nodes["db"], "DynamoDB\nProducts table", "EAF2F8", font=normal)
    box(draw, nodes["logs"], "CloudWatch Logs", "F2F2F2", font=normal)
    box(draw, nodes["unauth"], "401 Unauthorized\nbad or no token", "FCE4D6", font=normal)
    box(draw, nodes["denied"], "403 Forbidden\nwrong group", "FCE4D6", font=normal)
    box(draw, nodes["health"], "GET health\npublic", "F2F2F2", font=normal)
    box(draw, nodes["health_lambda"], "Health Lambda", "F2F2F2", font=small)
    label(draw, (724, 316), "valid token", small)
    label(draw, (1150, 255), "read write", small)
    image.save(path)


def incident_diagram(path):
    image = Image.new("RGB", (1800, 820), "white")
    draw = ImageDraw.Draw(image)
    normal = load_font(38)
    small = load_font(30)
    nodes = {
        "change": (55, 310, 310, 460),
        "trail": (390, 310, 650, 460),
        "event": (730, 270, 1020, 500),
        "lambda": (1100, 270, 1400, 500),
        "table": (1490, 100, 1760, 250),
        "sns": (1490, 340, 1760, 490),
        "logs": (1490, 580, 1760, 730),
        "ignored": (730, 620, 1020, 770),
        "dlq": (1100, 620, 1400, 770),
    }
    arrow(draw, (310, 385), (390, 385))
    arrow(draw, (650, 385), (730, 385))
    arrow(draw, (1020, 385), (1100, 385))
    arrow(draw, (1400, 320), (1490, 175))
    arrow(draw, (1400, 385), (1490, 415))
    arrow(draw, (1400, 460), (1490, 655))
    arrow(draw, (875, 500), (875, 620))
    arrow(draw, (1250, 500), (1250, 620))
    box(draw, nodes["change"], "Change in\nAWS account", "EAF2F8", font=normal)
    box(draw, nodes["trail"], "CloudTrail", "DCEAF7", font=normal)
    box(draw, nodes["event"], "EventBridge rule\nmatch risky events", "DCEAF7", font=normal)
    box(draw, nodes["lambda"], "Incident Lambda\nvalidate severity dedupe", "DCEAF7", font=normal)
    box(draw, nodes["table"], "DynamoDB\nIncidents table", "EAF2F8", font=normal)
    box(draw, nodes["sns"], "SNS\nemail alert", "EAF2F8", font=normal)
    box(draw, nodes["logs"], "CloudWatch Logs", "F2F2F2", font=normal)
    box(draw, nodes["ignored"], "Ignored\nno match", "F2F2F2", font=normal)
    box(draw, nodes["dlq"], "SQS dead letter\nqueue on failure", "FCE4D6", font=normal)
    label(draw, (1036, 335), "match", small)
    label(draw, (886, 540), "no match", small)
    image.save(path)


def configure_document(doc):
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    normal = doc.styles["Normal"]
    normal.font.name = "Aptos"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Aptos")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.space_after = Pt(6)

    title = doc.styles["Title"]
    title.font.name = "Aptos Display"
    title._element.rPr.rFonts.set(qn("w:ascii"), "Aptos Display")
    title._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos Display")
    title.font.size = Pt(25)
    title.font.bold = True
    title.font.color.rgb = BLACK
    title.paragraph_format.space_after = Pt(10)

    for name, size in (("Heading 1", 15), ("Heading 2", 12.5)):
        style = doc.styles[name]
        style.font.name = "Aptos"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Aptos")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK


def main():
    application_path = ASSET_DIR / "application_flow.png"
    incident_path = ASSET_DIR / "incident_flow.png"
    application_diagram(application_path)
    incident_diagram(incident_path)

    doc = Document()
    configure_document(doc)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = title.add_run("CloudGuardian Architecture Design")
    apply_font(r, name="Aptos Display", size=25, bold=True)

    subtitle = doc.add_paragraph()
    r = subtitle.add_run("Serverless product inventory API and AWS security incident detection")
    apply_font(r, size=12)
    set_paragraph_spacing(subtitle, after=15)

    intro = add_paragraph(
        doc,
        "This document describes the complete high-level design for CloudGuardian. It explains the product API, incident detection flow, security boundaries, DynamoDB data model, and the design decisions that keep the project small and safe.",
        after=12,
    )

    add_heading(doc, "1 Overview")
    add_paragraph(doc, "CloudGuardian is a small serverless platform for a fictional retailer, NovaRetail. It provides a protected product inventory API and detects risky changes in the AWS account.")
    add_labeled_bullet(doc, "Product inventory API. ", "Authenticated users can read products. Administrators can create, update, and delete them.")
    add_labeled_bullet(doc, "Security incident detection. ", "Risky AWS changes, such as a security group opened to the internet, are detected, stored as an incident, and sent as an email alert.")
    add_labeled_bullet(doc, "Users. ", "Administrators have full control. Normal users have read-only access.")
    add_labeled_bullet(doc, "Out of scope. ", "Frontend UI, multi-Region deployment, containers, and NAT Gateway are not part of this project.")

    add_heading(doc, "2 Application Flow Product API")
    p = add_paragraph(doc, "Every route except health requires a valid Cognito token. The API authorizer validates the token, while each Lambda checks the user group and can access only the DynamoDB actions assigned to its individual IAM role.", after=7)
    diagram = doc.add_paragraph()
    diagram.alignment = WD_ALIGN_PARAGRAPH.CENTER
    diagram.add_run().add_picture(str(application_path), width=Inches(6.75))
    set_paragraph_spacing(diagram, after=4)
    caption = doc.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = caption.add_run("Application request flow")
    apply_font(r, size=9, color=RGBColor(70, 70, 70))
    set_paragraph_spacing(caption, after=7)
    add_bullet(doc, "A missing or invalid token receives 401 Unauthorized.")
    add_bullet(doc, "A valid user without the administrator group receives 403 Forbidden for restricted actions.")
    add_bullet(doc, "Invalid request data receives 400 Bad Request. Lambda activity is recorded in CloudWatch Logs.")

    add_heading(doc, "3 Incident Flow Security Watchdog")
    add_paragraph(doc, "CloudTrail records AWS account activity. EventBridge filters that activity for risky events, and the Incident Lambda validates the event, assigns a severity, removes duplicates, records the incident, and sends an alert.", after=7)
    diagram = doc.add_paragraph()
    diagram.alignment = WD_ALIGN_PARAGRAPH.CENTER
    diagram.add_run().add_picture(str(incident_path), width=Inches(6.75))
    set_paragraph_spacing(diagram, after=4)
    caption = doc.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = caption.add_run("Security incident detection flow")
    apply_font(r, size=9, color=RGBColor(70, 70, 70))
    set_paragraph_spacing(caption, after=7)
    add_bullet(doc, "Non-matching events are ignored.")
    add_bullet(doc, "A conditional write on the event hash ensures that one event creates one incident and one email.")
    add_bullet(doc, "Failed incident processing is sent to an SQS dead-letter queue for investigation.")

    add_heading(doc, "4 Trust Boundaries")
    add_paragraph(doc, "Trust boundaries identify where untrusted input or privileged access enters the system. Each boundary has a specific protection.", after=7)
    add_table(
        doc,
        ["Boundary", "Risk", "Protection"],
        [
            ("Internet to API Gateway", "Anyone can send any request.", "Cognito JWT authorizer, request validation, and throttling."),
            ("API Gateway to Lambda", "A valid token may belong to the wrong role.", "The handler checks the Cognito group."),
            ("Lambda to DynamoDB", "A function could have over-broad data access.", "Each function uses an IAM role limited to exact actions on the exact table."),
            ("EventBridge to Incident Lambda", "Events may be malformed or repeated.", "Validate fields, deduplicate, and use a dead-letter queue for failures."),
            ("Developer to AWS", "Credentials could be leaked.", "MFA, no root use, gitleaks, and GitHub OIDC with no stored keys."),
        ],
        [1.45, 2.08, 3.42],
    )

    add_heading(doc, "5 Data Model")
    add_heading(doc, "Products Table", level=2)
    add_table(
        doc,
        ["Item", "Design"],
        [
            ("Primary key", "productId - string UUID"),
            ("Attributes", "name, category, price, quantity, createdAt, updatedAt"),
            ("Access", "Get by ID uses GetItem. List all uses Scan at this small scale. Create uses conditional PutItem. Update checks that the item exists. Delete is administrator-only."),
            ("Operations", "On-demand billing and point-in-time recovery enabled before the recovery test."),
        ],
        [1.45, 5.5],
    )
    add_heading(doc, "Incidents Table", level=2)
    add_table(
        doc,
        ["Item", "Design"],
        [
            ("Primary key", "incidentId - hash of eventId, eventName, and source"),
            ("Attributes", "severity, status, eventName, actor, eventTime, createdAt"),
            ("Status lifecycle", "DETECTED to RECORDED to INVESTIGATED to RESOLVED"),
            ("Access", "Conditional PutItem records and deduplicates an incident. GetItem retrieves one incident. Administrators use Scan to list recent incidents."),
            ("Data minimization", "Only fields needed to investigate are stored, not the full raw event."),
        ],
        [1.45, 5.5],
    )

    add_heading(doc, "6 Assumptions and Decisions")
    add_bullet(doc, "One AWS Region is chosen on Day 3 and used for every service.")
    add_bullet(doc, "All infrastructure is defined in SAM or CloudFormation. No infrastructure is created manually in the AWS console.")
    add_bullet(doc, "DynamoDB uses on-demand billing and CloudWatch logs are retained for seven days to stay within the INR 1,000 budget.")
    add_bullet(doc, "Docker, NAT Gateway, and multi-Region deployment are not included.")
    add_bullet(doc, "Moto is used only for logic tests. Cognito, IAM, and EventBridge behavior are checked on real AWS.")

    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
