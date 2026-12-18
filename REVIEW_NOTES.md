# Review Notes

Shared between Claude Code and Antigravity sessions. Append entries; never rewrite another entry except to change its status tag. Statuses: [open] [fixed] [disputed] [wontfix].

### 2026-12-18 · gemini-4-neon · agy 2fdfbba0-be27-4b98-9cab-1bfe2e0cbb42
Scope: PRIMARIES.md section 10 (PP-15 draft pre-registration), read-only; no fits, no joins to withdrawals or results.
- [fixed] `PRIMARIES.md` rules 2, 4 (high): subtracting transfers from affiliated committees removes joint-fundraising money (Form 3P transfers line), large in 2016 D, 2020 D, 2024 R; a JFC-funded frontrunner's r falls toward the 1-point floor. Subtract only the candidate's contributions and loans; say JFC small dollars are outside s.
- [fixed] `PRIMARIES.md` rule 3 (high): runway wrong for self-funders (candidate loans sit in debts, so net cash goes negative) and for zero or negative disbursements (NaN, or a broke campaign capped at 24). Exclude debts owed to the candidate; define w for net cash <= 0 and disbursements <= 0.
- [fixed] `PRIMARIES.md` rules 7, 9, 10 (high): the ridge fallback can fire on a candidate rule but not the current one, so shrinkage alone can clear the bar. Use a line search; refit the current rule with the same ridge on any fold where a candidate rule falls back.
- [fixed] `PRIMARIES.md` rules 9-11 (high): 0.005 per row can be cleared by one withdrawal; six-of-seven signs pass noise often (folds share five of six contests); rule 10 has no sign check and "the same margin" is ambiguous. Raise to 0.010, require a lower left-out loss in 4 of 7 contests, signs in all 7.
- [fixed] `PRIMARIES.md` rules 2, 4, 5 (high): earlier-form rows lack the fields r and s need; no fallback for a zero denominator (Bloomberg 2020 has no individual contributions); a median fill of shares breaks the total of 100. Fill daily rates before normalising; define when r and s are undefined.
- [fixed] `PRIMARIES.md` rules 12, 13 (high): h undefined (code floors days at 1; scored_set uses the held date); where n' enters (shares only, or also own_r and the PP-7 simulation) undefined; floor and rescale target unstated; extremes large (n = 35, e = r = 1 at 0.2 and 0.2 gives 8.4); each fold must use its own left-out six values.
- [fixed] `PRIMARIES.md` rule 16 (high): frozen shares shrink as rivals leave, inflating simulated exits; freeze points and daily rates and rescale over the live field in each draw; the by-horizon report needs a new diagnostic.
- [fixed] `PRIMARIES.md` rules 2-4 (medium): "latest report", days covered and the cycle sum ambiguous; short stub reports inflate the daily rate.
- [fixed] `PRIMARIES.md` rule 14 (medium): "pooled at 30 and 7 days" readable two ways; no tolerance; refit after a part fails not re-checked.
- [fixed] `PRIMARIES.md` rules 1, 6 (medium): date-corrected duplicate endorsements double-count; endorser key unstated; a cliff at the 20-point threshold; the even-share fill is not neutral across field sizes.
- [fixed] `PRIMARIES.md` rules 5, 8, 15 (low): the leakage test contradicts the exit rule's morning-after polling input; Keyes is not in the field (no national average); the baseline should be run 4 under the taper, not run 1.

### 2026-12-18 · claude-opus-5-5 · this session
Scope: PRIMARIES.md section 10 revised after the Neon review above; owner agreed all eleven findings, with the stricter bar.
- [fixed] All eleven findings written into the revised draft (not yet agreed). Two FEC claims checked on the money table: transfers are 27-38% of receipts for Clinton 2016, Romney 2012, Trump 2016; Perry Johnson's debts ($12.3M) track his loans ($13.0M). Runway needs the loan-repayment field added to `primary_fec_reports.csv` (declared as an amendment to section 9, rule 3).
