# 2 · AI coding: code, one bug, the fix

**Code written by AI:** `../4-ai-mini-project/cleaning.py` (pandas cleaning engine) was drafted with AI and then tested by me with `pytest` (34 cases).

## The bug I found
**Where:** `merge_city_maps()` in `cleaning.py` (city standardisation).
**Symptom:** after approving the city rule, a value like `CHENNAI` stayed `CHENNAI` while `Madras` became `Chennai`.
**Buggy code (AI draft):**
```python
return {k: v for k, v in merged.items() if k != v.lower()}   # "drop identity entries to keep it tidy"
```
**Why it is wrong:** the mapping is keyed by *lower-cased* city. For `CHENNAI` the key is `chennai` and the standard is `Chennai`, so `k == v.lower()` and the entry was thrown away as "no change". But the original value is upper-case, so it needed the change.
**Fix:**
```python
return merged   # identity-by-key entries are kept: they still fix letter case
```
**How I found it:** by reading the draft and asking "what happens to a value whose key equals its standard name?"; then I reproduced it:
```
buggy : ['CHENNAI', 'Chennai', 'Chennai']
fixed : ['Chennai', 'Chennai', 'Chennai']
```
**Guard:** test `T10` (`tests/test_cleaning.py`) asserts that after mapping, the city set is exactly `{Chennai, Bengaluru}`.


