from services.connectors.discover import discover_candidates
from services.connectors.edge import EdgeSessionConnector
from services.connectors.profile import load_profile, mapped_values
from services.ingestion.normalize import map_columns

ROOT = "config/erp_profiles"


def test_two_example_profiles_have_different_erp_vocabulary():
    mmcy = load_profile(f"{ROOT}/mmcytech.example.json")
    generic = load_profile(f"{ROOT}/generic.example.json")

    assert mmcy.ticket_id_pattern != generic.ticket_id_pattern
    assert generic.status_values == ["new", "working", "fixed", "closed"]
    assert generic.priority_values == ["p1", "p2", "p3", "p4"]
    assert generic.date_pattern == r"\d{2}/\d{2}/\d{4}"
    assert "service request" in generic.import_aliases["ticket_id"]
    assert generic.verified is False


def test_mapped_values_uses_profile_field_map():
    profile = load_profile(f"{ROOT}/generic.example.json")
    profile.field_map.assignee = "assignment_team"
    values = {
        "ticket_id": "SR-2041",
        "title": "VPN drops",
        "assignee": "network-team",
        "updated_at": "12/03/2026",
    }
    result = mapped_values(profile, values)
    assert result["source_id"] == "SR-2041"
    assert result["assignment_team"] == "network-team"
    assert "assignment_subject" not in result


def test_import_aliases_from_profile_are_applied():
    profile = load_profile(f"{ROOT}/generic.example.json")
    mapping = map_columns(["SR Number", "Summary", "Owner", "Stage"], profile.import_aliases)
    assert mapping == {
        0: "ticket_id",
        1: "title",
        2: "assignment_subject",
        3: "status",
    }


class _Handle:
    def __init__(self, values):
        self.values = values

    def inner_text(self):
        return self.values

    def count(self):
        return 1 if self.values else 0

    @property
    def first(self):
        return self


class _Locator:
    def __init__(self, values):
        self.values = values

    def count(self):
        return 1 if self.values else 0

    def nth(self, index):
        return self

    def first(self):
        return self

    def locator(self, selector):
        return _Handle(self.values.get(selector, ""))


class _Row(_Locator):
    pass


class _Page:
    def __init__(self, values, nodes):
        self.values = values
        self.nodes = nodes

    def locator(self, selector):
        return _Row(self.values)

    def evaluate(self, script):
        return self.nodes


class _FakeConnector:
    def __init__(self, profile, page):
        self.profile = profile
        self.page = page

    def _signed_in_page(self):
        return self.page


def test_discovery_uses_profile_patterns_not_hardcoded_ones():
    profile = load_profile(f"{ROOT}/generic.example.json")
    nodes = [
        {"text": "SR-2041", "id": "#ticket-code", "testid": "", "classSelector": ".code", "tag": "span"},
        {"text": "working", "id": "#state", "testid": "", "classSelector": ".state", "tag": "span"},
        {"text": "p2", "id": "#urgency", "testid": "", "classSelector": ".p", "tag": "span"},
        {"text": "12/03/2026", "id": "#date", "testid": "", "classSelector": ".d", "tag": "span"},
    ]
    draft = discover_candidates(_FakeConnector(profile, _Page({}, nodes)))
    assert draft["selectors"]["ticket_id"] == "#ticket-code"
    assert draft["selectors"]["status"] == "#state"
    assert draft["selectors"]["priority"] == "#urgency"
    assert draft["selectors"]["updated_at"] == "#date"
    assert draft["ticket_id_pattern"] == profile.ticket_id_pattern
    assert draft["verified"] is False


def test_edge_connector_applies_profile_field_map_to_rows():
    profile = load_profile(f"{ROOT}/generic.example.json")
    profile.verified = True
    profile.capabilities.read_tickets = True
    profile.field_map.assignee = "assignment_team"
    profile.selectors.ticket_row = ".row"
    profile.selectors.ticket_id = ".id"
    profile.selectors.title = ".title"
    profile.selectors.assignee = ".owner"

    values = {
        ".id": "SR-2041",
        ".title": "Mailbox missing after migration",
        ".owner": "platform-team",
    }
    connector = EdgeSessionConnector(profile, "http://127.0.0.1:9222")
    connector._signed_in_page = lambda: _Page(values, [])

    page = connector.list_tickets({})
    ticket = page.items[0]
    assert ticket.source_id == "SR-2041"
    assert ticket.assignment_team == "platform-team"
    assert ticket.assignment_subject is None
    assert ticket.ACL == ("platform-team",)
