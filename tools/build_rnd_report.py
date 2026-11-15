from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "pdf" / "GigBid_RnD_Report.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=30, leading=36, textColor=colors.HexColor("#17324D"), alignment=TA_CENTER, spaceAfter=16))
styles.add(ParagraphStyle(name="CoverSub", parent=styles["Normal"], fontSize=12, leading=18, textColor=colors.HexColor("#4C6275"), alignment=TA_CENTER))
styles.add(ParagraphStyle(name="Section", parent=styles["Heading1"], fontSize=17, leading=21, textColor=colors.HexColor("#17324D"), spaceBefore=12, spaceAfter=7, keepWithNext=True))
styles.add(ParagraphStyle(name="Subsection", parent=styles["Heading2"], fontSize=11, leading=14, textColor=colors.HexColor("#176B67"), spaceBefore=8, spaceAfter=4, keepWithNext=True))
styles.add(ParagraphStyle(name="Body2", parent=styles["BodyText"], fontSize=9.3, leading=14, textColor=colors.HexColor("#243746"), spaceAfter=7))
styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#526574")))


def footer(canvas, doc):
    canvas.saveState()
    w, _ = letter
    canvas.setStrokeColor(colors.HexColor("#D7E1E8"))
    canvas.line(0.7 * inch, 0.58 * inch, w - 0.7 * inch, 0.58 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#607482"))
    canvas.drawString(0.72 * inch, 0.39 * inch, "GigBid | R&D Report | 15 November 2026")
    canvas.drawRightString(w - 0.72 * inch, 0.39 * inch, f"Page {doc.page}")
    canvas.restoreState()


def para(text, style="Body2"):
    return Paragraph(text, styles[style])


story = [Spacer(1, 1.05 * inch), para("GigBid", "CoverTitle"),
         para("Research and Development Report", "CoverSub"), Spacer(1, 0.2 * inch),
         para("Evidence-aware freelancer decision support", "CoverSub"), Spacer(1, 0.6 * inch)]
meta = [[para("Project", "Small"), para("GigBid local/demo application", "Body2")],
        [para("Owner", "Small"), para("Fasih Abbasi", "Body2")],
        [para("Date", "Small"), para("15 November 2026", "Body2")],
        [para("Repository", "Small"), para("github.com/FasihAbbasi04/Fasihs-Gigbid", "Body2")],
        [para("Readiness", "Small"), para("Local demo; not deployed for public use", "Body2")]]
tbl = Table(meta, colWidths=[1.25 * inch, 4.9 * inch], hAlign="CENTER")
tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF1F5")), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4E0E8")), ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D4E0E8")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
story += [tbl, Spacer(1, 0.65 * inch), para("This report describes the implemented project and its evidence limits. It does not claim benchmark outcomes that are not present in the repository.", "CoverSub"), PageBreak()]

sections = [
    ("1. Executive summary", ["GigBid is a local decision-support application for evaluating a freelance job, assessing fit and risk, finding portfolio evidence, estimating a price, and drafting a proposal. A human remains responsible for approval. The application deliberately has no endpoint that submits a proposal, messages a client, or spends marketplace credits.", "The implementation combines a FastAPI service, a static browser interface, a structured bid workflow, lexical retrieval variants, evidence-aware drafting checks, and local sample-data helpers. The repository is useful as a runnable demo and technical baseline. It is not a production-ready or publicly deployed service." ]),
    ("2. Problem and objectives", ["A freelancer's response should be relevant to the job while remaining grounded in their actual portfolio. Unverified achievements or metrics create trust and compliance risks. GigBid aims to bring job interpretation, risk review, portfolio matching, pricing guidance, and proposal drafting into one inspectable workflow.", "The design objectives are: provide structured recommendations; carry evidence references into draft claims; make risk and compliance feedback visible; treat incoming job and portfolio text as untrusted input; and stop for explicit human review before any external action." ]),
    ("3. System design", ["The browser UI sends JSON to a same-origin FastAPI API. The API exposes health, job-analysis, and bid-run endpoints and serves the static web UI. Typed handoffs and workflow state are defined under <font name='Courier'>agent/</font>. The bid graph sequences risk assessment, fit analysis, price estimation, draft generation, claim checks, critique/revision, and a compliance guard. The final approval state is <font name='Courier'>pending_human_review</font>.", "Retrieval code in <font name='Courier'>rag/</font> includes token-overlap baseline, BM25, TF-IDF, field-boosted, and hybrid lexical approaches. The portfolio MCP module reads the sample JSON locally and offers skill listing and evidence lookup helpers. It is not a network-published MCP server and does not connect to a live marketplace." ]),
    ("4. Research approach and findings", ["The repository presents an implementation scaffold and deterministic demo data rather than a completed empirical study. The evaluation runner counts jobs, warning signals, and safe jobs in the small sample dataset, but no generated evaluation result or labeled retrieval benchmark is checked in. Therefore this report does not assert which retriever won, that retrieval improved client replies, or that a multi-agent graph outperformed a single-agent approach.", "The implemented design chooses inspectability and conservative boundaries over automated action. Lexical retrieval is deterministic and easy to trace, but exact-term matching can miss paraphrases. A token-overlap claim check can flag potentially unsupported statements but cannot establish truth. These are hypotheses and engineering trade-offs, not quantified comparative findings." ]),
    ("5. Data and evaluation plan", ["Current sample jobs, freelancer profiles, and portfolio items are illustrative synthetic records. The data card remains a TODO in the repository, and no real client or marketplace dataset is represented. This limits external validity and means any result on the starter examples should be reported as a baseline only.", "A stronger evaluation should create a fixed query set with human-labeled relevant evidence, including paraphrase cases and irrelevant distractors. Compare each retrieval variant using precision@k, recall@k, and ranking quality such as nDCG, then inspect unsupported-claim rates and false positives. Test prompt injection using malicious job text, ensure it remains data rather than instruction, and verify the workflow still reaches human review. Record exact dataset size, labels, configuration, and run outputs." ]),
    ("6. Safety, privacy, and limitations", ["The design treats job descriptions, messages, profile details, and portfolio data as untrusted. Evidence identifiers are kept with generated drafts for human inspection. The current application has no authentication, durable database, approval audit log, rate limiting, or restart recovery. Local mock helpers are not production marketplace integrations. The demo should use synthetic data only.", "Before public or real-user use, the project needs authentication and authorization, persistent storage, approval audit events, rate limits, deployment secrets management, monitoring, security review, and integration testing. Any future external action should require a separate explicit approval step and auditable record." ]),
    ("7. Reproduction", ["Use Python 3.11 or newer. Install the development extras with <font name='Courier'>python -m pip install -e &quot;.[dev]&quot;</font>, then start the service with <font name='Courier'>uvicorn apps.api.main:app --reload --host 127.0.0.1 --port 8000</font>. The UI is at <font name='Courier'>http://127.0.0.1:8000</font>, API docs at <font name='Courier'>/docs</font>, and health check at <font name='Courier'>/health</font>. Setup and operational limits are also described in <font name='Courier'>docs/RUNBOOK.md</font> and <font name='Courier'>docs/ARCHITECTURE.md</font>." ]),
    ("8. Conclusion", ["GigBid demonstrates an end-to-end, evidence-aware proposal assistance flow with a clear human approval boundary. Its main contribution at this stage is a structured local prototype and a basis for reproducible evaluation. The next milestone is to document the sample data, run and publish a labeled evaluation, complete security and deployment controls, then record and publish an actual application demo." ]),
]
for title, paragraphs in sections:
    story.append(para(title, "Section"))
    for item in paragraphs:
        story.append(para(item))

story.append(para("Project references", "Section"))
for item in ["Repository: https://github.com/FasihAbbasi04/Fasihs-Gigbid", "Technical write-up: docs/TECHNICAL_WRITEUP.md", "Architecture and operational notes: docs/ARCHITECTURE.md and docs/RUNBOOK.md", "Evaluation starter: evals/runners/run_demo_eval.py"]:
    story.append(para("- " + item))

doc = SimpleDocTemplate(str(OUT), pagesize=letter, rightMargin=0.78*inch, leftMargin=0.78*inch, topMargin=0.72*inch, bottomMargin=0.78*inch, title="GigBid R&D Report", author="Fasih Abbasi", subject="Research and development report for the GigBid demo")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(OUT)
