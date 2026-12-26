# SubGrant on the attenu-guard draft -02 vectors

Written by `python -m bench.score_attenu_02`. Do not edit by hand. Source and
hashes: `PROVENANCE.md`. Mapping decisions: DECISIONS D-028, D-029, D-030.

39 vectors: 21 agree, 6 by-design, 12 mapping gap, 0 real disagreement.
Agreements on the verdict only: 1 of 21 (marked "agree, other reason").

An `accept` row shows only that SubGrant raises no false finding. It does not show that
SubGrant checks the construct in the file: `aud`, `min`, `rank` and unknown constraint
types are not read, and there is no current-time check.

`iat` order is not compared (D-030). The draft has no rule on it: `par_hash` commits a
child to the exact bytes of its parent, comparing `iat` across two issuers would make the
verdict depend on both clocks, Rule 4 of Section 4.3 compares only `exp`, and step 5
checks `nbf` and `exp` of every token against the current time. SubGrant itself checks
neither `par_hash` nor the current time, and does not read `nbf`.

| vector | attenu-guard expected | SubGrant result | classification |
| --- | --- | --- | --- |
| reject_alg_not_accepted | signature_invalid | no findings | by-design |
| reject_altered_sub_and_par_hash | par_hash_mismatch | no findings | by-design |
| reject_aud_empty_array | malformed | no findings | mapping gap |
| reject_aud_null | malformed | no findings | mapping gap |
| reject_audience_mismatch | audience_mismatch | no findings | by-design |
| reject_child_adds_detail_type | malformed | input error | agree |
| reject_child_exp_exceeds_parent | expired | D4 on e3 | agree |
| reject_child_raises_del_max_depth | not_narrower | no findings | mapping gap |
| reject_cnf_without_confirmation | malformed | no findings | mapping gap |
| reject_constraint_extra_member | malformed | no findings | mapping gap |
| reject_cross_type_lifetime_for_max | not_narrower | D6 on e3 | agree |
| reject_detail_extra_member | malformed | no findings | mapping gap |
| reject_duplicate_key_type | malformed | input error | agree |
| reject_max_lifetime_widened | not_narrower | D6 on e3 | agree |
| reject_max_subtree_widened | not_narrower | D6 on e3 | agree |
| reject_missing_client_id | malformed | input error | agree |
| reject_missing_cnf | malformed | no findings | mapping gap |
| reject_mixed_case_wildcard | malformed | input error | agree |
| reject_newline_scope | malformed | input error | agree |
| reject_now_after_exp | expired | no findings | by-design |
| reject_now_equals_exp | expired | no findings | by-design |
| reject_opaque_case_folded | not_narrower | D1 on e2 | agree |
| reject_opaque_over_wildcard | not_narrower | D1 on e2 | agree |
| reject_principal_altered | principal_altered | no findings | mapping gap |
| reject_rank_order_mismatch | not_narrower | no findings | mapping gap |
| reject_rank_outside_order | malformed | no findings | mapping gap |
| reject_rank_without_order | malformed | no findings | mapping gap |
| reject_reissued_parent | par_hash_mismatch | no findings | by-design |
| reject_root_without_principal | malformed | input error | agree |
| reject_second_detail | malformed | no findings | mapping gap |
| reject_unknown_detail_type | malformed | input error | agree |
| reject_unsafe_integer | malformed | input error | agree, other reason |
| reject_wildcard_over_opaque | not_narrower | D1 on e2 | agree |
| valid_audience_array | accept | no findings | agree |
| valid_chain | accept | no findings | agree |
| valid_now_before_exp | accept | no findings | agree |
| valid_opaque_exact | accept | no findings | agree |
| valid_range_min_max | accept | no findings | agree |
| valid_unknown_constraint_identical | accept | no findings | agree |

## Notes on the rows that differ

- **reject_alg_not_accepted**: SubGrant reads payloads only and verifies no signature, algorithm or par_hash (D-009, D-017).
- **reject_altered_sub_and_par_hash**: SubGrant reads payloads only and verifies no signature, algorithm or par_hash (D-009, D-017). The altered sub in the same file is also not seen (see reject_principal_altered).
- **reject_aud_empty_array**: dgraph/1 has no audience field, so aud is not read.
- **reject_aud_null**: dgraph/1 has no audience field, so aud is not read.
- **reject_audience_mismatch**: The outcome depends on the identity of the enforcement point that receives the chain. SubGrant checks a chain on its own and takes no such input.
- **reject_child_raises_del_max_depth**: dgraph/1 allows depth_budget on the root edge only (D-002), so a del_max_depth on a child is not represented.
- **reject_cnf_without_confirmation**: dgraph/1 has no holder-key field, so cnf is not read. D8 looks at issuer evidence only.
- **reject_constraint_extra_member**: The normalizer reads scopes and constraints and ignores other members, so the shape error is not seen.
- **reject_detail_extra_member**: The normalizer reads scopes and constraints and ignores other members, so the shape error is not seen.
- **reject_missing_cnf**: dgraph/1 has no holder-key field, so cnf is not read. D8 looks at issuer evidence only.
- **reject_now_after_exp**: SubGrant takes no current time. D4 compares a child window with its parent window and never asks whether a token is live now.
- **reject_now_equals_exp**: SubGrant takes no current time. D4 compares a child window with its parent window and never asks whether a token is live now.
- **reject_principal_altered**: dgraph/1 has no field for a principal carried on every edge, so a sub that changes mid-chain is not represented.
- **reject_rank_order_mismatch**: rank constraints are not mapped to caps (D-017), so neither rank nor order is read.
- **reject_rank_outside_order**: rank constraints are not mapped to caps (D-017), so neither rank nor order is read.
- **reject_rank_without_order**: rank constraints are not mapped to caps (D-017), so neither rank nor order is read.
- **reject_reissued_parent**: SubGrant reads payloads only and verifies no signature, algorithm or par_hash (D-009, D-017). The re-issued parent has iat 10 and the child has iat 0. Until D-030 D4 reported that order. The draft has no rule on iat order: par_hash commits the child to the exact bytes of its parent, and comparing iat across two issuers would make the verdict depend on both clocks.
- **reject_second_detail**: The normalizer merges the scopes and constraints of all details into one authority, so the number of details is lost.
- **reject_unsafe_integer**: Same verdict, different reason. SubGrant has no safe-integer rule; it rejects exp = 2^53 because the value is outside the calendar range it can represent.
