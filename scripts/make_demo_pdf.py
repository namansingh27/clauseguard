"""Creates sample_contracts/DEMO Acme Cloud MSA.pdf: a short, FICTIONAL SaaS
agreement written for demos. It deliberately contains risky terms so the
review shows red, amber and green findings. Not a real contract."""
import sys
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "sample_contracts" / "DEMO Acme Cloud MSA.pdf"

SECTIONS = [
    ("MASTER SUBSCRIPTION AGREEMENT", "This Master Subscription Agreement (the \"Agreement\") is entered into as of January 15, 2027 between Acme Cloud Inc., a Delaware corporation (\"Vendor\"), and Riverside Retail LLC (\"Customer\"). FICTIONAL SAMPLE CONTRACT FOR DEMONSTRATION ONLY."),
    ("1. Services", "Vendor will provide Customer with access to its cloud inventory platform (the \"Services\") as described in each Order Form. Vendor will use commercially reasonable efforts to make the Services available 99.5% of the time each calendar month."),
    ("2. Fees", "Customer shall pay the annual subscription fees set out in the Order Form within thirty (30) days of invoice. Fees are non-refundable except as expressly stated in this Agreement."),
    ("3. Term and Renewal", "3.1 The initial term of this Agreement is three (3) years from the Effective Date. 3.2 This Agreement shall automatically renew for successive one (1) year periods unless either party gives written notice of non-renewal at least ninety (90) days before the end of the then current term."),
    ("4. Termination", "4.1 Vendor may terminate this Agreement for convenience at any time upon fifteen (15) days' written notice to Customer. 4.2 Either party may terminate this Agreement if the other party materially breaches it and fails to cure the breach within thirty (30) days after written notice."),
    ("5. Customer Data and Intellectual Property", "5.1 Customer retains all right, title and interest in and to its data. 5.2 Customer hereby assigns to Vendor all right, title and interest in any feedback, suggestions, configurations and workflow templates created by Customer in the Services, including all intellectual property rights therein."),
    ("6. Audit", "Vendor shall have the right to audit Customer's use of the Services and Customer's related books and records at any time to verify compliance with this Agreement, and Customer shall bear all costs of such audit."),
    ("7. Limitation of Liability", "7.1 IN NO EVENT SHALL EITHER PARTY BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL OR CONSEQUENTIAL DAMAGES. 7.2 VENDOR'S AGGREGATE LIABILITY ARISING OUT OF OR RELATED TO THIS AGREEMENT SHALL NOT EXCEED THE FEES PAID BY CUSTOMER IN THE THREE (3) MONTHS PRECEDING THE EVENT GIVING RISE TO THE CLAIM. 7.3 The limitations in Section 7.2 shall not apply to Customer's payment obligations or to Customer's indemnification obligations, for which Customer's liability shall be unlimited."),
    ("8. Exclusivity", "During the term of this Agreement, Customer shall use the Services as its exclusive inventory management platform and shall not license or use any competing inventory management software."),
    ("9. Assignment and Change of Control", "9.1 Customer may not assign or transfer this Agreement, whether by operation of law or otherwise, without the prior written consent of Vendor. Vendor may assign this Agreement without Customer's consent. 9.2 If Customer undergoes a change of control, including a merger, acquisition or sale of all or substantially all of its assets, Vendor may terminate this Agreement immediately upon written notice."),
    ("10. Governing Law", "This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, without regard to its conflict of laws principles."),
    ("11. General", "This Agreement, together with all Order Forms, is the entire agreement between the parties and supersedes all prior agreements. Any amendment must be in writing and signed by both parties."),
]


def main():
    OUT.parent.mkdir(exist_ok=True)
    ss = getSampleStyleSheet()
    story = []
    for h, body in SECTIONS:
        story += [Paragraph(h, ss["Heading3"]), Paragraph(body, ss["BodyText"]), Spacer(1, 6)]
    SimpleDocTemplate(str(OUT), pagesize=letter, title="DEMO Acme Cloud MSA (fictional)").build(story)
    print("Wrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
