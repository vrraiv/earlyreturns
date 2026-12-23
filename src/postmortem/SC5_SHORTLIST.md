# Shortlist from the brainstorm (SC-5)

*Agreed with the owner on December 22 and 23, 2026, after going through ten findings from SC-3 and SC-7. It adopts nothing. SC-6 records a yes, a no or a test-first for each item.*

The evidence beside each item is of three kinds: tests with rules fixed beforehand on 1954 to 2004, the scored findings of SC-3 and SC-7, and exploratory checks on 2006 to 2026 made during the session. The scripts for
the exploratory checks are not in the repo, and those figures are pointers for a test and not results.

In the order the work would be done. "Old years" means the tests on 1954 to 2004 (`HOUSE_HISTORY_TESTS.md`). The rule for each route is in `BACKTEST.md`, "Changes from the 2026 brainstorm".

## Step A. Expected margins, one at a time

| # | Change | From finding | Evidence so far | Test | Data | Card |
|---|---|---|---|---|---|---|
| A1 | House: last result against par, for returning incumbents on the same lines | 1, 4 | Passed on old years (t 7.6, 8 of 8) | One coefficient, fitted as of each cycle | In the repo, and Jacobson's file | CM-11 |
| A2 | House: weight on district polls | 9 | Published 0.41; harness 0.56 to 0.75 | First find the cause. Then one corrected estimate | In the repo | CM-11 |
| A3 | House: lasting regional tilts, South and Northeast | T0 follow-up | Exploratory: +1.9 and -2.2 points | Region constants, as of each cycle | In the repo | CM-5 |
| A4 | House: demographic traits | 2 | In sample: 13% of the state error's variance | The five traits together | In the repo from 2006 (DA-4) | CM-5 |
| A5 | Senate: a fitted incumbency premium in place of 2.0 | 4 | 2.9 to 4.4 at the model's own lean slope | A recent window, on the prior | In the repo | CM-13 |

## Step B. Errors that races share

| # | Change | From finding | Evidence so far | Test | Card |
|---|---|---|---|---|---|
| B1 | House-wide error, the House's alone, fading in safe seats | 1, 5, 7 | Standing feature: 3.2 points in 1984 to 2004, 3.4 in 2006 to 2024 | In unless harm, plain version first. Then two refinements: a link to the national error, and the fade | CM-12 |
| B2 | Region layer re-estimated | T0 follow-up | About 1.8, against 0.48 assumed | Bar of 1.5, scored on region delegations | CM-6 |
| B3 | State error layer, without a carried miss | 2 | Clusters in 10 of 10 cycles; about 3 points | In unless harm, scored on state delegations | CM-2 |
| B4 | Small error shared by Senate races only | 7 | About 1.5 since 2014, a split chosen after seeing it | No single chamber's seats can see it, so CM-3 writes its rule | CM-3 |

## Step C. District spread, last

| # | Change | From finding | Evidence so far | Test | Card |
|---|---|---|---|---|---|
| C1 | District spread from three cycles, not five | 3 | Passed on old years, narrowly | Only together with step B | CM-6 |
| C2 | Normal tails for House districts | 3 | Passed on old years; worse in 2026 | Only together with step B | CM-6 |

The spread is estimated on what steps A and B leave. A, B and C are then scored once more as one package.

## Recommendations to other cards

| Card | Recommendation |
|---|---|
| CM-7 | Retire the bias adjustment, all four pieces. Centre on the polls and keep a wide national spread |
| SI-7 or the explorer | A reader's tool: "what if the polls miss by X?" |
| DA-10 | An idea for its method: did firms with newer fixes, such as recalled-vote weighting, miss by more in 2026? To be written before any accuracy by firm is read |
| CM-1 | Two repairs before the baseline is rerun: Minnesota is missing from the House fit, and polled House districts take the national error at full weight |

## Dropped

| Idea | Why |
|---|---|
| Uniform swing in competitive seats | Wrong sign on old years; worse after a refit |
| Premium from two cycles | Failed on old years |
| Carried state miss | Failed on old years, by one cycle. CM-2's text has to change |
| Unopposed seats | Failed on old years, narrowly; wrong sign since 2006 |
| Coefficients fitted since the last break | Failed on old years |
| Untested incumbents; challenger experience | Not supported after a sign error was fixed |
| The premium as an alarm for the spread | An artifact of how districts were chosen |
| Pollsters overcorrect | No sign of it by firm; too few elections to tell for the industry |
| Changing the assumed ratio between chambers | Explained by the House-wide error |
