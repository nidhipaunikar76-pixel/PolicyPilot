"""Generate the PolicyPilot sample company-policy corpus."""

from __future__ import annotations

import json
import re
from pathlib import Path


POLICIES = [
    {
        "doc_id": "POL-HR-001",
        "title": "Paid Time Off",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "employee",
        "department": "People",
        "sections": [
            ("Annual allowance", "Full-time employees receive 20 days of paid time off per calendar year, prorated in their first year. Part-time allowances are prorated to scheduled hours. Company holidays are separate from this balance."),
            ("Requesting time", "Submit requests in the HR portal at least 10 business days before an absence of three or more consecutive workdays. Managers should respond within five business days. Short-notice requests are considered where coverage permits."),
            ("Carryover and separation", "Up to five unused days may carry into the next calendar year and must be used by March 31. Payout at separation, where required, follows applicable local law and the employee's work location."),
        ],
    },
    {
        "doc_id": "POL-WRK-001",
        "title": "Remote and Hybrid Work",
        "version": "2.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "employee",
        "department": "People",
        "sections": [
            ("Work location", "Employees may work remotely from an approved home address or attend their assigned office according to their team schedule. Work from another country requires written approval from People Operations and Tax before travel."),
            ("Availability", "Employees must be reachable during their team's published collaboration hours, attend required meetings, and keep their calendar current. Flexible start and end times should be agreed with the manager."),
            ("Workspace and expenses", "Employees are responsible for a private, ergonomic workspace and a reliable internet connection. Standard equipment is supplied under the equipment policy; personal utility costs are not reimbursed unless local law requires it."),
        ],
    },
    {
        "doc_id": "POL-IT-001",
        "title": "Company Device and Account Use",
        "version": "1.2",
        "status": "approved",
        "effective_date": "2026-02-01",
        "supersedes": None,
        "owner": "IT Security",
        "access_level": "employee",
        "department": "Information Technology",
        "sections": [
            ("Care and access", "Use company-managed devices and accounts for company work. Enable multifactor authentication, lock screens when unattended, and do not share passwords or authentication codes."),
            ("Software and data", "Install software only from the company catalog or with IT approval. Store work files in approved company services; do not copy confidential files to personal storage or removable media."),
            ("Loss and return", "Report a lost device or suspected account compromise to the service desk immediately. Return company equipment on request or at separation; IT will remove company data using approved procedures."),
        ],
    },
    {
        "doc_id": "POL-EXP-001",
        "title": "Expense Submission and Reimbursement",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Eligible expenses", "Submit necessary, reasonable business expenses with an itemized receipt and a business purpose. Personal purchases, fines, and expenses for a companion are not reimbursable."),
            ("Submission deadlines", "File expenses in the finance portal within 30 days of the transaction. If a receipt is unavailable, provide the date, amount, vendor, business purpose, and reason for the missing receipt."),
            ("Review and payment", "A manager approves business purpose and budget; Finance checks policy compliance. Approved claims are normally paid in the next two payroll cycles. Employees must not approve their own expenses."),
        ],
    },
    {
        "doc_id": "POL-BEN-001",
        "title": "Health and Welfare Benefits Enrollment",
        "version": "1.1",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "Benefits Team",
        "access_level": "employee",
        "department": "People",
        "sections": [
            ("Eligibility and enrollment", "Benefits eligibility begins on the date shown in the employee's offer documents. Enroll or waive coverage in the benefits portal within 30 days of eligibility or a qualifying life event."),
            ("Changes and dependents", "Report marriage, birth, adoption, or loss of other coverage within 30 days. Provide requested dependent verification by the stated deadline; coverage may be delayed until documentation is complete."),
            ("Plan information", "Current plan summaries, rates, and carrier contacts are available in the benefits portal. Plan documents and applicable law govern coverage; contact the Benefits Team for help with enrollment questions."),
        ],
    },
    {
        "doc_id": "POL-LEAVE-001",
        "title": "Parental and Family Leave",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "employee",
        "department": "People",
        "sections": [
            ("Planning leave", "Employees expecting a child or planning an eligible placement should contact People Operations as early as practical, normally at least 30 days before leave when foreseeable. People Operations will explain available company and statutory leave."),
            ("Pay and benefits", "Company-paid parental leave is up to 12 weeks for an eligible primary caregiver and up to four weeks for an eligible supporting caregiver. Any greater statutory entitlement applies, and benefits continuation is handled under the governing plan."),
            ("Return to work", "Employees should confirm an expected return date with People Operations at least two weeks beforehand. Requests for a phased return or workplace adjustment will be reviewed individually and in accordance with applicable law."),
        ],
    },
    {
        "doc_id": "POL-SAFE-001",
        "title": "Workplace Health and Safety",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "Workplace Operations",
        "access_level": "employee",
        "department": "Operations",
        "sections": [
            ("Safe work practices", "Follow posted safety instructions, use required protective equipment, and keep exits and accessible routes clear. Do not bypass guards or use equipment without required training."),
            ("Incident reporting", "Report injuries, near misses, hazards, or unsafe conditions promptly to a manager or Workplace Operations. For an emergency, contact local emergency services first and then notify the company when safe."),
            ("Emergency readiness", "Know the evacuation route and assembly point for each worksite. Participate in drills, follow instructions from designated responders, and do not re-enter a site until it has been cleared."),
        ],
    },
    {
        "doc_id": "POL-ETH-001",
        "title": "Ethics, Conflicts of Interest, and Gifts",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "Legal and Compliance",
        "access_level": "employee",
        "department": "Legal",
        "sections": [
            ("Conflicts", "Disclose outside work, financial interests, or personal relationships that could influence—or appear to influence—a company decision to Legal and Compliance before participating in the decision."),
            ("Gifts and hospitality", "Do not offer or accept cash or cash equivalents. Modest business meals or gifts may be accepted only when lawful, infrequent, transparent, and not intended to influence a decision; seek pre-approval for anything valued above $100."),
            ("Raising concerns", "Report suspected fraud, bribery, discrimination, or other policy violations through a manager, Legal and Compliance, or the confidential reporting channel. Retaliation against a good-faith reporter is prohibited."),
        ],
    },
    {
        "doc_id": "POL-INFO-001",
        "title": "Information Classification and Handling",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "IT Security",
        "access_level": "employee",
        "department": "Information Technology",
        "sections": [
            ("Classification", "Treat information as Public, Internal, Confidential, or Restricted according to its labels and the information-classification standard. When unsure, use the more protective classification and ask the data owner."),
            ("Sharing and retention", "Share Confidential or Restricted information only with authorized recipients using approved, access-controlled services. Retain records only for the approved business or legal retention period."),
            ("Suspected exposure", "Immediately report misdirected email, lost records, unusual access, or suspected disclosure to IT Security. Do not attempt to conceal, investigate independently, or delete evidence of the event."),
        ],
    },
    {
        "doc_id": "POL-LRN-001",
        "title": "Learning and Professional Development",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "employee",
        "department": "People",
        "sections": [
            ("Annual allowance", "Full-time employees may request up to $1,200 per calendar year for job-related courses, certifications, books, or conferences. Part-time allowances are prorated; unused funds do not roll over."),
            ("Approval and reimbursement", "Obtain manager approval before enrolling or making a purchase. Submit proof of completion and itemized receipts within 30 days after the activity; Finance reimburses eligible approved costs through payroll."),
            ("Development time", "Managers and employees should discuss development goals during regular check-ins. Training time must be scheduled with the team and does not replace required compliance training."),
        ],
    },
    {
        "doc_id": "POL-TRV-MEAL",
        "title": "Business Travel Meal Limits",
        "version": "2025.1",
        "status": "archived",
        "effective_date": "2025-01-01",
        "supersedes": None,
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Daily limit", "For approved domestic business travel, employees may claim up to $50 per travel day for meals, including tax and tip. Alcohol is not reimbursable."),
            ("Receipts and claims", "Attach itemized receipts for individual meal purchases and identify the business travel dates. Shared meals must list attendees and the business purpose."),
            ("Exceptions", "A manager may request an exception in advance for a documented client event or location with unusually high costs. Finance must approve the exception before reimbursement."),
        ],
    },
    {
        "doc_id": "POL-TRV-MEAL",
        "title": "Business Travel Meal Limits",
        "version": "2026.1",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": "POL-TRV-MEAL:2025.1",
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Daily limit", "For approved domestic business travel, employees may claim up to $75 per travel day for meals, including tax and tip. Alcohol is not reimbursable."),
            ("Receipts and claims", "Attach itemized receipts for individual meal purchases and identify the business travel dates. Shared meals must list attendees and the business purpose."),
            ("Exceptions", "A manager may request an exception in advance for a documented client event or location with unusually high costs. Finance must approve the exception before reimbursement."),
        ],
    },
    {
        "doc_id": "POL-TRV-HOTEL",
        "title": "Business Travel Lodging",
        "version": "2025.1",
        "status": "archived",
        "effective_date": "2025-01-01",
        "supersedes": None,
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Nightly allowance", "Standard domestic lodging is limited to $220 per night before taxes. Book the lowest practical rate at a business-appropriate property."),
            ("Booking and documentation", "Use the company travel portal where available and retain the folio showing nightly rate, taxes, and dates. Personal upgrades and entertainment are not reimbursable."),
            ("Exceptions", "If a conference block or local market rate exceeds the limit, obtain manager and Finance approval before booking. Explain the business need in the expense claim."),
        ],
    },
    {
        "doc_id": "POL-TRV-HOTEL",
        "title": "Business Travel Lodging",
        "version": "2026.1",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": "POL-TRV-HOTEL:2025.1",
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Nightly allowance", "Standard domestic lodging is limited to $275 per night before taxes. Book the lowest practical rate at a business-appropriate property."),
            ("Booking and documentation", "Use the company travel portal where available and retain the folio showing nightly rate, taxes, and dates. Personal upgrades and entertainment are not reimbursable."),
            ("Exceptions", "If a conference block or local market rate exceeds the limit, obtain manager and Finance approval before booking. Explain the business need in the expense claim."),
        ],
    },
    {
        "doc_id": "POL-TRV-MILE",
        "title": "Business Mileage Reimbursement",
        "version": "2025.1",
        "status": "archived",
        "effective_date": "2025-01-01",
        "supersedes": None,
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Rate and eligibility", "Approved business use of a personal vehicle is reimbursed at $0.65 per mile. Ordinary commuting between home and the assigned worksite is not business mileage."),
            ("Mileage records", "Record the date, starting point, destination, business purpose, and miles for each trip in the expense portal. Combine related stops into one clearly documented itinerary."),
            ("Safety and alternatives", "Employees must maintain a valid license and required vehicle insurance. Use a company vehicle or other practical transportation when directed by the manager."),
        ],
    },
    {
        "doc_id": "POL-TRV-MILE",
        "title": "Business Mileage Reimbursement",
        "version": "2026.1",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": "POL-TRV-MILE:2025.1",
        "owner": "Finance Operations",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Rate and eligibility", "Approved business use of a personal vehicle is reimbursed at $0.70 per mile. Ordinary commuting between home and the assigned worksite is not business mileage."),
            ("Mileage records", "Record the date, starting point, destination, business purpose, and miles for each trip in the expense portal. Combine related stops into one clearly documented itinerary."),
            ("Safety and alternatives", "Employees must maintain a valid license and required vehicle insurance. Use a company vehicle or other practical transportation when directed by the manager."),
        ],
    },
    {
        "doc_id": "POL-PROC-001",
        "title": "Purchase Approval and Procurement",
        "version": "2025.1",
        "status": "archived",
        "effective_date": "2025-01-01",
        "supersedes": None,
        "owner": "Procurement",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Approval threshold", "A department manager may approve a one-time purchase up to $2,500 within an approved budget. Purchases above this amount require Finance approval before commitment."),
            ("Supplier selection", "Use an approved supplier when available and document the business need. Do not split a purchase to avoid an approval threshold."),
            ("Purchase records", "Create a purchase request before placing an order and attach the quote, business purpose, cost center, and required approvals. Contracts must be reviewed by Legal."),
        ],
    },
    {
        "doc_id": "POL-PROC-001",
        "title": "Purchase Approval and Procurement",
        "version": "2026.1",
        "status": "approved",
        "effective_date": "2026-01-01",
        "supersedes": "POL-PROC-001:2025.1",
        "owner": "Procurement",
        "access_level": "employee",
        "department": "Finance",
        "sections": [
            ("Approval threshold", "A department manager may approve a one-time purchase up to $5,000 within an approved budget. Purchases above this amount require Finance approval before commitment."),
            ("Supplier selection", "Use an approved supplier when available and document the business need. Do not split a purchase to avoid an approval threshold."),
            ("Purchase records", "Create a purchase request before placing an order and attach the quote, business purpose, cost center, and required approvals. Contracts must be reviewed by Legal."),
        ],
    },
    {
        "doc_id": "POL-MGR-PIP",
        "title": "Performance Improvement Plans",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-15",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "manager",
        "department": "People",
        "sections": [
            ("When to use a plan", "Use a performance improvement plan when expectations remain unmet after clear feedback and coaching, unless immediate escalation is warranted. Consult People Operations before communicating a formal plan."),
            ("Plan requirements", "Document specific role expectations, observable gaps, support offered, measurable milestones, check-in dates, and a review period normally between 30 and 90 days. Avoid subjective or unrelated criteria."),
            ("Monitoring and outcome", "Meet at the stated cadence and record progress factually. At the end of the period, consult People Operations before deciding to close the plan, extend it, or consider further action."),
        ],
    },
    {
        "doc_id": "POL-MGR-BONUS",
        "title": "Annual Bonus Allocation",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-15",
        "supersedes": None,
        "owner": "Total Rewards",
        "access_level": "manager",
        "department": "People",
        "sections": [
            ("Eligibility and pool", "Bonus eligibility and target opportunities are governed by the approved plan documents. Managers may allocate only within their authorized team pool and must not promise an award before final approval."),
            ("Recommendation principles", "Base recommendations on documented outcomes, role expectations, and the published calibration guidance. Apply criteria consistently and do not use protected characteristics or personal relationships."),
            ("Review and confidentiality", "Submit recommendations by the communicated deadline for calibration by People and Finance. Treat draft allocations as confidential and share an individual outcome only after final approval."),
        ],
    },
    {
        "doc_id": "POL-MGR-TERM",
        "title": "Employee Separation Checklist for Managers",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-15",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "manager",
        "department": "People",
        "sections": [
            ("Before a decision", "Consult People Operations and Legal before communicating an involuntary separation. Confirm documentation, approval authority, applicable notice requirements, and a consistent decision rationale."),
            ("Separation meeting", "Coordinate the meeting with People Operations, communicate the approved information respectfully, and avoid making promises about benefits or legal rights. Provide written materials prepared by People Operations."),
            ("Access and property", "Arrange timely return of company property and coordinate access changes with IT on the authorized schedule. Preserve business records and route final pay and benefits questions to the appropriate teams."),
        ],
    },
    {
        "doc_id": "POL-MGR-HIRE",
        "title": "Structured Interviewing and Selection",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-01-15",
        "supersedes": None,
        "owner": "Talent Acquisition",
        "access_level": "manager",
        "department": "People",
        "sections": [
            ("Role preparation", "Obtain an approved requisition and define job-related competencies before interviewing. Use the same core questions and rating rubric for candidates applying to the same role."),
            ("Interview conduct", "Ask only questions related to the role and lawful work requirements. Do not ask about protected characteristics, family plans, health history, or other non-job-related personal matters."),
            ("Evaluation and decision", "Record evidence-based notes promptly and submit individual ratings before group discussion. Consult Talent Acquisition before extending an offer or communicating a rejection."),
        ],
    },
    {
        "doc_id": "POL-HR-EXEC-SEV",
        "title": "Executive Separation and Severance Framework",
        "version": "draft-0.3",
        "status": "draft",
        "effective_date": "2026-07-01",
        "supersedes": None,
        "owner": "Chief People Officer",
        "access_level": "hr_confidential",
        "department": "People",
        "sections": [
            ("Draft status and scope", "This working framework is for authorized People, Legal, and Finance review only. It is not an approved benefit, offer, or commitment and must not be shared with employees or candidates."),
            ("Review principles", "Any proposed separation terms require individualized legal review, documented approval by the authorized executive committee, and consistency with governing agreements and applicable law."),
            ("Records and disclosure", "Store drafts in the restricted People workspace with access logging. Do not enter individual names, compensation amounts, or case facts in this general framework; retain case-specific records separately."),
        ],
    },
    {
        "doc_id": "POL-HR-REORG",
        "title": "Workforce Restructuring Review Protocol",
        "version": "draft-0.2",
        "status": "draft",
        "effective_date": "2026-08-01",
        "supersedes": None,
        "owner": "People Operations",
        "access_level": "hr_confidential",
        "department": "People",
        "sections": [
            ("Restricted planning", "This draft is limited to named People, Legal, and Finance reviewers. It describes a process only; it does not confirm that a restructuring is planned or approved."),
            ("Impact assessment", "For any formally authorized review, assess role requirements, business continuity, applicable consultation duties, and consistent selection criteria with Legal before evaluating individual impacts."),
            ("Communications and safeguards", "Do not speculate or communicate unapproved decisions. If a plan is authorized, People Operations coordinates accurate, accessible communications and support resources; restrict working files to approved reviewers."),
        ],
    },
    {
        "doc_id": "POL-HR-INVEST",
        "title": "Sensitive Employee Investigation Handling",
        "version": "1.0",
        "status": "approved",
        "effective_date": "2026-02-01",
        "supersedes": None,
        "owner": "Employee Relations",
        "access_level": "hr_confidential",
        "department": "People",
        "sections": [
            ("Intake and assignment", "Employee Relations records concerns in the restricted case system, assesses urgency and conflicts, and assigns an impartial investigator. Immediate safety concerns must be escalated promptly."),
            ("Evidence and interviews", "Collect only relevant records, preserve originals, and document interview notes factually. Limit access to personnel with a legitimate case need and follow applicable privacy and labor requirements."),
            ("Findings and closure", "Separate substantiated facts from allegations and conclusions. Employee Relations consults Legal as appropriate, documents the outcome and approved actions, and retains the file under the restricted records schedule."),
        ],
    },
]


def yaml_scalar(value: str | None) -> str:
    """Return a safely quoted YAML scalar."""
    return "null" if value is None else json.dumps(value, ensure_ascii=False)


def render_policy(policy: dict[str, object]) -> str:
    sections = policy["sections"]
    if not isinstance(sections, list) or not 3 <= len(sections) <= 5:
        raise ValueError(f"{policy['doc_id']} must have 3 to 5 sections")

    fields = (
        "doc_id",
        "title",
        "version",
        "status",
        "effective_date",
        "supersedes",
        "owner",
        "access_level",
        "department",
    )
    frontmatter = "\n".join(
        f"{field}: {yaml_scalar(policy[field])}" for field in fields
    )
    body = "\n\n".join(f"## {heading}\n\n{text}" for heading, text in sections)
    return f"---\n{frontmatter}\n---\n\n# {policy['title']}\n\n{body}\n"


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    for directory in ("src", "data/corpus", "data/eval", "docs"):
        (project_root / directory).mkdir(parents=True, exist_ok=True)

    document_versions = [
        (str(policy["doc_id"]), str(policy["version"])) for policy in POLICIES
    ]
    if len(document_versions) != len(set(document_versions)):
        raise ValueError("Policy doc_id and version combinations must be unique")

    policies_by_id: dict[str, list[dict[str, object]]] = {}
    for policy in POLICIES:
        policies_by_id.setdefault(str(policy["doc_id"]), []).append(policy)
    versioned_pairs = [
        versions for versions in policies_by_id.values() if len(versions) == 2
    ]
    single_version_employee_policies = sum(
        len(policies_by_id[str(policy["doc_id"])]) == 1
        and policy["access_level"] == "employee"
        and policy["status"] == "approved"
        for policy in POLICIES
    )
    if (
        len(POLICIES) != 25
        or single_version_employee_policies != 10
        or len(versioned_pairs) != 4
        or sum(policy["access_level"] == "manager" for policy in POLICIES) != 4
        or sum(
            policy["access_level"] == "hr_confidential" for policy in POLICIES
        )
        != 3
    ):
        raise ValueError("Policy catalog does not match the requested 25-document mix")
    for pair in versioned_pairs:
        if {policy["status"] for policy in pair} != {"archived", "approved"}:
            raise ValueError("Each versioned pair must contain archived and approved versions")

    corpus_dir = project_root / "data" / "corpus"
    for policy in POLICIES:
        doc_id = str(policy["doc_id"])
        version = str(policy["version"])
        filename = re.sub(r"[^a-z0-9]+", "-", f"{doc_id}-{version}".lower()).strip("-")
        destination = corpus_dir / f"{filename}.md"
        content = render_policy(policy)
        if not destination.exists() or destination.read_text(encoding="utf-8") != content:
            destination.write_text(content, encoding="utf-8", newline="\n")

    print(f"Generated {len(POLICIES)} policy documents in {corpus_dir}")


if __name__ == "__main__":
    main()
