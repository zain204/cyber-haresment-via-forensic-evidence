import re
from dataclasses import dataclass
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Page width minus margins (2 cm each side) minus the frame padding
CONTENT_WIDTH = A4[0] - 4 * cm - 12

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class AnalysisSummary:
    category: str
    severity: str
    confidence: float
    language: str
    model_version: str
    review_status: str
    effective_category: str | None
    effective_severity: str | None
    reviewer_comment: str | None


@dataclass(frozen=True)
class MessageLine:
    sent_at: str | None
    sender: str | None
    text: str


@dataclass(frozen=True)
class EvidenceSection:
    evidence_number: str
    filename: str
    evidence_type: str
    source_platform: str
    sender_identifier: str | None
    original_timestamp: str | None
    uploaded_at: str
    file_size: int
    sha256: str
    integrity: str
    ledger: str
    analysis: AnalysisSummary | None
    messages: list[MessageLine]
    message_total: int | None
    messages_truncated: bool


@dataclass(frozen=True)
class ReportData:
    report_number: str
    title: str
    generated_at: str
    generated_by: str
    case_number: str
    case_title: str
    case_description: str
    case_status: str
    case_priority: str
    incident_date: str | None
    accused_identifier: str | None
    complainant_name: str
    summary: str | None
    evidence: list[EvidenceSection]
    entities: dict[str, list[tuple[str, int]]]
    ledger_valid: bool
    ledger_records: int
    ledger_head: str | None
    ledger_reason: str | None
    notes: list[str]


# ---------- styles ----------

_base = getSampleStyleSheet()
TITLE = ParagraphStyle("ReportTitle", parent=_base["Title"], fontSize=20, leading=24, spaceAfter=6)
H1 = ParagraphStyle(
    "H1", parent=_base["Heading1"], fontSize=14, leading=18, spaceBefore=14, spaceAfter=6,
    textColor=colors.HexColor("#1f2937"),
)
H2 = ParagraphStyle(
    "H2", parent=_base["Heading2"], fontSize=11.5, leading=15, spaceBefore=12, spaceAfter=4,
    textColor=colors.HexColor("#1f2937"),
)
BODY = ParagraphStyle("Body", parent=_base["BodyText"], fontSize=9.5, leading=13)
H3 = ParagraphStyle("H3", parent=BODY, fontName="Helvetica-Bold", spaceBefore=8, spaceAfter=3)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8, leading=10.5, textColor=colors.HexColor("#4b5563"))
CONF = ParagraphStyle("Conf", parent=SMALL, textColor=colors.HexColor("#b91c1c"), fontName="Helvetica-Bold")
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=8.5, leading=11)
LABEL = ParagraphStyle("Label", parent=CELL, fontName="Helvetica-Bold")
HEAD = ParagraphStyle("Head", parent=CELL, fontName="Helvetica-Bold")
MONO = ParagraphStyle("Mono", parent=CELL, fontName="Courier", fontSize=7.5, leading=9.5)


# ---------- helpers ----------

def _safe(value: object) -> str:
    """Make text printable with the built-in PDF fonts (Latin characters only)."""
    text = "" if value is None else str(value)
    text = _CONTROL_CHARS.sub("", text)
    return text.encode("cp1252", errors="replace").decode("cp1252")


def _para(value: object, style: ParagraphStyle = BODY) -> Paragraph:
    text = escape(_safe(value)).replace("\r", "").replace("\n", "<br/>")
    return Paragraph(text, style)


def _size_text(size: int) -> str:
    if size < 1024:
        return f"{size} bytes"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _grid(rows: list[list], fractions: list[float], *, header: bool = True) -> Table:
    table = Table(
        rows,
        colWidths=[CONTENT_WIDTH * fraction for fraction in fractions],
        repeatRows=1 if header else 0,
    )
    style = [
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")))
    table.setStyle(TableStyle(style))
    return table


def _kv_table(rows: list[tuple[str, str]], mono_labels: frozenset[str] = frozenset()) -> Table:
    cells = [
        [_para(label, LABEL), _para(value, MONO if label in mono_labels else CELL)]
        for label, value in rows
    ]
    table = _grid(cells, [0.25, 0.75], header=False)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6"))]))
    return table


def _footer(report_number: str):
    def draw(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#6b7280"))
        canvas.drawString(
            2 * cm, 1.2 * cm, f"{_safe(report_number)} - CONFIDENTIAL - Cyber Harassment Forensic System"
        )
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    return draw


# ---------- sections ----------

def _cover(data: ReportData) -> list:
    rows = [
        ("Report number", data.report_number),
        ("Generated at", data.generated_at),
        ("Generated by", data.generated_by),
        ("Case number", data.case_number),
        ("Case title", data.case_title),
        ("Case status", data.case_status),
        ("Priority", data.case_priority),
        ("Incident date", data.incident_date or "Not stated"),
        ("Accused identifier", data.accused_identifier or "Not stated"),
        ("Complainant", data.complainant_name),
    ]
    return [
        _para("CONFIDENTIAL - for authorized use only", CONF),
        _para(data.title, TITLE),
        Spacer(1, 6),
        _kv_table(rows),
        _para("Case description", H1),
        _para(data.case_description),
        _para("Investigator summary", H1),
        _para(data.summary or "No investigator summary was provided."),
    ]


def _result_after_review(analysis: AnalysisSummary | None) -> str:
    if analysis is None:
        return "Not analyzed"
    if analysis.review_status == "rejected":
        return "AI result rejected by reviewer"
    return f"{analysis.effective_category} / {analysis.effective_severity} ({analysis.review_status})"


def _overview(data: ReportData) -> list:
    story = [_para("Evidence overview", H1)]
    rows: list[list] = [
        [
            _para(label, HEAD)
            for label in ("#", "Evidence no.", "File", "Type / platform", "Integrity", "Result after review")
        ]
    ]
    for index, section in enumerate(data.evidence, start=1):
        rows.append(
            [
                _para(index, CELL),
                _para(section.evidence_number, CELL),
                _para(section.filename, CELL),
                _para(f"{section.evidence_type} / {section.source_platform}", CELL),
                _para(section.integrity, CELL),
                _para(_result_after_review(section.analysis), CELL),
            ]
        )
    story.append(_grid(rows, [0.05, 0.17, 0.27, 0.19, 0.14, 0.18]))
    return story


def _evidence_details(index: int, section: EvidenceSection) -> list:
    story = [_para(f"Evidence {index}: {section.evidence_number}", H2)]
    rows = [
        ("File name", section.filename),
        ("Type", f"{section.evidence_type} ({section.source_platform})"),
        ("Sender", section.sender_identifier or "Not stated"),
        ("Original time", section.original_timestamp or "Not stated"),
        ("Uploaded at", section.uploaded_at),
        ("File size", _size_text(section.file_size)),
        ("SHA-256", section.sha256),
        ("Integrity", section.integrity),
        ("Ledger", section.ledger),
    ]
    story.append(_kv_table(rows, mono_labels=frozenset({"SHA-256"})))

    analysis = section.analysis
    if analysis is not None:
        story.append(_para("AI analysis and review", H3))
        story.append(
            _kv_table(
                [
                    ("AI result", f"{analysis.category} / {analysis.severity} (confidence {analysis.confidence:.0%})"),
                    ("Language", analysis.language),
                    ("Model", analysis.model_version),
                    ("Review status", analysis.review_status),
                    ("Result after review", _result_after_review(analysis)),
                    ("Reviewer comment", analysis.reviewer_comment or "-"),
                ]
            )
        )

    if section.messages:
        story.append(_para("Message excerpt", H3))
        rows_m: list[list] = [[_para(label, HEAD) for label in ("Time", "Sender", "Message")]]
        for message in section.messages:
            rows_m.append(
                [
                    _para(message.sent_at or "-", CELL),
                    _para(message.sender or "-", CELL),
                    _para(message.text, CELL),
                ]
            )
        story.append(_grid(rows_m, [0.21, 0.19, 0.60]))
        if section.messages_truncated and section.message_total:
            story.append(
                _para(
                    f"Showing {len(section.messages)} of {section.message_total} messages. "
                    "See the full evidence for the complete conversation.",
                    SMALL,
                )
            )
    return story


def _entities(data: ReportData) -> list:
    story = [_para("Extracted entities", H1)]
    if not data.entities:
        story.append(_para("No entities were extracted from the evidence."))
        return story
    for label, values in data.entities.items():
        story.append(_para(label, H3))
        rows: list[list] = [[_para("Value", HEAD), _para("Occurrences", HEAD)]]
        rows.extend([_para(value, CELL), _para(count, CELL)] for value, count in values)
        story.append(_grid(rows, [0.80, 0.20]))
    return story


def _integrity(data: ReportData) -> list:
    rows = [
        ("Ledger status", "Valid" if data.ledger_valid else "COMPROMISED"),
        ("Ledger records", str(data.ledger_records)),
        ("Ledger head hash", data.ledger_head or "-"),
    ]
    if data.ledger_reason:
        rows.append(("Problem found", data.ledger_reason))
    return [
        _para("Integrity and ledger", H1),
        _kv_table(rows, mono_labels=frozenset({"Ledger head hash"})),
    ]


def _notes(data: ReportData) -> list:
    story = [_para("Notes and limitations", H1)]
    story.extend(_para(f"- {note}", BODY) for note in data.notes)
    return story


def build_report_pdf(data: ReportData) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=_safe(data.title),
        author="Cyber Harassment Forensic System",
    )

    story: list = []
    story += _cover(data)
    story += _overview(data)
    story.append(_para("Evidence details", H1))
    for index, section in enumerate(data.evidence, start=1):
        story += _evidence_details(index, section)
    story += _entities(data)
    story += _integrity(data)
    story += _notes(data)

    footer = _footer(data.report_number)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()