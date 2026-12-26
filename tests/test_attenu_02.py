"""attenu-guard draft -02 interop corpus and the attenu mapping (DECISIONS D-028 to D-030)."""

import base64
import json

import pytest

from bench import score_attenu_02
from subgrant.checks import load_policy_pack, run_checks
from subgrant.graph import load_graph
from subgrant.normalizers import NormalizeError, normalize

PACK = load_policy_pack()


def _token(depth, agent, scopes, constraints=(), dtype="agent_delegation", **claims):
    payload = {"iss": "as", "sub": "acct:p", "client_id": agent, "iat": 0, "exp": 100,
               "jti": f"t{depth}", "del_depth": depth,
               "authorization_details": [{"type": dtype, "scopes": list(scopes),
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
    assert result["counts"] == {"agree": 21, "by-design": 6, "mapping gap": 12, "real disagreement": 0}
    assert result["agree_verdict_only"] == 1


def test_recorded_results_are_current():
    result = score_attenu_02.score()
    with open(score_attenu_02.SCORE_PATH, encoding="utf-8") as fh:
        assert fh.read() == json.dumps(result, sort_keys=True, indent=2) + "\n"
    with open(score_attenu_02.RESULTS_PATH, encoding="utf-8") as fh:
        assert fh.read() == score_attenu_02.to_markdown(result)


def _draft01(*tokens):
    """The same tokens as a -01 chain: no client_id, the holder is ``sub``."""
    out = []
    for i, tok in enumerate(tokens):
        seg = tok.split(".")[1]
        payload = json.loads(base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4)))
        payload["sub"] = payload.pop("client_id")
        seg = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
        out.append(f"h.{seg}.s")
    return out


@pytest.mark.parametrize("as_draft", [lambda *t: list(t), _draft01], ids=["02", "01"])
def test_iat_order_is_not_flagged_for_delegation_tokens(as_draft):
    # D-030: the child's iat is earlier than its parent's; only exp is compared.
    root = _token(0, "a", ["crm.*"], iat=10)
    assert _findings(*as_draft(root, _token(1, "b", ["crm.read"], iat=0))) == set()
    late = _token(1, "b", ["crm.read"], iat=0, exp=101)
    assert _findings(*as_draft(root, late)) == {("D4", "e2")}


def test_same_iat_order_is_still_flagged_in_other_formats():
    def link(iss, aud, nbf, prf):
        return {"iss": iss, "aud": aud, "nbf": nbf, "exp": 100, "prf": prf,
                "att": [{"with": "crm/*", "can": "crm.read"}]}

    ucan = {"chain": [link("as", "a", 10, []), link("a", "b", 0, [0])]}
    graph = normalize("ucan", ucan)
    assert {(f.cls, f.edge) for f in run_checks(load_graph(graph), PACK)} == {("D4", "e2")}

    # dgraph/1 directly: a Delegation Token graph with the child's issued_at put back.
    graph = normalize("attenu", {"tokens": [_token(0, "a", ["crm.*"], iat=10),
                                            _token(1, "b", ["crm.read"], iat=0)]})
    assert run_checks(load_graph(graph), PACK) == []
    graph["edges"][1]["caveats"]["issued_at"] = "1970-01-01T00:00:00Z"
    assert {(f.cls, f.edge) for f in run_checks(load_graph(graph), PACK)} == {("D4", "e2")}


@pytest.mark.parametrize("iat", [None, "0", True])
def test_child_iat_must_still_be_valid(iat):
    with pytest.raises(NormalizeError, match="iat"):
        normalize("attenu", {"tokens": [_token(0, "a", ["crm.*"]), _token(1, "b", ["crm.read"], iat=iat)]})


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


@pytest.mark.parametrize("ctype", ["max", "max_lifetime", "max_subtree"])
@pytest.mark.parametrize("first,second", [(1000, 50), (50, 1000), (50, 50), ("lots", 50)])
def test_duplicate_cap_is_an_input_error(ctype, first, second):
    # Keeping either value could hide a widened one, whichever order they come in.
    root = _token(0, "a", ["crm.*"], [{"key": "k", ctype: 100}])
    child = _token(1, "b", ["crm.read"], [{"key": "k", ctype: first}, {"key": "k", ctype: second}])
    with pytest.raises(NormalizeError, match="two"):
        normalize("attenu", {"tokens": [root, child]})


def test_duplicate_cap_across_details_is_an_input_error():
    detail = {"type": "agent_delegation", "scopes": ["crm.read"]}
    token = _token(0, "a", [], authorization_details=[
        {**detail, "constraints": [{"key": "k", "max": 1000}]},
        {**detail, "constraints": [{"key": "k", "max": 50}]}])
    with pytest.raises(NormalizeError, match="two"):
        normalize("attenu", {"tokens": [token]})


@pytest.mark.parametrize("dtype", ["acme_site_policy", "", None, "Agent_Delegation"])
@pytest.mark.parametrize("depth", [0, 1])
def test_unknown_detail_type_is_an_input_error(dtype, depth):
    tokens = [_token(0, "a", ["crm.*"]), _token(1, "b", ["crm.read"])]
    tokens[depth] = _token(depth, "a", ["crm.read"], dtype=dtype)
    with pytest.raises(NormalizeError, match="detail type"):
        normalize("attenu", {"tokens": tokens})


@pytest.mark.parametrize("dtype,constraints,message", [
    ("agent_delegation", [{"key": "k", "max": 1000}, {"key": "k", "max": 50}], "two"),
    ("acme_site_policy", [], "detail type"),
])
def test_both_rules_apply_to_draft_01_chains(dtype, constraints, message):
    # No client_id and no "draft": this chain is read under the -01.
    payload = {"iss": "as", "sub": "agent", "iat": 0, "exp": 100, "jti": "t0", "del_depth": 0,
               "authorization_details": [{"type": dtype, "scopes": ["crm.read"],
                                          "constraints": constraints}]}
    seg = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    with pytest.raises(NormalizeError, match=message):
        normalize("attenu", {"tokens": [f"h.{seg}.s"]})


@pytest.mark.parametrize("old,new", [
    ('"max": 50', '"max": 1000, "max": 50'),
    ('"max": 50', '"max": 50, "max": 50'),
    ('"max": 50', '"max": 1000, "\\u006dax": 50'),  # same name, written with an escape
    ('"scopes": ["crm.read"]', '"scopes": ["crm.*"], "scopes": ["crm.read"]'),
    ('"exp": 100', '"exp": 9999, "exp": 100'),
])
def test_repeated_member_name_is_an_input_error(old, new):
    text = ('{"iss": "as", "sub": "p", "client_id": "a", "iat": 0, "exp": 100, "jti": "t0", '
            '"del_depth": 0, "authorization_details": [{"type": "agent_delegation", '
            '"scopes": ["crm.read"], "constraints": [{"key": "k", "max": 50}]}]}')

    def chain(payload):
        return {"tokens": ["h." + base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=") + ".s"]}

    normalize("attenu", chain(text))  # the unmodified payload loads
    assert text.count(old) == 1
    with pytest.raises(NormalizeError, match="repeated member name"):
        normalize("attenu", chain(text.replace(old, new)))
