from contracts import ClosureDraft
from services.investigation.closure import HEADINGS, export_text


def test_export_contains_only_the_required_headings_in_order():
    draft = ClosureDraft(
        id="1",
        investigation_id="2",
        issue_identification_method="Matched to INC-1001 using VPN-4042.",
        problem_description="Tunnel reconnects but internal names fail to resolve.",
        solution_provided="Disabled adapter power saving; user confirmed access.",
    )
    text = export_text(draft)
    positions = [text.index(heading) for heading in HEADINGS]
    assert positions == sorted(positions)
    assert len([line for line in text.splitlines() if line in HEADINGS]) == 3
    assert "Summary" not in text
