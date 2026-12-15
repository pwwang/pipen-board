# Implicit invariants — `pipen-board`

Scope: `pipen-board` data manager argument-spec and additional-config loading. The additional-config disk caches are flagged for the optimization/caching review.

Status legend: **proven** = step-by-step argument from cited lines (plus tests where noted); **argued-only** = argued from cited lines and/or a bounded hypothesis search, not a proof; **counterexample found** = minimized failing case saved as an `xfail` test in `tests/test_invariants.py`; **unverified** = not established.

| ID | Invariant | Location | Status | Opt-relevant | Evidence |
|----|-----------|----------|--------|--------------|----------|
| INV-1 | Remote additional-config files are cached by URL only and invalidated when the remote content changes | `pipen_board/data_manager.py:259-305` | argued-only | YES — cache is keyed by `sha256(url)` only (296-297), file reused whenever it exists (298), with no ETag/mtime/content validation or expiry | Argument: `cache_key = sha256(url.encode('utf-8')).hexdigest()` and `additional = cache_dir / f'{cache_key}-{parsed.path[-1]}'` (296-297); `if not await additional.a_exists(): urlretrieve(...)` (298-301). Once downloaded, a changed URL body is never refetched; a partial/failed download left at that path is also accepted. Flagged for caching review; not reproduced offline. |
| INV-2 | Rendered additional-config cache paths distinguish different template kwargs/content | `pipen_board/data_manager.py:306-313` | argued-only | YES — rendered path is derived only from slugified absolute template path (311), so two different kwargs sets map to the same file | Argument: `additional = cache_dir.joinpath(f'{slugify(str(await additional.a_resolve()))}.rendered{additional.suffix}')` (310-311) independent of `kwargs` and template contents; callers with different kwargs overwrite each other's rendered file. Flagged; argued-only. |
| INV-3 | A hidden process produces an argspec with only metadata fields (no `value` map) and is skipped from config generation | `pipen_board/data_manager.py:180-208` | argued-only | No | Argument: early return at 206-208 after building `{'is_start','order','desc','value':{}}` plus `'hidden': True`. No test authored (needs a pipeline plus board context); argued from code. |
| INV-4 | `_proc_to_argspec` shares `PIPELINE_OPTIONS` sub-dicts and mutates them in place via `_get_default`; specs derived for two processes must not corrupt each other | `pipen_board/data_manager.py:223-245, 348` | argued-only | YES — shallow `PIPELINE_OPTIONS.copy()` (348) and direct assignment of option dicts (223-245); mutations by `_get_default` can leak across calls | Argument: `data[SECTION_PIPELINE_OPTIONS] = PIPELINE_OPTIONS.copy()` (348) copies only the top level; each `argspec['value'][key] = PIPELINE_OPTIONS[key]` (223-245) aliases the nested mapping and `_get_default(...)` mutates the argspec/defaults. Flagged for caching/optimization review. |

## Details
### INV-1
- Invariant: Remote additional-config files are cached by URL only and invalidated when the remote content changes
- Location: `pipen_board/data_manager.py:259-305`
- Status: **argued-only**
- Optimization relevance: YES — cache is keyed by `sha256(url)` only (296-297), file reused whenever it exists (298), with no ETag/mtime/content validation or expiry
- Evidence: Argument: `cache_key = sha256(url.encode('utf-8')).hexdigest()` and `additional = cache_dir / f'{cache_key}-{parsed.path[-1]}'` (296-297); `if not await additional.a_exists(): urlretrieve(...)` (298-301). Once downloaded, a changed URL body is never refetched; a partial/failed download left at that path is also accepted. Flagged for caching review; not reproduced offline.

### INV-2
- Invariant: Rendered additional-config cache paths distinguish different template kwargs/content
- Location: `pipen_board/data_manager.py:306-313`
- Status: **argued-only**
- Optimization relevance: YES — rendered path is derived only from slugified absolute template path (311), so two different kwargs sets map to the same file
- Evidence: Argument: `additional = cache_dir.joinpath(f'{slugify(str(await additional.a_resolve()))}.rendered{additional.suffix}')` (310-311) independent of `kwargs` and template contents; callers with different kwargs overwrite each other's rendered file. Flagged; argued-only.

### INV-3
- Invariant: A hidden process produces an argspec with only metadata fields (no `value` map) and is skipped from config generation
- Location: `pipen_board/data_manager.py:180-208`
- Status: **argued-only**
- Optimization relevance: No
- Evidence: Argument: early return at 206-208 after building `{'is_start','order','desc','value':{}}` plus `'hidden': True`. No test authored (needs a pipeline plus board context); argued from code.

### INV-4
- Invariant: `_proc_to_argspec` shares `PIPELINE_OPTIONS` sub-dicts and mutates them in place via `_get_default`; specs derived for two processes must not corrupt each other
- Location: `pipen_board/data_manager.py:223-245, 348`
- Status: **argued-only**
- Optimization relevance: YES — shallow `PIPELINE_OPTIONS.copy()` (348) and direct assignment of option dicts (223-245); mutations by `_get_default` can leak across calls
- Evidence: Argument: `data[SECTION_PIPELINE_OPTIONS] = PIPELINE_OPTIONS.copy()` (348) copies only the top level; each `argspec['value'][key] = PIPELINE_OPTIONS[key]` (223-245) aliases the nested mapping and `_get_default(...)` mutates the argspec/defaults. Flagged for caching/optimization review.
