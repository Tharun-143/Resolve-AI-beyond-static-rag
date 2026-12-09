# Decisions and open constraints

## Adopted for the first coding stage

- Keep CPSC product safety and FCC telecommunications as separate lanes.
- Use official source URLs only for empirical data.
- Store raw HTTP bytes with a hash and retrieval metadata; never replace a prior snapshot.
- Sample only non-location, non-phone FCC fields for the first narrative audit.
- Use standard-library code for the initial audit so acquisition has no package dependency.
- The user confirmed **smartphones only** on 26 October 2026. Accessories and unrelated mentions are excluded; a sparse eligible set will be reported as a feasibility limit instead of silently broadening scope.
- The 1,065-row candidate index is a screening pool, with null human labels and no released narratives. Provisional text groups cannot be treated as independently verified incident families.
- The chronological split code requires full final review, a frozen taxonomy, and explicit dates. Cutoffs remain unset until eligible class/year support is known.

## Open

- CPSC smartphone-specific feasibility, label semantics, and publication-time fields.
- Annotator availability, hardware, model and generator policy, expense budget, submission deadline, and AI-use disclosure wording.
- Frozen chronological cutoffs, alert thresholds, citation-support target, and restoration criteria.

These choices require audit or consultation before final experiments; none is silently filled with a guessed value.
