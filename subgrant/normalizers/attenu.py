"""attenu-guard Delegation-Token-chain normalizer (Phase 2 §2.3).

Mapping table derived from the vendored attenu-guard material
(`fixtures/attenu/`, see PROVENANCE.md) — the IETF draft and interop test
vectors. attenu-guard serializes a delegation chain as a list of compact JWS
"Delegation Tokens" (DT). Input to this normalizer is a vector/bundle object::

    {"tokens": ["<header>.<payload>.<sig>", ...], "signer": {...}, "now": N, ...}

Only the token PAYLOADS are read; signatures are NOT verified (presence-only,
consistent with v1 / D8). Each decoded payload carries:
``iss, sub, iat, exp, jti, del_depth, del_max_depth? , par_hash?,
authorization_details:[{type:"agent_delegation", scopes:[...], constraints:[...]}]``.

Mapping (recorded in DECISIONS D-017):
  * One edge per token, ordered root-first by ``del_depth`` (0..n-1, linear).
  * Root authority node = ``iss`` (human/T0). Edge for del_depth 0: issuer=iss,
    holder=sub0. Edge for del_depth k>0: issuer=sub[k-1], holder=sub[k] (T2).
  * ``scopes`` -> ``resources``, translating the dotted/wildcard scope grammar to
    the dgraph pattern grammar: ``.`` -> ``/`` (so ``crm.*`` -> ``crm/*``,
    ``crm.read`` -> ``crm/read``); each result must pass ``validate_pattern``.
    This lets SubGrant's resource subsumption model scope narrowing faithfully.
  * ``actions`` and ``tools`` = [] (scopes are modeled as resources).
  * ``constraints`` of the numeric ``max`` form -> a cap ``{name:key, limit:max}``;
    other constraint kinds (rank/min/one_of/prefix) are ignored in v1.
  * root ``del_max_depth`` -> root ``depth_budget``.
  * ``exp`` -> ``expires_at`` (unix seconds; null -> unbounded). ``issued_at`` is
    the root token's ``iat`` on every edge, so D4 compares ``exp`` only: the
    Delegation Token draft has no rule on ``iat`` order (DECISIONS D-030). Every
    token must still carry a valid ``iat``.
  * ``evidence = {"kind":"signature","ref":"attenu:<jti>"}`` (DTs are JWS-signed).
  * purposes/data_classes: common-rule constants; redelegation=true.

Draft -02 additions (recorded in DECISIONS D-028). A chain is read under the -02
when the document says ``"draft": "02"`` or any token carries ``client_id``:
  * ``holder`` = ``client_id`` (the Acting Agent). Under the -02 ``sub`` is the
    Principal, the same on every token, so it no longer names the holder. ``sub``
    must still be present; it is not represented in the graph.
  * scopes are classified by the -02 grammar (literal, wildcard, opaque). Literal
    and wildcard scopes map as above. An opaque scope maps to the literal resource
    ``opaque:<scope>`` with its dots untouched, so only a byte-identical opaque
    scope covers it. A scope of none of the three classes is an input error.
For every chain (the -01 does not define these types):
  * ``max_lifetime`` / ``max_subtree`` -> caps named ``<key>#max_lifetime`` and
    ``<key>#max_subtree``, separate from the ``max`` cap on the same key.
Input errors for every chain (DECISIONS D-029), because reading on could hide a
widening: a detail whose ``type`` is not ``agent_delegation``, a second
constraint with the same key and the same cap type in one token, and a payload
object that repeats a member name.
Not represented: ``rank``/``order``, ``min``, ``one_of``, ``prefix``, unknown
constraint types, ``aud``, ``cnf``, ``par_hash``, a non-root ``del_max_depth``
and unrecognised members.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

from ..graph import load_graph
from ..patterns import PatternError, validate_pattern
from . import CONST_DATA_CLASSES, CONST_PURPOSES, NormalizeError


# -02 Section 4.1 scope grammar, tried in this order (use with ``fullmatch``).
_SEGMENT = r"[a-z][a-z0-9_-]*"
_STRUCTURED_SCOPE_RE = re.compile(rf"{_SEGMENT}(?:\.{_SEGMENT})*\.(?:{_SEGMENT}|\*)")
_OPAQUE_SCOPE_RE = re.compile(r"[\x21\x23-\x29\x2B-\x5B\x5D-\x7E]+")
_OPAQUE_PREFIX = "opaque:"  # ':' cannot occur in a literal or wildcard scope

# Numeric upper bounds: constraint type -> cap-name suffix. ``max`` keeps the
# bare key as its cap name (D-017); the cumulative -02 types get their own names.
_CAP_TYPES = {"max": "", "max_lifetime": "#max_lifetime", "max_subtree": "#max_subtree"}


def _unique_members(pairs: list[tuple[str, Any]]) -> dict:
    """``object_pairs_hook`` that refuses repeated names (json keeps the last)."""
    obj: dict[str, Any] = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError(f"repeated member name {name!r}")
        obj[name] = value
    return obj


def _b64url_json(segment: str, *, field: str) -> dict:
    pad = "=" * (-len(segment) % 4)
    try:
        raw = base64.urlsafe_b64decode(segment + pad)
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_members)
    except (ValueError, UnicodeDecodeError) as exc:
        raise NormalizeError(f"attenu: {field}: cannot decode token payload: {exc}")


def _scope_to_resource(scope: str) -> str:
    if not isinstance(scope, str) or not scope:
        raise NormalizeError(f"attenu: scope must be a non-empty string, got {scope!r}")
    res = scope.replace(".", "/")
    try:
        validate_pattern(res)
    except PatternError as exc:
        raise NormalizeError(f"attenu: scope {scope!r} -> {res!r}: {exc}")
    return res


def _scope_to_resource_02(scope: str) -> str:
    if isinstance(scope, str):
        if _STRUCTURED_SCOPE_RE.fullmatch(scope):
            return _scope_to_resource(scope)
        if _OPAQUE_SCOPE_RE.fullmatch(scope):
            return _OPAQUE_PREFIX + scope
    raise NormalizeError(f"attenu: scope {scope!r} is not a literal, wildcard or opaque scope")


def _authority_from_payload(payload: dict, *, idx: int, draft02: bool):
    details = payload.get("authorization_details", [])
    if not isinstance(details, list):
        raise NormalizeError(f"attenu: token {idx} 'authorization_details' must be an array")
    resources: list[str] = []
    seen: set[str] = set()
    caps: dict[tuple[str, str], float] = {}  # (key, constraint type) -> limit
    seen_caps: set[tuple[str, str]] = set()
    to_resource = _scope_to_resource_02 if draft02 else _scope_to_resource
    for d in details:
        if not isinstance(d, dict):
            raise NormalizeError(f"attenu: token {idx} authorization_details entry must be an object")
        if d.get("type") != "agent_delegation":
            raise NormalizeError(
                f"attenu: token {idx} authorization detail type {d.get('type')!r} is not 'agent_delegation'"
            )
        for scope in d.get("scopes", []):
            res = to_resource(scope)
            if res not in seen:
                seen.add(res)
                resources.append(res)
        for con in d.get("constraints", []):
            if not isinstance(con, dict) or not isinstance(con.get("key"), str):
                continue
            for ctype in _CAP_TYPES:
                if ctype not in con:
                    continue
                if (con["key"], ctype) in seen_caps:
                    raise NormalizeError(
                        f"attenu: token {idx} has two {ctype!r} constraints on key {con['key']!r}"
                    )
                seen_caps.add((con["key"], ctype))
                limit = con[ctype]
                if isinstance(limit, (int, float)) and not isinstance(limit, bool):
                    caps[(con["key"], ctype)] = limit
    return resources, [{"name": k + _CAP_TYPES[t], "limit": v} for (k, t), v in caps.items()]


def normalize(doc: Any) -> dict:
    if not isinstance(doc, dict) or not isinstance(doc.get("tokens"), list) or not doc["tokens"]:
        raise NormalizeError("attenu: expected {'tokens': [<compact JWS>, ...]} non-empty")

    decoded = []
    for i, tok in enumerate(doc["tokens"]):
        if not isinstance(tok, str) or tok.count(".") != 2:
            raise NormalizeError(f"attenu: token {i} must be a compact JWS 'h.p.s'")
        payload = _b64url_json(tok.split(".")[1], field=f"token {i}")
        decoded.append(payload)

    # Order root-first by del_depth; require exactly 0..n-1.
    for i, p in enumerate(decoded):
        if not isinstance(p.get("del_depth"), int) or isinstance(p.get("del_depth"), bool):
            raise NormalizeError(f"attenu: token {i} missing integer 'del_depth'")
    decoded.sort(key=lambda p: p["del_depth"])
    depths = [p["del_depth"] for p in decoded]
    if depths != list(range(len(decoded))):
        raise NormalizeError(f"attenu: del_depth sequence must be 0..n-1, got {depths}")

    draft02 = doc.get("draft") == "02" or any("client_id" in p for p in decoded)

    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    prev_holder = None
    for i, p in enumerate(decoded):
        sub = p.get("sub")
        if not isinstance(sub, str) or not sub:
            raise NormalizeError(f"attenu: token {i} missing non-empty 'sub'")
        holder = p.get("client_id") if draft02 else sub
        if not isinstance(holder, str) or not holder:
            raise NormalizeError(f"attenu: token {i} missing non-empty 'client_id' (draft -02)")
        iat = p.get("iat")
        exp = p.get("exp", None)
        if iat is None:
            raise NormalizeError(f"attenu: token {i} missing 'iat'")
        from . import unix_to_ts

        own_issued_at = unix_to_ts(iat, field=f"attenu token {i} iat")
        if i == 0:
            issued_at = own_issued_at  # carried by every edge (D-030)
        expires_at = None if exp is None else unix_to_ts(exp, field=f"attenu token {i} exp")
        resources, caps = _authority_from_payload(p, idx=i, draft02=draft02)

        if i == 0:
            iss = p.get("iss")
            if not isinstance(iss, str) or not iss:
                raise NormalizeError("attenu: root token missing non-empty 'iss'")
            issuer = iss
            nodes[iss] = {"id": iss, "kind": "human", "trust_tier": "T0"}
            depth_budget = p.get("del_max_depth")
            if depth_budget is not None and (not isinstance(depth_budget, int) or isinstance(depth_budget, bool) or depth_budget < 1):
                raise NormalizeError("attenu: root 'del_max_depth' must be a positive integer")
        else:
            issuer = prev_holder
            depth_budget = None
        if holder not in nodes:
            nodes[holder] = {"id": holder, "kind": "agent", "trust_tier": "T2"}

        caveats = {
            "issued_at": issued_at,
            "expires_at": expires_at,
            "redelegation": True,
            "caps": caps,
            "purposes": list(CONST_PURPOSES),
        }
        if i == 0 and depth_budget is not None:
            caveats["depth_budget"] = depth_budget

        jti = p.get("jti", f"dt{i}")
        edges.append({
            "id": f"e{i + 1}",
            "parent_edge": None if i == 0 else f"e{i}",
            "issuer": issuer,
            "holder": holder,
            "authority": {
                "tools": [],
                "actions": [],
                "resources": resources,
                "data_classes": list(CONST_DATA_CLASSES),
            },
            "caveats": caveats,
            "evidence": {"kind": "signature", "ref": f"attenu:{jti}"},
        })
        prev_holder = holder

    out = {"schema": "dgraph/1", "nodes": list(nodes.values()), "edges": edges}
    load_graph(out)
    return out
