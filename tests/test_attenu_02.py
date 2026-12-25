"""attenu-guard draft -02 interop corpus and the -02 mapping (DECISIONS D-028)."""

import base64
import json

import pytest

from bench import score_attenu_02
from subgrant.checks import load_policy_pack, run_checks
from subgrant.graph import load_graph
from subgrant.normalizers import NormalizeError, normalize

PACK = load_policy_pack()


def _token(depth, agent, scopes, constraints=(), **claims):
    payload = {"iss": "as", "sub": "acct:p", "client_id": agent, "iat": 0, "exp": 100,
               "jti": f"t{depth}", "del_depth": depth,
               "authorization_details": [{"type": "agent_delegation", "scopes": list(scopes),
                                          "constraints": list(constraints)}], **claims}
    seg = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"h.{seg}.s"


def _findings(*tokens):
    graph = normalize("attenu", {"tokens": list(tokens)})
    return {(f.cls, f.edge) for f in run_checks(load_graph(graph), PACK)}


def test_corpus_scores_as_recorded():
    result = score_attenu_02.score()
    assert result["problems"] == []
    assert result["total"] == 39
    assert result["counts"] == {"agree": 19, "by-design": 5, "mapping gap": 15, "real disagreement": 0}
    assert result["agree_verdict_only"] == 2


def test_recorded_results_are_current():
    result = score_attenu_02.score()
    with open(score_attenu_02.SCORE_PATH, encoding="utf-8") as fh:
        assert fh.read() == json.dumps(result, sort_keys=True, indent=2) + "\n"
    with open(score_attenu_02.RESULTS_PATH, encoding="utf-8") as fh:
        assert fh.read() == score_attenu_02.to_markdown(result)


def test_client_id_is_the_holder():
    graph = normalize("attenu", {"tokens": [_token(0, "a", ["crm.*"]), _token(1, "b", ["crm.read"])]})
    assert [(e["issuer"], e["holder"]) for e in graph["edges"]] == [("as", "a"), ("a", "b")]


@pytest.mark.parametrize("ctype", ["max_lifetime", "max_subtree"])
def test_cumulative_bounds_narrow_independently_of_max(ctype):
    root = _token(0, "a", ["crm.*"], [{"key": "k", "max": 5}, {"key": "k", ctype: 50}])
    ok = _token(1, "b", ["crm.read"], [{"key": "k", "max": 5}, {"key": "k", ctype: 50}])
    wide = _token(1, "b", ["crm.read"], [{"key": "k", "max": 5}, {"key": "k", ctype: 51}])
    dropped = _token(1, "b", ["crm.read"], [{"key": "k", "max": 5}])
    assert _findings(root, ok) == set()
    assert _findings(root, wide) == {("D6", "e2")}
    assert _findings(root, dropped) == {("D6", "e2")}


@pytest.mark.parametrize("parent,child,clean", [
    ("User.Read", "User.Read", True),
    ("openid", "openid", True),
    ("crm.*", "crm.x.*", True),
    ("drive.*", "drive.Read", False),
    ("drive.*", "drive/Read", False),  # opaque; must not collide with the translated drive/*
    ("drive.read", "drive/read", False),
    ("drive.Read", "drive.*", False),
])
def test_scope_classes(parent, child, clean):
    found = _findings(_token(0, "a", [parent]), _token(1, "b", [child]))
    assert found == (set() if clean else {("D1", "e2")})


@pytest.mark.parametrize("scope", ["*", "User.*", "crm.re*", "crm.*.read", "crm.read\n", "a b", ""])
def test_scope_outside_the_grammar_is_an_input_error(scope):
    with pytest.raises(NormalizeError):
        normalize("attenu", {"tokens": [_token(0, "a", [scope])]})
