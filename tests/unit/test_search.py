from apps.api.app.auth import _DEMO_USERS
from apps.api.app.db import SessionLocal, init_db
from apps.api.app.models import Ticket
from services.retrieval.search import (
    CODE_PATTERN,
    cosine,
    score_ticket,
    search_tickets,
    sparse_vector,
    tokenize,
)


def test_tokenize_keeps_error_codes_and_drops_stopwords():
    tokens = tokenize("The VPN-4042 error after a reconnect")
    assert "vpn-4042" in tokens
    assert "the" not in tokens


def test_code_pattern_matches_supported_formats():
    assert CODE_PATTERN.match("vpn-4042")
    assert CODE_PATTERN.match("0x8004010f")
    assert not CODE_PATTERN.match("mailbox")


def test_cosine_of_identical_vectors_is_one():
    vector = sparse_vector("VPN DNS suffix routing")
    assert abs(cosine(vector, vector) - 1.0) < 1e-9


def test_error_code_raises_ranking_features():
    init_db()
    with SessionLocal() as db:
        ticket = (
            db.query(Ticket).filter(Ticket.source_ticket_id == "INC-1001").first()
        )
        features = score_ticket("VPN-4042 after wake", ticket)
        assert features["error_code_hit"] == 1.0
        assert features["verified_success_rate"] > 0
        assert features["score"] > 0


def test_same_user_history_is_ordered_before_org_wide():
    init_db()
    with SessionLocal() as db:
        cards = search_tickets(db, _DEMO_USERS["kidus"], "shared mailbox", limit=10)
    assert cards
    own_tickets = {"INC-1002", "INC-1008"}
    assert cards[0].provenance.source_ticket_id in own_tickets
