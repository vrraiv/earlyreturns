/* Work plan content for planning/workplan.html.
   Card ids and checklist item ids are permanent: saved statuses, ticks and notes are keyed by them.
   Add new ids; never renumber or reuse one.
   Public file: findings quoted here come from PLAN.md, src/postmortem/README.md and the public scorecard page.
   No provisional numbers and nothing private; those belong in notes on the hosted page.
   A card that cannot go on for now carries `parked`: since when, why, what would unblock it, and when to look again
   (`revisit`, a month, every three months by default). The page's Parked list gathers them. */
window.PLAN = {
  version: "2026-12-24e",

  deadlines: [
    { id: "primaries", label: "Primaries model, first version", date: "2027-05-31", display: "May 2027", note: "Decided 2026-11-20 (PP-1): the track goes ahead, both parties." },
    { id: "models", label: "Electoral college and every other model frozen", date: "2028-05-31", display: "May 2028", note: "House, Senate, governors and special elections included." },
    { id: "election", label: "Election Day", date: "2028-11-07", display: "November 7, 2028", note: "Final forecast frozen before polls close." }
  ],

  events: [
    { when: "December 2026", phase: "p1", text: "Certification ends. California certifies last." },
    { when: "Through 2027", phase: "any", text: "Special elections, as they are called." },
    { when: "May 2027", phase: "p3", text: "Deadline: first primaries model.", deadline: true },
    { when: "September 2027", phase: "p4", text: "Primaries delegate model and nomination odds ready (PP-7), before the early states are heavily polled." },
    { when: "Fall 2027", phase: "p4", text: "Governor races in Kentucky, Louisiana and Mississippi." },
    { when: "Early 2028", phase: "p4", text: "First primaries and caucuses. The order of states is not set yet." },
    { when: "May 2028", phase: "p4", text: "Deadline: electoral college model and every other model frozen.", deadline: true },
    { when: "Summer 2028", phase: "p5", text: "Conventions. The nominees are known." },
    { when: "November 7, 2028", phase: "p5", text: "Election Day." }
  ],

  phases: [
    { id: "p1", name: "Close out 2026", when: "Now, until the scorecard is final", note: "Counting and certification run into December 2026." },
    { id: "p2", name: "Decide", when: "After the scorecard is final", note: "Lessons, the brainstorm, and the choices that shape everything after." },
    { id: "p3", name: "Primaries build", when: "To May 2027", note: "Decided 2026-11-20: the track goes ahead, both parties." },
    { id: "p4", name: "Build and backtest", when: "Through 2027 to May 2028", note: "Every model designed, tested on history and frozen." },
    { id: "p5", name: "2028 season", when: "May to November 2028", note: "Frozen models running on live polls." },
    { id: "any", name: "Any time", when: "No fixed date", note: "Work that waits on outside events, such as a special election being called." }
  ],

  rules: [
    { title: "The frozen 2026 forecast is never changed.", text: "`data/final` and the `final-forecast-2026` tag stay as they are. A change to shared code is checked by rebuilding the frozen forecast and comparing." },
    { title: "Every parameter is estimated, and the evidence is shown.", text: "No assumed constants. Each one comes with its backtest and a sensitivity check." },
    { title: "A change is adopted only if it passes a test set in advance.", text: "Out of sample on history first. 2026 is a held-out check, scored once per change." },
    { title: "2026 governor results stay unscored until the governor design is frozen.", text: "That keeps 2026 a true out-of-sample test for the governors model." },
    { title: "Scorecard numbers are provisional until counting ends.", text: "Nothing built on them is final before then." },
    { title: "Plan changes and forecast changes never share a commit.", text: "Changes reach main through a pull request." },
    { title: "No manual live-results tools.", text: "Only an automatic results feed is worth building." },
    { title: "Sources that ask not to be copied are linked, not committed.", text: "The Downballot, and any source with the same terms: raw copies live in a gitignored store, only derived tables are committed, each use is cited in DATA.md, and the site links to the source's own page where it would otherwise link to our data (OP-8)." }
  ],

  tracks: [
    {
      id: "lessons", code: "SC", name: "Scorecard close-out and lessons", short: "Scorecard and lessons",
      goal: "Finish scoring 2026, write down what it taught us, and decide which changes are worth testing.",
      doneWhen: "The scorecard is final, the lessons are written up, and every candidate change has a yes, a no or a test attached.",
      deadline: "",
      cards: [
        { id: "SC-1", title: "Finish the scorecard", kind: "story", phase: "p1", base: "doing",
          why: "Every later decision leans on these numbers, and they are provisional until counting ends.",
          details: [
            "The daily refresh runs until every race is settled. Certification runs into December, and California certifies last.",
            "Scores use settled counts only. States that count mail ballots for weeks need the count to hold for 7 days.",
            "Alaska's Senate race needs its final ranked-choice round before it can settle.",
            "States with no scripted official source use Wikipedia margins, checked against a second source when a run flags them."
          ],
          checklist: [
            { id: "a", text: "All 35 Senate races settled" },
            { id: "b", text: "All contested House districts settled" },
            { id: "c", text: "Official counts loaded wherever a source exists" },
            { id: "d", text: "Provisional label removed from the site" },
            { id: "e", text: "Final scorecard tagged in git" }
          ],
          refs: ["src/run_scorecard.py", "src/check_scorecard.py", ".github/workflows/scorecard.yml", "data/scorecard"] },
        { id: "SC-2", title: "Rerun the post-mortem on final results", kind: "story", phase: "p1", needs: ["SC-1"],
          why: "The four post-mortem analyses were run on early counts and are marked provisional.",
          details: [
            "Four scripts: the what-if environment, where the House upsets fell, how unusual 2026 was, and the shared state-level error.",
            "Rerun all four on final results, then update the findings and note what changed."
          ],
          checklist: [
            { id: "a", text: "`whatif_environment.py` rerun" },
            { id: "b", text: "`house_2026_breakdown.py` rerun" },
            { id: "c", text: "`history_context.py` rerun" },
            { id: "d", text: "`state_error.py` rerun" },
            { id: "e", text: "README findings updated, with what changed" }
          ],
          refs: ["src/postmortem/README.md", "data/postmortem"] },
        { id: "SC-3", title: "Error split by chamber, in Brier and in margin", kind: "story", phase: "p1", needs: ["SC-1"],
          why: "The Brier split and the margin split tell different stories, and a model change should answer to both.",
          details: [
            "Compute each chamber's error split two ways: in Brier terms, as the scorecard page does, and in squared-margin terms.",
            "The two can disagree. Brier only rewards flipped winners, so a large shared shift on races the forecast already had right adds little to it.",
            "Test whether House residuals cluster by state after the national, region and slope layers. Use a permutation test and name the outliers.",
            "Keep four explanations apart: a state shock, demographic swing, wrong lean on redrawn lines, and too much weight on a stale lean prior.",
            "Same-state correlation changes seat ranges and joint outcomes. It does not change per-race Brier by itself.",
            "Split the bias-adjusted version's gap from polls and fundamentals into its pieces; one bundled score hides which piece did what.",
            "House, four pieces, in this order: the -2.55 shift on the generic ballot at the unadjusted weight on polls (56%); the higher weight on polls (75%); the same shift applied to district polls, times each district's weight on polls (`forecast.py:599`: 70 districts, weight 0.28 to 0.44); the narrower national spread (2.98 to 2.26). The order is fixed here, before any number is computed.",
            "Senate, three pieces: the environment in the prior (-2.17, at about 15% weight in polled states); the lean term's tilt; the lean term's level. The term was applied without centring, so it also moved the 27 polled races by -0.57 on average.",
            "The margin split is exact from the frozen tables. The Brier split needs counterfactual simulations: the frozen tables with one piece changed, through `forecast.simulate()`, written outside `data/final/` and labelled as built after the election.",
            "The two pocket scenarios do not isolate one piece each: both also narrow the Senate's shared spread (3.29 to 2.17). Read them as bundles.",
            "This card describes. Whether any piece is kept is CM-7's."
          ],
          checklist: [
            { id: "a", text: "Both splits computed on final counts, for all three versions" },
            { id: "b", text: "State-clustering test rerun on final counts" },
            { id: "c", text: "Largest district misses listed with poll count, prior and lean" },
            { id: "d", text: "Written into the lessons list" },
            { id: "e", text: "Bias-adjusted gap split into its pieces, House and Senate, in both scores" }
          ],
          refs: ["src/model/scorecard_margins.py", "data/scorecard/scorecard.json"] },
        { id: "SC-4", title: "Write the lessons list", kind: "story", phase: "p2", needs: ["SC-2", "SC-3"],
          why: "One page of lessons, each tied to evidence, is the input to the brainstorm.",
          details: [
            "Starting points, from the provisional findings in the post-mortem README and on the scorecard page:",
            "One national draw can't fit both chambers. House districts moved more than Senate races.",
            "House upsets all went one way, concentrated in modestly Republican seats held by Republican incumbents.",
            "Districts in the same state share an error the model left out.",
            "The environment sat outside the range the fundamentals were trained on.",
            "Race-level spreads: check each layer's interval coverage, and whether each layer was needed at all.",
            "One poll source was not enough. The poll audit found gaps.",
            "How the bias-adjusted version scored against face value.",
            "Two of these starting points did not survive the final counts. The chambers moved almost alike once three Senate races with an independent are set aside, and approval was inside the range the fundamentals were fitted on; only gas prices were outside.",
            "Corrected 2026-12-21 after a second look: `src/postmortem/outlier_audit.py` checks whether each finding rests on a few races, and the list carries the result for each lesson.",
            "Decided 2026-12-20: the list is an internal development note, `src/postmortem/LESSONS.md`, not a page for the site.",
            "Each lesson gives the claim, the number, the source file and key, the track it points to, and what it rests on: a fact about the code or the pipeline, history together with 2026, or 2026 alone. A lesson found by reading the 2026 results is marked as suggested by 2026, since a change built on it is no longer blind on 2026.",
            "A number that is not already in a committed file comes from `src/postmortem/lessons_checks.py`. Its rules are in the post-mortem README; they were written after the figures had been seen, and they say so.",
            "Routing, decided the same day: the lessons go to the brainstorm (SC-5) and to the decision on changes (SC-6), and reach the other tracks from there. The track named on a lesson is a pointer for SC-6, not a hand-off. The post-mortem page (SI-4) and the electoral college freeze's check against the list (EC-9) now wait for SC-6."
          ],
          checklist: [
            { id: "a", text: "Each lesson has a number and a source file" },
            { id: "b", text: "Each lesson names the track it feeds" },
            { id: "c", text: "Draft handed to the post-mortem page (SI-4): moved to SC-6", done: true }
          ],
          refs: ["src/postmortem/README.md", "src/postmortem/LESSONS.md"] },
        { id: "SC-7", title: "The same scorecard on earlier cycles: failure or noise", kind: "story", phase: "p2", needs: ["SC-4", "CM-1"],
          why: "One cycle cannot tell a fault in the model from a bad draw. The same findings, scored the same way on 2006 to 2024, can start to.",
          details: [
            "Asked for by the project owner on 2026-12-21, after the outlier audit of the lessons list.",
            "The backtest (`src/model/backtest_asof.py`) already holds every race forecast for 2006 to 2024, each fitted on earlier cycles only. Five of the ten cycles are midterms.",
            "Three questions for each lesson. Does it recur in earlier cycles? Is 2026 outside their range? Is anything left of it once the national miss is taken out?",
            "The third comes first. Several findings may be one finding, the national miss, seen through different scores. For the bias adjustment, the change in squared error splits exactly into the miss, the size of the shift and the pattern across races.",
            "First, 2026 goes through the harness, which is the part of CM-1 still to build. The harness differs from the published model (a 21-day poll window, a simpler bias adjustment, a higher weight on district polls), so the published 2026 forecast is not like for like with the earlier cycles.",
            "Leftover terms are tested against the national error and the national margin, not against the miss they are part of.",
            "Limits to state with any result: five midterms, a state shock already estimated on the same cycles, and rules written after a scratch pilot had been seen.",
            "The output is a label on each lesson: standing fault, particular to 2026, the national miss again, or cannot tell. A standing fault is a candidate for SC-5. It adopts nothing.",
            "Rules agreed 2026-12-21 after two reviews, then run once the same day (PR #236). A fifth label was added, within chance, for a finding the model expects and earlier cycles do not repeat. Lessons 1, 5, 11, 12 and 13 were left out by the rules: they are the miss itself, races the harness does not cover, or facts about the code.",
            "Three standing faults: the House's leftover error (lesson 3), same-state error (lesson 7) and a spread that is too wide in unpolled districts (lesson 8). The other tested faults cannot be told, and none is particular to 2026. The rules find large faults and miss small ones, so cannot tell is a weak statement.",
            "The national miss: 41% of the bias-adjusted version's extra House Brier in 2026 is the national error, and 96% is the House's whole mean miss, which includes the leftover error."
          ],
          checklist: [
            { id: "a", text: "Rules written down and agreed, with the pilot disclosed" },
            { id: "b", text: "2026 scored through the harness" },
            { id: "c", text: "Each lesson scored on the ten earlier cycles" },
            { id: "d", text: "Each lesson scored with the national miss taken out" },
            { id: "e", text: "Labels written into the lessons list" }
          ],
          refs: ["src/model/backtest_asof.py", "BACKTEST.md", "src/postmortem/LESSONS.md", "src/postmortem/outlier_audit.py", "src/model/backtest_2026.py", "src/postmortem/cross_cycle.py"] },
        { id: "SC-5", title: "Brainstorm: what to add to the model", kind: "session", phase: "p2", needs: ["SC-4", "SC-7"],
          why: "A wide list first, then a shortlist with a test for each idea.",
          details: [
            "Collect candidates on the Ideas page before and during the session.",
            "Start from the four candidate changes in the post-mortem README and the ideas already logged.",
            "From SC-7 (2026-12-21), three standing faults to start from: the House's leftover error, same-state error, and the spread in unpolled districts. Since 2016 the last appears to be mainly a five-cycle fit that lags a falling spread.",
            "Also from SC-7: House districts had thinner tails than the forecast assumes in all ten earlier cycles, and the incumbency premium may be slow to fall. With the national error known, the House seat count still fell outside its 80% range in 5 of 11 cycles.",
            "For each idea: what it would fix, what data it needs, how it would be tested, and what it costs.",
            "Sort every idea into shortlist, park or drop.",
            "Held 2026-12-22 and 23, over ten findings from SC-3 and SC-7. The shortlist, with a test for each item and what was dropped and why, is `src/postmortem/SC5_SHORTLIST.md`.",
            "The ideas were found by reading 2006 to 2026, so the House ones that need no polls were tested on 1954 to 2004, with rules fixed beforehand (`src/postmortem/HOUSE_HISTORY_TESTS.md`). The House's leftover error is a standing feature of House elections. Last result against par, normal tails and a three-cycle spread passed. A higher loading, a two-cycle premium, a carried state miss, unopposed seats and fitting around breaks failed.",
            "The adoption rule was amended before anything was scored (`BACKTEST.md`, \"Changes from the 2026 brainstorm\"): seat-total scores for errors that races share, and a higher bar for ideas found on the cycles that score them."
          ],
          checklist: [
            { id: "a", text: "Ideas collected on the Ideas page" },
            { id: "b", text: "Session held" },
            { id: "c", text: "Each shortlisted idea has a test written down" },
            { id: "d", text: "Shortlist turned into cards in the rework and data tracks" }
          ],
          refs: ["src/postmortem/SC5_SHORTLIST.md", "src/postmortem/HOUSE_HISTORY_TESTS.md", "BACKTEST.md"] },
        { id: "SC-6", title: "Which changes go forward", kind: "decision", phase: "p2", needs: ["SC-5"],
          why: "The brainstorm ends in a list of yes, no and test-first, not a wish list.",
          details: [
            "Rule: a change is adopted only if it beats the current model out of sample on history, with 2026 as a held-out check.",
            "Record a yes, a no or a test-first for each candidate, with one line of reasoning.",
            "From SC-4 (2026-12-20): the lessons reach the other tracks through this card. For each lesson, record the card that takes it, or that none does. The post-mortem page (SI-4) is written from the lessons list and these decisions.",
            "From SC-5 (2026-12-23): the candidates are in `src/postmortem/SC5_SHORTLIST.md`, with the route each one takes. Record a yes, a no or a test-first for each.",
            "Decided 2026-12-23: `src/postmortem/SC6_DECISIONS.md` gives an answer for each candidate and a card for each lesson. The rules and results of step A, the changes to expected margins, are at the end of `BACKTEST.md`.",
            "Finished 2026-12-24, as far as the tests go. In: last result against par, the corrected weight on district polls, a House-wide error, a three-cycle district spread, a region layer and a fitted Senate premium. Out: regional tilts, demographics, the state layer, a link or a fade in the House-wide error, and tails fitted on House districts. Closed without a run: an error the Senate alone shares.",
            "The whole set shows no harm in the House against the original model on 2004 to 2024. Log loss on competitive districts falls by 0.015, and 714 of 874 winners are called where it was 703. On 2026, scored once, House log loss goes from 0.512 to 0.494 and winners called from 101 to 105 of 131. The result, 258 seats in the harness, is still just outside the 80% range of 218 to 255."
          ],
          checklist: [
            { id: "a", text: "Each lesson handed to a card, or closed" }
          ] }
      ]
    },

    {
      id: "rework", code: "CM", name: "House and Senate model rework", short: "House and Senate",
      goal: "Carry the House and Senate models to 2028 with the changes that pass their tests.",
      doneWhen: "A frozen design, backtested on history with 2026 held out, running on the 2028 seats and districts.",
      deadline: "May 2028",
      cards: [
        { id: "CM-1", title: "Backtest harness for the whole model", kind: "story", phase: "p2",
          why: "Each candidate change needs the same out-of-sample test, set before looking at the answer.",
          details: [
            "Today's backtest covers the Senate and the generic ballot in 2018 and 2022. Extend it to House districts and to 2006 through 2024.",
            "Each cycle is forecast with parameters fitted on earlier data only.",
            "Scores: Brier, log loss, margin error, interval coverage and seat-count coverage.",
            "2026 stays out of every fit and is scored once per change.",
            "Governors go through the same harness, with the office as a setting. The first governor model already has its own backtest on 353 races; its scores become the governor baseline that GV-3 tries to beat.",
            "Mostly implementation. The one decision is the adoption rule, and it is written after the baseline: the baseline scores, and how much they move by chance from cycle to cycle, set how large a gain has to be. It is still fixed before any candidate change is scored.",
            "Built 2026-11-20: `src/model/backtest_asof.py`, written up in BACKTEST.md with the baseline scores and the adoption rule. The three-cycle burn-in is confirmed. The adoption rule was confirmed after the baseline and its chance analysis: a gain has to exceed 0.005 and its own standard deviation over redrawn cycles (BACKTEST.md, \"How much a score moves by chance\"). Governors use the same rule without the count of cycles.",
            "The start was reassessed against the data now in hand. Polls with results begin in 1998, so both chambers and the national environment are scored from 2004 (three earlier cycles to fit on) to 2024: 11 cycles.",
            "House districts for 1998 to 2004 come from Gary Jacobson's House elections file, which arrived the same day (DA-3). It is used with credit to him and is not in the repo, so a clone without it scores the House from 2012 only. Districts from 2006 stay on `house_history.csv`.",
            "The polls now set the start, not district lean. Jacobson's file runs back to 1946, but fitting on years before 1998 is DA-2's and CM-4's question.",
            "Governors are in the harness: the first governor model re-estimated as of each cycle, even years 2004 to 2024, 239 races. Odd years and 2025 stay in `governor_model.py`'s own backtest. GV-3 built their environment as of each date and tested it on the prior alone; putting the odd-year races themselves through the harness is not done.",
            "2026 was put in the harness's shape and scored on 2026-12-21, under SC-7: `src/model/backtest_2026.py`, written up in BACKTEST.md. These are the baseline scores that a change passing the adoption rule is compared with.",
            "From SC-5 (2026-12-23), two repairs to make before any candidate, with the baseline rerun and recorded: Minnesota is missing from the House fit, and polled House districts take the national error at full weight, where the governor model scales it by the weight on the prior.",
            "The seat-total score (CRPS) for shared errors, by chamber, region and state, is added to the harness with them.",
            "Done 2026-12-23: both repairs, as options of the harness, with the committed baseline left as it is. Minnesota's Democratic incumbents had also been forecast as open seats in 41 past elections. A polled district now also carries a miss that district polls share. House log loss on competitive districts falls by 0.0097, and the seat spread moves from 0.296 to 0.334.",
            "The seat-total score (CRPS) is in the harness, by chamber, region and state."
          ],
          checklist: [
            { id: "a", text: "House districts in the backtest" },
            { id: "b", text: "Cycles extended back to 2006" },
            { id: "e", text: "Governors in the harness" },
            { id: "d", text: "Baseline scores recorded for the current model, governors included" },
            { id: "c", text: "Adoption rule written down, before any candidate change is scored" }
          ],
          refs: ["BACKTEST.md", "src/model/backtest_asof.py", "src/model/backtest.py", "src/model/house_structure.py", "src/model/governor_model.py"] },
        { id: "CM-2", title: "State-level House error", kind: "story", phase: "p4", needs: ["CM-1", "SC-6", "CM-12"],
          why: "History shows a shared state shock of about 3.3 points that the model left out.",
          details: [
            "Adds a state layer between the region and the district.",
            "Carrying 0.4 of a state's last shock forward cut the state-shock error by 18% out of sample.",
            "It widens seat ranges and changes joint outcomes more than single-race odds.",
            "Only weakly shared with the same state's Senate and governor races.",
            "From SC-5 (2026-12-23): the carried miss is dropped. It failed on 1954 to 2004 by one cycle (6 of 9, where 7 were needed), so step b closes without a run. The state layer itself counts as established and goes in unless the backtest shows harm, scored on state delegations with the House-wide error already in.",
            "The layer is carved out of the race spread, so single-race odds stay almost the same.",
            "Tested 2026-12-24 and not adopted. On the five-cycle district spread the state layer did harm. On the final one, with the region layer in, it improves its own score but worsens the House seat total by 1.07 standard deviations, where 1 is allowed. The size is fitted from 1984, and state errors have shrunk since, from 5.7 points in 1984 to 2002 to 3.4 since 2014. The clusters by state are still there. A shorter window would be a new idea and has not been tested."
          ],
          checklist: [
            { id: "a", text: "State shock estimated without the test cycle" },
            { id: "b", text: "Carried intercept tested" },
            { id: "c", text: "Seat-range coverage compared with the current model" },
            { id: "d", text: "Adopt or drop recorded" }
          ],
          refs: ["src/postmortem/state_error.py", "src/model/error_structure.py"] },
        { id: "CM-3", title: "National errors grouped by what was measured", kind: "story", phase: "p4", needs: ["CM-1", "SC-6"],
          why: "The model drew one national error for both chambers. Historically the two correlate at about 0.5.",
          details: [
            "Two national factors: statewide polls (Senate, governor, president by state) and the generic ballot with district structure.",
            "Changes joint outcomes, such as the chance of winning both chambers, not single-race odds.",
            "The governors model already uses this structure.",
            "The mean gap between the generic ballot and district results, and the spread around it, are CM-7's; this card takes the correlation between the two national factors.",
            "From SC-5 (2026-12-23): the House's leftover error is the House's alone (it correlates at -0.10 with the Senate's over 11 cycles), so it is not applied to the Senate. With it in the model, the two chambers' implied correlation falls to about 0.6 with nothing tuned.",
            "A small error shared by Senate races only (about 1.5 since 2014, a split chosen after seeing it) is tested here on joint House and Senate outcomes. Its rule is written on this card first, since no single chamber's seats can see it.",
            "The small error shared by Senate races alone is closed without a run (2026-12-24). Eleven cycles cannot show it, since the best score passes 17% of the time if it exists and 10% if it does not. It would hardly change a joint outcome. The two chambers' mean misses now have an implied correlation of 0.42, where history gives 0.48 (95% interval -0.10 to 0.81). CM-8 can return to it."
          ],
          checklist: [
            { id: "a", text: "Correlation estimated with 2026 added" },
            { id: "b", text: "Joint House and Senate outcomes compared with history" },
            { id: "c", text: "Adopt or drop recorded" }
          ],
          refs: ["src/model/governor_model.py", "src/postmortem/history_context.py"] },
        { id: "CM-4", title: "Wave response and year type", kind: "story", phase: "p4", needs: ["CM-1", "DA-2"],
          why: "In wave years, near-even districts move further than a straight swing, and the type of year may matter.",
          details: [
            "The post-mortem found 1 to 2 extra points in near-even and modestly opposed districts in wave years.",
            "Test year type (midterm or presidential, and the president's party) as an interaction term, not by picking analog years.",
            "The pull of lean and incumbency has drifted over time, so older or same-type years can't simply be pooled.",
            "Split incumbency by whether the incumbent is in the president's party.",
            "Needs more midterms than 2006 to 2024 offers.",
            "From SC-5 (2026-12-23): uniform swing in competitive seats is dropped. On 1962 to 2004 the slope has the wrong sign, and on 2006 to 2024 a refit makes log loss slightly worse. The test is weak, so a year-type or wave term is still open."
          ],
          checklist: [
            { id: "a", text: "Year-type test on the national series" },
            { id: "b", text: "Interaction terms tested on the district history" },
            { id: "c", text: "Adopt or drop recorded" }
          ],
          refs: ["src/model/house_structure.py", "src/postmortem/state_error.py"] },
        { id: "CM-5", title: "Demographic covariates in the district prior", kind: "story", phase: "p4", needs: ["CM-1", "DA-4"],
          why: "Some of the largest district misses may be demographic swing that lean alone can't see.",
          details: [
            "Test education, race and ethnicity, age and urban share as shifts to the district prior.",
            "Compare against the state shock. Covariates move the expected margin. A shock only widens the joint spread.",
            "Also test a lower weight on the lean prior where the lean is stale, as on newly drawn lines.",
            "From SC-5 (2026-12-23): DA-4 has the traits by district for every election from 2006 to 2026. In sample, five together remove 13% of the state error's variance (Latino share of citizens, white share of citizens, degree, 65 and over, rural), and most of Texas's 2026 miss. The bar is 1.5 standard deviations.",
            "Also tested here, as region constants: lasting tilts against the model, about 1.9 points Democratic in the South and 2.2 Republican in the Northeast from 1984 to 2024. Exploratory.",
            "Tested 2026-12-23 and not adopted. Regional tilts gain 1.0 standard deviations where 1.5 were needed, in 6 of 11 cycles. The five traits gain 0.1, in 3 of 7. Both stay out for 2028 unless new data arrives. The lower weight on a stale lean has not been tested."
          ],
          checklist: [
            { id: "a", text: "Covariates joined to the district history" },
            { id: "b", text: "Out-of-sample test against the lean-only prior" },
            { id: "c", text: "Stale-lean weight tested" },
            { id: "d", text: "Adopt or drop recorded" }
          ] },
        { id: "CM-6", title: "Re-estimate the error layers with 2026 added", kind: "story", phase: "p4", needs: ["SC-1", "CM-1", "CM-12"],
          why: "2026 adds one national draw, four region shocks and a few hundred race-level errors.",
          details: [
            "Re-estimate each layer's spread and tail shape.",
            "Report whether each layer was needed, not only whether it was fitted correctly.",
            "Race-level tails: check whether pooling thinly polled and well-polled races fattens them.",
            "Test a wider national spread when a fundamentals input leaves its training range. In 2026 that was gas prices alone (SC-4).",
            "From SC-4 (2026-12-21): all of the excess kurtosis in 2026's contested House errors comes from three districts, so check any tail shape with and without them.",
            "From SC-5 (2026-12-23): the region layer is re-estimated with the House-wide error in both models. Exploratory work puts it near 1.8 points, where the forecast assumed 0.48. Scored on region delegations, at a bar of 1.5.",
            "The House district spread comes from the last three cycles, not five, with normal tails. Both passed on 1954 to 2004. They are tested only after the shared errors are in, since a narrower spread alone makes the seat range worse.",
            "The premium is not an alarm for the spread. That link came from how the districts were chosen.",
            "Checks on the finished set: the number of House upsets and how one-sided they are.",
            "From CM-12 (2026-12-24): the district spread is refitted net of each cycle's mean error, since the House-wide error now has a term of its own.",
            "Tested 2026-12-24: the three-cycle spread is adopted. It failed at first, at 0.7 standard deviations, on a score that favoured a spread that is too wide. With the score corrected before it was read again, it gains 3.0 where 1 was needed, in 9 of 11 cycles. The region layer, run on top of it, is adopted at 1.1 standard deviations. Its gain comes almost entirely from 2016.",
            "The rules changed before the run: these changes are scored on the log density of the margins, since log loss on calls and seats by region cannot see them (`BACKTEST.md`).",
            "The shape of the tails, tested 2026-12-24 and not adopted: a shape fitted on House districts gains nothing over the statewide one, and is better in 7 of 11 cycles where 8 were needed. This ends the changes to the House in this round. 76.7% of competitive districts fall inside the 80% range, where 75% is the floor."
          ],
          checklist: [
            { id: "a", text: "Layer estimates updated" },
            { id: "b", text: "Interval coverage by layer reported" },
            { id: "c", text: "Tail shape chosen by out-of-sample log score" }
          ],
          refs: ["src/model/error_structure.py", "src/model/calibrate.py"] },
        { id: "CM-7", title: "Bias adjustment: keep, change or retire", kind: "decision", phase: "p4", needs: ["SC-1", "CM-1"],
          why: "2026 is one more cycle of evidence on whether adjusting the polls pays.",
          details: [
            "The adjustment was four things, and each gets its own answer: a shift on the generic ballot; the same shift on district polls; a narrower national spread; a lean term on Senate polls.",
            "First, a harness change, recorded before any candidate: the bias-adjusted version in `backtest_asof.py` is simpler than the published one (`BACKTEST.md`, \"What is tested\"). Build the published form as of each cycle and rerun the baseline.",
            "Each piece is a candidate added alone to polls and fundamentals, which shifts nothing.",
            "Shift on the generic ballot. The House prior was fitted on the actual House vote, so the gap between the generic ballot and that vote belongs in it. Test its size on 21-day polls: the published estimate used 60-day polls for 13 of 14 cycles, and the same decay-weighted mean is -3.02 on those and -2.57 on 21-day polls. On 21-day polls the real-time gain is 3.82 to 3.26 over ten cycles and nothing from 2010 on.",
            "The same shift in the Senate prior. The prior was fitted within cycle, so no test covers it. Candidate: the shift in the House prior only.",
            "Shift on district polls. Never tested in 2026. District polls missed by -0.3 on average (21 days, 1998 to 2022) against -2.8 for the generic ballot. Candidate: the generic-ballot shift with and without it.",
            "Spread. The published 2.62 came from a different set of specifications than the shift (`forecast.py:48` to `53`), and the real-time error after the shift was 2.87 (3.26 on 21-day polls). Candidate: the as-of predictive spread, as the harness computes it.",
            "Lean term. Its test centred lean within each cycle; the forecast did not (`forecast.py:289`). Candidates: centred, uncentred, none. If a mean slope is kept, its spread in the simulation is the spread around that mean (0.045 from 2010), not the all-cycle 0.078.",
            "Likely-voter discount (+0.38): four cycles, one of which supplies most of it. `raw_polls.csv` has no population column, so it cannot be estimated as of each cycle before 2018. It is decided on its own evidence, not through the harness.",
            "Not testable from this repo yet: whether the aggregators' own final averages missed by as much as a plain average of polls. Needs their final figures by cycle (DA).",
            "Each candidate is judged by the adoption rule in `BACKTEST.md`, written down before its run, then scored on 2026 once.",
            "Then decide whether 2028 computes an adjusted version at all. SI-11 settled how 2026's three versions are shown, not this.",
            "The spread around a shift is decided here, with the shift. The House-Senate correlation is CM-3's and the other layers' spreads are CM-6's.",
            "SC-5's recommendation (2026-12-23): retire all four pieces. Past misses give the size of the next one and not its direction: the last miss does not predict the next (0.04 over 1998 to 2024), and there is no sign by firm that pollsters overcorrect. Centre on the polls and keep the national spread wide, since a narrower one makes a House range worse that is already too narrow.",
            "The idea in its place is a reader's tool: what if the polls miss by a given amount (SI-7)."
          ],
          refs: ["src/model/bias_realtime.py", "src/model/bias_decay.py", "src/model/bias_confidence.py", "src/model/backtest_asof.py", "BACKTEST.md"] },
        { id: "CM-8", title: "One simulation for president, Senate, House and governors", kind: "story", phase: "p4", needs: ["CM-3", "EC-1"],
          why: "In 2028 every office shares a ballot, so the national and state errors have to be drawn together.",
          details: [
            "Shared draws: the national factors, the state layer and the regions.",
            "New output: the chance of each combination of presidency, Senate and House.",
            "The House environment in a presidential year comes from the presidential race and the generic ballot together."
          ],
          checklist: [
            { id: "a", text: "Shared draws designed" },
            { id: "b", text: "Joint outcomes checked against 2008 to 2024" },
            { id: "c", text: "Explorer data format extended" }
          ],
          refs: ["src/model/forecast.py"] },
        { id: "CM-9", title: "2028 seats, districts and candidates", kind: "story", phase: "p4", needs: ["OP-1"],
          why: "The collectors and race lists are built around the 2026 map.",
          details: [
            "Senate: the class 3 seats, plus any specials.",
            "House: districts on the lines in force, with lean rebuilt where lines changed.",
            "Candidates and incumbents collected as nominees are chosen.",
            "Lean on new lines: The Downballot's presidential results by district for each map since 2006, with predecessor-district versions and its 2010s and 2020s redistribution analyses (store-and-link, OP-8)."
          ],
          checklist: [
            { id: "a", text: "Senate race list for 2028" },
            { id: "b", text: "House race list on the lines in force" },
            { id: "c", text: "Candidate collectors pointed at the 2028 pages" }
          ],
          refs: ["src/collect"] },
        { id: "CM-11", title: "House: last result against par, and the weight on district polls", kind: "story", phase: "p4", needs: ["CM-1", "SC-6"],
          why: "An incumbent's last race, measured against what the district predicts, says something about the next one that the model leaves out.",
          details: [
            "From SC-5 (2026-12-23). Par is what lean, the national margin and incumbency predict for the race.",
            "It passed on 1954 to 2004 by the widest margin of the ideas tested: better in all 8 cycles from 1984 that could be scored. It covers returning incumbents on the same lines. Members in their first term are left out, since beating an incumbent flatters their last result.",
            "Much of it may be a stale lean and not the member's own strength, since open seats carry part of it too.",
            "In the harness: one coefficient, fitted as of each cycle, at a bar of 1 standard deviation.",
            "Second, the weight on district polls. The published forecast averaged about 0.41 where the harness has 0.56 to 0.75. Find the cause first, then test one corrected estimate at a bar of 1.5. This is the level of the weight, not a weight that rises with the number of polls.",
            "Tested 2026-12-23, both adopted. Last result against par gains 1.9 standard deviations in squared margin error and is better in 7 of 10 counted cycles. Most of the gain is from before 2010.",
            "The published poll weight was low for three reasons: a fit on 2018 and 2022 alone, a 60-day window, and sampling noise counted twice. The harness had only the third. Removing it gains 2.1 standard deviations, in 6 of 9 cycles, though 2020, 2022 and 2024 are slightly worse."
          ],
          checklist: [
            { id: "a", text: "Last result against par tested in the harness" },
            { id: "b", text: "Cause of the lower published poll weight found" },
            { id: "c", text: "Corrected poll weight tested" },
            { id: "d", text: "Adopt or drop recorded" }
          ],
          refs: ["src/postmortem/HOUSE_HISTORY_TESTS.md", "src/model/house_structure.py", "BACKTEST.md"] },
        { id: "CM-12", title: "A House-wide error", kind: "story", phase: "p4", needs: ["CM-1", "SC-6", "CM-5", "CM-11"],
          why: "House districts miss together by about 3 points even when the national margin is known, and the model has no term for it.",
          details: [
            "From SC-5 (2026-12-23). The error is 3.2 points from 1984 to 2004, 4.3 from 1962 to 1982 and 3.4 from 2006 to 2024, so it is a standing feature of House elections and not a fault of recent years.",
            "It is shared by states of different size and type. Regions add an error of their own (CM-6), and it appears to fade in safe seats.",
            "It is why House seat ranges are too narrow: with the national error known, the count fell outside its 80% range in 5 of 11 cycles.",
            "The plain version goes in unless the backtest shows harm. Eleven seat totals are too few to prove it, and the older elections already show that it exists.",
            "Then two refinements, each of which has to beat the plain version by 1.5 standard deviations on the seat total: a link to the national error, and a fade in safe seats.",
            "It is added to each race's spread, and its size is fitted as of each cycle. The House range gets wider, by about half in exploratory runs. Changes to expected margins come first (CM-5, CM-11), so that it covers only what they leave.",
            "From SC-6 (2026-12-23): the reference is the model after step A (`backtest_asof_step_a*`). The error enters a polled district by its weight on the prior, since the miss that district polls share already holds the rest. That miss is fitted small in the early cycles, which narrows the reference's ranges and makes the no-harm test easier to pass, so the rules should deal with it before the run.",
            "Run 2026-12-24. The plain version goes in: no sign of harm, and the House count falls inside its 80% range in 9 of 11 cycles, against 6 or 7 before. The size is 3.0 to 3.8 points. Log loss on single districts rises by 0.0041, where 0.005 is allowed, since the district spread already holds about half of this error. CM-6 has to take that back when it refits the spread.",
            "Both refinements fail. The link to the national error makes the seat total worse, and the fade in safe seats is not there in the elections since 1984.",
            "The second look at this error beside a district spread that already held about half of it is settled by the three-cycle spread (CM-6), which leaves it out."
          ],
          checklist: [
            { id: "a", text: "Plain version scored, with the harm check" },
            { id: "b", text: "Two refinements tested against it" },
            { id: "c", text: "Seat-range coverage compared with the current model" },
            { id: "d", text: "Adopt or drop recorded" }
          ],
          refs: ["src/postmortem/HOUSE_HISTORY_TESTS.md", "src/postmortem/house_error_groups.py", "BACKTEST.md"] },
        { id: "CM-13", title: "A fitted incumbency premium in the Senate", kind: "story", phase: "p4", needs: ["CM-1", "SC-6"],
          why: "The Senate prior gives incumbents 2 points, a constant that was never estimated.",
          details: [
            "From SC-5 (2026-12-23). The constant is in `src/model/forecast.py:98` and the harness copies it.",
            "On the model's own terms, with a lean slope of 1, results show 4.4 points for 2014 to 2024 and 2.9 for 2018 to 2024, down from about 13 for 2006 to 2012.",
            "Polls already hold most of it, so it matters in races without polls and in early forecasts.",
            "Test one premium fitted on a recent window, as of each cycle, at a bar of 1.5 standard deviations. A free lean slope is a different change and would need its own test.",
            "Tested 2026-12-23 and adopted as an exception. The premium comes from the last four cycles, 4.2 points as of 2024. Margin error, log loss and the seat total improve, but the seat spread moved 0.022 further from 0.25, where rule 3 allows 0.02. The project owner adopted it after seeing the result; `BACKTEST.md` gives the reasons."
          ],
          checklist: [
            { id: "a", text: "Window fixed before the run" },
            { id: "b", text: "Tested in the harness" },
            { id: "c", text: "Adopt or drop recorded" }
          ],
          refs: ["src/model/forecast.py", "src/model/backtest_asof.py", "BACKTEST.md"] },
        { id: "CM-10", title: "Design freeze", kind: "milestone", phase: "p4", due: "May 2028", needs: ["CM-2", "CM-3", "CM-4", "CM-5", "CM-6", "CM-7", "CM-8", "CM-9", "CM-11", "CM-12", "CM-13"],
          why: "After this the model only takes in new data.",
          details: [
            "Every adopted change merged.",
            "Backtest table published on the site.",
            "Parameters frozen for the season."
          ] }
      ]
    },

    {
      id: "data", code: "DA", name: "Data decisions and collection", short: "Data",
      goal: "Decide what extra data is worth collecting, then collect it with sources and licences recorded.",
      doneWhen: "Every dataset a model needs is in the repo or written off as unobtainable, and DATA.md lists it.",
      deadline: "",
      cards: [
        { id: "DA-1", title: "What to collect", kind: "decision", phase: "p2", needs: ["SC-5"],
          why: "Each dataset costs time, so each one should answer a named question.",
          details: [
            "District results before 2006: more midterms for the year-type and wave tests.",
            "District lean before 2006: presidential vote by district.",
            "Census demographics by district and state.",
            "Primary polls, results, calendars and delegate rules.",
            "Senate special elections, and polls of past specials.",
            "Who drew each state's map, by cycle.",
            "For each: the question it answers, the source and licence, the hours to collect, and what is lost by skipping it.",
            "The Downballot's data page (the-downballot.com/p/data) has a start on several of these; each card below says which. Its terms: free use with a citation and a link, no reproducing whole spreadsheets, so it follows the store-and-link rule (OP-8).",
            "Availability checked on 2026-11-20. What to keep is still decided here, after the brainstorm.",
            "District results before 2006: in the repo for 1976 to 2018 (MIT Election Lab). The lab's current file, to 2024, needs a sign-in form that you would fill in. 1946 to 1974 exist only as saved Wikipedia pages, not yet parsed.",
            "District lean before 2006: a public file has the presidential vote in every district for 1952 to 2004 (Broockman 2009, public domain), but without district labels. A trial on 2000 matched three in four contested districts on the House vote alone. Proving the match is DA-2. Since then Gary Jacobson has sent his file (DA-3), which has the lean with district labels for 1952 to 2024, so the matching is no longer needed.",
            "Census demographics: The Downballot's district tables for 2016 to 2022 are fetched. Anything earlier needs the Census key.",
            "Primaries: 538's primary polls for 2020 and 2024 are in the repo. Earlier polls, results by state and date, and delegate rules are not collected.",
            "Senate specials: results with a special-election flag are in the repo for 1976 to 2024 (MIT Election Lab). Polls of past specials sit in 538's late-polls file, to be picked out with that flag.",
            "Who drew each map: one search found boundary files but no table of who drew them. Assume hand work (DA-7)."
          ],
          refs: ["DATA.md", "data/raw/medsl", "data/raw/broockman_2009"] },
        { id: "DA-2", title: "House district history before 2006", kind: "story", phase: "p2", needs: ["DA-1"],
          why: "Six midterms can't separate the type of year from the drift over time.",
          details: [
            "Stage 1: test year-type questions on the national series, which already runs from 1946.",
            "Stage 2: districts back to 1976, using the MIT Election Lab House returns plus a lean source.",
            "Stage 3: the 1950s, only if a district presidential vote file arrives (DA-3).",
            "Wikipedia's House pages before 2006 carry no district lean, so even 1998 and 2002 need a second source.",
            "Older years only help if coefficients are allowed to drift over time. Pooling them would hurt.",
            "The Downballot's presidential results by district start with 2008, so the years before 2006 still rest on the authors' files (DA-3).",
            "Update 2026-11-20: the MIT House returns for 1976 to 2018 are in the repo, and so is a public file of district presidential vote for 1952 to 2004 without district labels (see DA-1). If its rows can be matched to districts on the House vote, stages 2 and 3 no longer wait for the authors.",
            "Update, later on 2026-11-20: Gary Jacobson's file arrived (DA-3). It has House vote, incumbency and district presidential vote by labelled district for 1946 to 2024, and agrees with `house_history.csv` on 2006 to 2024 (margins to a median of 0.04 points). It is the lean source for stages 2 and 3. Two limits: in a presidential year after a redistricting (1972, 1992, 2012) it has no lean known before the election, and the 1960s are patchy. It is not ours to redistribute, so an extended `house_history.csv` could not be committed with his values in it; the backtest (CM-1) reads his file directly for 1998 to 2004."
          ],
          checklist: [
            { id: "a", text: "National-series test done" },
            { id: "b", text: "MIT returns loaded and checked against 2006 to 2024" },
            { id: "c", text: "Lean source chosen" },
            { id: "d", text: "`house_history.csv` extended" },
            { id: "e", text: "DATA.md updated" }
          ],
          refs: ["src/model/house_structure.py", "data/interim/house_history.csv"] },
        { id: "DA-3", title: "Ask authors for district presidential vote files", kind: "story", phase: "p1",
          why: "The best lean sources have no public download, and a reply can take weeks.",
          details: [
            "Kiernan Park-Egan: presidential results by congressional district, 1952 to 2024, published as maps.",
            "Gary Jacobson: House elections data from 1946, with district presidential vote, incumbency and challenger quality.",
            "Ask about format, coverage, how redistricting is handled, and terms of reuse.",
            "You send these. Claude can draft them.",
            "Jacobson replied on 2026-11-20 with the file: one row per district and election, 1946 to 2024, with a codebook. Presidential vote is recalculated for new districts; the previous House vote is not. Terms: use it and cite him as the source. He did not give leave to redistribute, so the file is kept out of the repo and only results derived from it are published."
          ],
          checklist: [
            { id: "a", text: "Request drafted" },
            { id: "b", text: "Sent to Park-Egan" },
            { id: "c", text: "Sent to Jacobson" },
            { id: "d", text: "Replies logged, with terms of use" }
          ] },
        { id: "DA-4", title: "Census demographics by district and state", kind: "story", phase: "p4", needs: ["DA-1"],
          why: "Needed to test whether demographic swing explains district and state misses.",
          details: [
            "Education, race and ethnicity, age, income and urban share.",
            "By congressional district on the lines in force each cycle, and by state.",
            "Needs a free Census API key, which you create.",
            "Decide how far back to go. District tables from the yearly survey start in the mid-2000s.",
            "A start without the Census: The Downballot publishes education and income, race by age and citizenship, and urban-rural classifications by district for 2016 to 2022 (store-and-link, OP-8).",
            "The state half, by election year, was split out as DA-11 on 2026-11-21 for the electoral college track. This card keeps the districts and whatever the House rework needs by state.",
            "Built 2026-12-22, ahead of DA-1, since SC-5 needed it: every House district at each election from 2006 to 2026, on the lines that election used, with citizens of voting age by ethnicity (`data/interim/house_district_demographics.csv`)."
          ],
          checklist: [
            { id: "a", text: "API key in `.env`" },
            { id: "b", text: "Collector written" },
            { id: "c", text: "Districts matched to the lines in force, by cycle" },
            { id: "d", text: "DATA.md updated" }
          ] },
        { id: "DA-5", title: "Presidential polls and results by state", kind: "story", phase: "p2",
          why: "The electoral college model and its backtest are built on these.",
          details: [
            "Split out of DA-1 on 2026-11-20: the electoral college model needs this whatever the 2026 lessons say, so it does not wait for the brainstorm.",
            "Done on 2026-11-20.",
            "State results: every state from 1828 to 2024, built from The Downballot's vote counts (store-and-link, OP-8).",
            "State and national polls: whole cycles from 2004 to 2024 and the final two months of 2000, with the sources cross-checked poll by poll.",
            "National polls by day: 17 cycles from 1952 to 2016, from Jennings and Wlezien, checked on every run against Erikson and Wlezien's original file.",
            "Limits: whole-cycle state polls start in 2004, and the daily national series stops at 2016."
          ],
          checklist: [
            { id: "a", text: "Coverage table by cycle and state" },
            { id: "b", text: "State poll history assembled" },
            { id: "c", text: "National poll history assembled" }
          ],
          refs: ["data/interim/state_presidential_history.csv", "data/interim/president_general_polls.csv", "data/interim/president_national_poll_days.csv", "data/interim/president_poll_coverage.csv", "src/collect/pres_polls_crosscheck.py"] },
        { id: "DA-6", title: "Primary polls, results and rules", kind: "story", phase: "p3", needs: ["PP-1"],
          why: "The primaries track can't start without them.",
          details: [
            "Past cycles: national and state primary polls, results by state and date, and delegate rules.",
            "2028: a source for primary polls, checked for coverage.",
            "The 2028 calendar is not set. Collect it when each party publishes it.",
            "The Downballot's primary and filing-deadline calendars cover 2018 to 2026 and will carry 2028 once it is set. It has no presidential primary polls or state results.",
            "Sources found at PP-2 (2026-11-23), not yet collected. Polls: archived HuffPost Pollster files for 2012 and 2016 (CC BY-NC-SA); pollster.com pages for 2008, only partly captured in the archive, licence not confirmed; 538's pollster-ratings polls for 2000 to 2016 (CC BY, top two candidates only); Wikipedia's polling pages (CC BY-SA). Results: the FEC's *Federal Elections* spreadsheets for 2004 to 2020 (dates included, caucuses left out); earlier years as PDFs (1984 to 1992 scanned, 2000 a PDF) and a 1996 spreadsheet not yet opened; Wikipedia for the rest. Caucus figures need a field saying what they measure. Delegate rules and counts by contest: the Green Papers, listed for 2008 to 2024 and opened for 2016 and 2024 only; it does not give each state's Republican thresholds. No licence is stated. The maintainer was asked about reuse on 2026-11-23 and replied by 2026-11-24 that the data may be used; the question of offering it for download here went unanswered, so it is handled like Gary Jacobson's file: raw pages stay out of the repo (the git-ignored linked store, with a committed manifest, backed up off-repo), the Green Papers are credited by name and linked, and tables derived from the pages are committed. The live site's 2008 and 2012 pages no longer load (checked 2026-11-24); those cycles come from the Internet Archive's copies. Withdrawal dates: no dataset; Wikipedia's candidate lists.",
            "538's hypothetical flag is not used to filter primary polls (checked 2026-11-23). 538 never documented the column. Its polls policy (abcnews.com/538/538s-polls-policy-faqs/story?id=104489193) counts a matchup as hypothetical until every candidate has declared and is on the ballot, and FiftyPlusOne's readme, written by former 538 staff, defines its column of the same name as false only when every candidate is confirmed on the ballot. A ballot test fails every national primary poll and every state poll taken before that state's ballot is set. In the archive, every 2024 national primary question is flagged, many 2020 ones are not, and a Vermont poll two weeks before its 2024 primary is flagged with both candidates on the ballot. Instead, every poll row carries the candidate's status on the poll's end date (running, exploratory, not yet declared, withdrawn, never in the race), and nothing is dropped at collection. Which statuses a usable question may contain is decided at PP-3 and PP-7, before any backtest; a ballot condition for state polls, once that state's ballot is set, is one option (it needs ballot dates by state). A strict rule, every named candidate declared and still running, keeps no questions from more than a year before the first contest in any cycle from 2012 to 2024 (checked 2026-11-23): that is the window a 2028 forecast works in through 2027. Sitting presidents count as undeclared until their formal announcements.",
            "2028 polls, decided 2026-11-24: Wikipedia is the main source and VoteHub the cross-check. Wikipedia's nationwide and statewide 2028 primary polling pages (CC BY-SA) hold about 163 Democratic and 145 Republican national rows and about 45 and 39 state rows (checked 2026-11-24; rows, not polls, as some polls ask more than one question), and their revision history lets the poll list be rebuilt as of any date, as the 2008 polls were. VoteHub's API (no key; licence reportedly CC BY, to be confirmed) has 112 Democratic and 79 Republican national polls and no state polls; it carries population, sponsor, partisan and internal flags and a link to each poll, and is matched to the Wikipedia rows poll by poll to catch parsing errors. VoteHub stopped tracking the generic ballot and approval in mid-2026, so it is not relied on alone. Pollsters are monitored by hand only to fill a specific gap (such as an early-state poll neither source has), each figure with its link. FiftyPlusOne is out: its API costs $100 a month, and its GPL forecast repository does not help. A free source that appears later (a 538 successor, say) is added as a further cross-check.",
            "Collected 2026-11-24 (PRs #81 to #88), for the open contests from 2008 to 2024 that PP-2 set as the backtest. Polls: 2008 from Wikipedia's page histories, 2012 and 2016 from the HuffPost Pollster files, 2020 and 2024 from 538; every row carries the candidate's status on the poll's end date. Results by state and date: the FEC for 2008 to 2020 primaries, the state election offices for 2024 primaries (Wikipedia where an office refuses scripted requests), Wikipedia for caucuses and party-run contests; each contest names its source, and caucus rows say what they count (votes, state delegate equivalents, county or precinct delegates and so on). Delegate rules and counts: The Green Papers for every state, party and cycle from 2008 to 2024 (selection method, eligibility, delegate count, threshold where a rule states one, events and dates, delegates won); the state totals add up to each convention's published size. Each FEC and state line is cross-checked against Wikipedia, and the 2008 and 2012 lines against The Green Papers' own counts.",
            "Reopened 2026-11-24 for TheGreenPapers.com's further data. Its webmaster's reply asked that the source be attributed as TheGreenPapers.com, and pointed to the site's downloads (a spreadsheet folder per cycle) and to its 2016 computation tables. Collected: the tables the 2016-2024 state pages already carried but DA-6 had not read (a statewide tally per contest, and by district or other unit the vote, qualifying vote and delegates of each delegate-winning candidate); from the downloads, the delegate count with soft totals and floor votes, the allocation breakdowns and the 2024 events with polling hours; and the 2016 tables with every candidate in every unit. The computation tables are not a public page, so their address stays out of the repo. Checks: every tally sums to its total; the spreadsheets' hard totals and allocation totals equal the pages'; the 2016 full tables agree with the pages' shorter ones; every results line from 2016 to 2024 is now cross-checked against the statewide tally. The site's tally heads Maine Democrats' 2016 caucus figures state convention delegates, and Wyoming Democrats' 2016 figures state convention delegates elected at county caucuses; both are reported, not relabelled (DA-6 left those labels as they are). Whether 2020 and 2024 have computation tables with every candidate is a question for the site.",
            "Open after collection: the 2012 Democratic caucuses (Obama unopposed; The Green Papers have counts for most) and Texas Democrats' 2008 caucuses are not collected. New Jersey's and Pennsylvania's 2024 files lack uncommitted and write-in lines. Four caucuses say too little to name what they count (North Dakota Democrats 2008, American Samoa Republicans 2012, Maine Democrats 2016, Guam Democrats 2024). The FEC and Wikipedia disagree on Ohio Republicans 2008 and Georgia Democrats 2020, and The Green Papers' labels disagree with ours on Idaho Democrats 2008, Maine Republicans 2008 and 2012, and Colorado Republicans 2008. Republican qualifying thresholds are filled for only 27 to 39 percent of contests per cycle (many are winner-take-all or unbound and state none). VoteHub's licence is still to be confirmed. Polls for 2000 and 2004, which PP-2 left possible on weaker polls, are not collected. The 2028 calendar waits for the parties."
          ],
          refs: ["src/collect/primary_polls.py", "src/collect/primary_results.py", "src/collect/primary_results_states.py",
                 "src/collect/primary_results_wiki.py", "src/collect/greenpapers.py", "DATA.md"],
          checklist: [
            { id: "a", text: "Past primary polls collected" },
            { id: "b", text: "Past results by state and date collected" },
            { id: "c", text: "Delegate rules by party and cycle" },
            { id: "d", text: "2028 poll source chosen" },
            { id: "e", text: "TheGreenPapers.com's vote and delegate tables, downloads and 2016 computation tables collected" }
          ] },
        { id: "DA-7", title: "Map type by state and cycle", kind: "story", phase: "p4", optional: true,
          why: "Tests whether the state shock or the wave response is larger under partisan maps.",
          details: [
            "Who drew each congressional map: a legislature, a commission or a court.",
            "Manual work, checked by hand."
          ],
          refs: ["src/postmortem/state_error.py"] },
        { id: "DA-8", title: "Sources and licences kept current", kind: "story", phase: "any",
          why: "The data catalogue is public, and derived data carries a licence.",
          details: [
            "Each new source goes into DATA.md with its licence before its data is committed.",
            "Sources whose terms ask that whole tables not be reproduced follow the store-and-link rule (OP-8): raw copies gitignored, derived tables committed, the site linking to the source."
          ],
          refs: ["DATA.md", "LICENSE-DATA.md"] },
        { id: "DA-9", title: "Candidate favourability in past presidential elections", kind: "story", phase: "p4", needs: ["DA-5"],
          why: "A lead that comes with a shift in how a candidate is seen may last longer than one that does not.",
          details: [
            "Added 2026-11-20 from the EC-2 plan. Collect favourable and unfavourable ratings of both nominees over each campaign, for as many past elections as have them.",
            "Then test, beside the sitting president's approval, whether a polling lead or deficit that moves with these ratings is more durable (`ELECTORAL_COLLEGE.md`, section 11, stage 3).",
            "Sources and how far back they go are not yet known. Each one goes through DA-8 before its data is committed.",
            "Started 2026-12-01. Stage 3 had already run: no part of a month's poll movement reverts, with or without approval, so a favourability version was unlikely to pay. Decided by the owner before looking: scout first, and register the test only if at least 8 of the 11 elections from 1980 to 2020 have both nominees' favourability within the 30 days before 150, 100 and 60 days out.",
            "Parked 2026-12-01 by that bar. A read-only search verified 6 of 11 (2000 to 2020: HuffPost Pollster's archived charts, PollingReport.com and RealClearPolitics). 1980 to 1996 have no public dated source; the readings sit in Roper iPoll, which is subscription-only and bars redistributing compiled data. Nothing was collected. Details in `ELECTORAL_COLLEGE.md`, section 11."
          ],
          parked: { since: "2026-12-01", revisit: "2027-03",
            why: "Only 6 of the 11 elections from 1980 to 2020 have dated favourability for both nominees in public sources; the bar set beforehand was 8.",
            unblock: "A public, dated dataset of both nominees' favourability over the campaign, reaching back to 1996 or earlier (two more elections clear the bar), or access to Roper iPoll on terms that allow derived tables." },
          checklist: [
            { id: "a", text: "Sources and coverage found" },
            { id: "b", text: "Collected" },
            { id: "c", text: "Tested against the durability of leads" }
          ] },
        { id: "DA-10", title: "Pollster quality tiers from 2026", kind: "story", phase: "p2", needs: ["SC-1"],
          why: "538 stopped rating pollsters in 2025, and its ratings moved a lot from 2020 to 2024, so the 2028 model may need ratings of its own.",
          details: [
            "Added 2026-11-21 from EC-2's pollster-quality test, which passed in 2024 and was deferred (`ELECTORAL_COLLEGE.md`, section 11).",
            "Build quality tiers for the firms that polled 2026's Senate, governor and House races, from their accuracy against the final results, and check them against 538's last ratings where both exist.",
            "Disclosed 2026-12-21: a review for SC-4 computed 2026 district-poll misses by sponsor group, with three pollsters named, before this card's method was written. No accuracy by pollster was computed.",
            "Then, if a 2028 rater is found, compare the two. Whichever is used goes through the pollster-quality test's rule again, written down first; 2024 is not used a second time.",
            "An idea from SC-5 (2026-12-23), for the method: did firms that took up newer fixes, such as weighting by recalled vote, miss by more in 2026 than those that did not? It is written down with the rest before any accuracy by firm is read."
          ],
          checklist: [
            { id: "a", text: "Method for the tiers written down before the results are read" },
            { id: "b", text: "Tiers built from 2026" },
            { id: "c", text: "Checked against 538's September 2024 ratings" }
          ] },
        { id: "DA-11", title: "State demographics by election year", kind: "story", phase: "p4",
          why: "EC-5 asks whether demographics explain state polling errors that move together, and each election has to be tested on its own demographics.",
          details: [
            "Split out of DA-4 on 2026-11-21, as DA-5 was split out of DA-1. The electoral college track needs only the state half, and the question it answers is already settled on EC-5, so it does not wait for DA-1 or the brainstorm.",
            "For the 50 states and DC in each presidential year from 2000 to 2020: education, race and ethnicity, age, and the share of white adults without a degree. 2024 can be collected with them, but it enters no test before the design freeze (EC-9).",
            "To confirm first: the sources and their coverage. The likely ones are the Census Bureau's yearly survey from 2005 and the 2000 census, and 2004 may have to be filled in between the two.",
            "Also to check first: whether a pull this small needs the Census API key. If it does, the key is free and you create it.",
            "The Downballot's state tables are one 2015-19 snapshot. They stay as a cross-check, not the source.",
            "District demographics on the lines in force stay with DA-4. Each source goes through DA-8 before its data is committed.",
            "Added 2026-11-21: median household income is collected with them, because EC-5's third candidate (similarity between states) uses it. The key is needed for every data query.",
            "Decided 2026-11-21. Everything comes from the Census Bureau's API: the 2000 census long form, the yearly survey's published tables from 2005, and for 2004 our own tabulation of that year's survey microdata. Race is a share of the total population and education a share of adults 25 and over. Each election uses the year before it, the latest published before its 7-day forecast; the election's own year is kept for a comparison that decides nothing. There are no standard tables for 2020, so 2020 uses 2019 either way.",
            "Open: urban and rural share, which EC-5's third candidate also uses. The Census Bureau counts it at each census and changed the definition in 2020; its yearly survey also reports it (the API has 2005 to 2021), on the previous census's urban areas; neither has a suburban class. (Corrected 2026-11-21: this line first said only at each census.)",
            "Decided 2026-11-21: rural share comes from the census in force at each election (2000 for 2000 to 2008, 2010 for 2012 to 2020, 2020 for 2024 and 2028), so each election's states are measured one way and the scored elections never meet the 2020 definition. It has no urban against suburban split; whether The Downballot's urban share stays beside it is for EC-5's pre-registration."
          ],
          checklist: [
            { id: "a", text: "Sources and coverage confirmed for 2000 to 2020" },
            { id: "b", text: "Collector written" },
            { id: "c", text: "State table by election year built, and checked against the 2015-19 snapshot" },
            { id: "d", text: "DATA.md updated" }
          ] },
        { id: "DA-12", title: "2026 House vote, national and by district", kind: "story", phase: "p1",
          why: "After the 2026 general the single-race paths have no 2026 House vote to use: House specials and off-cycle governors fall back to 2024's, and the Senate branch stops. The Minnesota Senate special on November 2, 2027 needs it.",
          details: [
            "Added 2026-11-26 after SP-3.",
            "Add the 2026 national House vote to `data/interim/house_national_vote.csv` once the counts are certified (usually December), not before.",
            "Add the 2026 district results, with vote counts if a source has them, for a state's House-vote lean after a midterm (SP-3's lean). Report uncontested seats beside each state's figure.",
            "Keep 2026 out of the environment estimator's training (`fundamentals_dataset.csv`, `environment.py`) until it is decided on its own. Adding 2026 there refits every off-cycle forecast.",
            "Check every script that reads the national vote file (`backtest_asof.py`, `bias_confidence.py`, `house_structure.py`, `fundamentals.py`) for anything that would pick up 2026 when rerun. `check_frozen.py` must still pass.",
            "When done, the single-race paths use the 2026 vote after November 3, 2026, and the House paths' fallback to 2024 goes away."
          ],
          checklist: [
            { id: "a", text: "2026 national House vote added from certified counts" },
            { id: "b", text: "2026 district results added, with uncontested seats marked" },
            { id: "c", text: "2026 kept out of the estimator's training; every reader of the file checked" },
            { id: "d", text: "Single-race paths run on a date after November 2026; DATA.md updated" }
          ] },
        { id: "DA-13", title: "State presidential polls before 2004: what exists", kind: "story", phase: "p4",
          why: "The assembled electoral college model is scored on four elections because whole-campaign state polls start in 2004. Earlier elections would be out of sample for a design built on 2004 to 2020, and would not touch the 2024 holdout.",
          details: [
            "Added 2026-11-27. An availability check first: sources, coverage and terms only. No poll file is fetched and no result is read, as in PP-2's check.",
            "In the repo now: whole campaigns from 2004; for 2000 only the final 60 days (538's late-polls file, which starts in 1998); nothing earlier. State results go back to 1828 and national polls to 1952.",
            "Leads to check, none verified: academic collections of state polls (DeSart and Holbrook's September polls from 1992 on; Cohen's for 1996), which would mean asking the authors; the Roper Center's archive, which needs a subscription; archived poll-listing sites for 1996 and 2000. The whole 2000 campaign counts as much as the earlier years. A first search on 2026-11-27 found no public file of state polls for 1972 to 1996.",
            "Also to list: what else the older years lack. The state demographics start in 2000 and Maine's and Nebraska's district results in 1996, so older elections could test single features (the pull toward a state's prior, the even shift to the national figure, memory in heavily polled states, a plain poll average as a benchmark), not the assembled model.",
            "If enough exists: a collection card, and a backtest written into `ELECTORAL_COLLEGE.md` before any older poll is loaded: the features, the years, the score, and whether a result may change the design before the freeze (EC-9) or is only reported there. A feature that claims to be recent is not fairly tested on older elections.",
            "Each source goes through DA-8 before its data is committed. A file sent by an author stays out of the repo and is cited by name.",
            "Started 2026-12-01. Decided by the owner before the search: a collection is worth a card only if at least 3 elections before 2004 qualify, an election qualifying if its final 30 days have at least 15 polls across its 10 closest states or polls in at least 15 states. Author-held collections were listed, not asked for.",
            "Parked 2026-12-01 by that bar. 2000 qualifies from the repo (335 state polls in 49 states in its final 30 days). 1972 to 1996 found none: at most 7 polls in the 10 closest states and 11 states (1988). Almost all of it sits in the Roper Center's archive, whose terms bar redistribution. Pooled ABC News and Washington Post surveys of 48 or 50 states in 1984 and 1988 were not counted as separate polls. Details in `ELECTORAL_COLLEGE.md`, section 11."
          ],
          parked: { since: "2026-12-01", revisit: "2027-03",
            why: "Only 1 of the 3 elections needed before 2004 has enough state polls in public sources (2000); 1972 to 1996 sit almost entirely in the Roper Center's archive.",
            unblock: "A public file of dated state presidential polls for 1972 to 1996, or ICPSR or Roper access on terms that allow derived tables." },
          checklist: [
            { id: "a", text: "Sources, coverage and terms listed" },
            { id: "b", text: "Decided: collect, ask the authors, or stop" }
          ] },
        { id: "DA-14", title: "Campaign money for primary candidates", kind: "story", phase: "p4",
          why: "Whether a candidate leaves the race surely depends on money: what they raise, what they have left, and whether they fund themselves. PP-7's exit rule has none of it.",
          details: [
            "Added 2026-12-02 at the owner's request, from PP-7's check: the exit rule rests mostly on the national polling average, and leaves too few early exits in a crowded field (2016 R). PP-7 stays in progress until this is tried.",
            "Source: the FEC's filings for each candidate's principal campaign committee (quarterly before the election year, monthly in it): receipts, spending, cash on hand, debts, and the candidate's own loans and contributions. Public records; check the FEC's terms and the API's limits under DA-8 before anything is committed.",
            "For the seven open contests (2008 to 2024), every candidate in the state model's field. Dated as known: a filing counts from the day it was filed, not the end of its period, so a forecast date sees only what had been published by then.",
            "Then, in PP-7: one or two money inputs to the exit rule, written into PRIMARIES.md and agreed before any fit, and the exit rule's check (C4) rerun beside the first. A change to the rule is the owner's call on that comparison.",
            "From 2026-12-18 the money inputs are written and fitted under PP-15, beside endorsements (the owner's call). DA-14 comes before PP-15."
          ],
          checklist: [
            { id: "a", text: "Source, coverage and terms checked" },
            { id: "b", text: "Filings collected for the seven open contests, dated as filed" },
            { id: "c", text: "Money inputs written and agreed for PP-7" }
          ],
          refs: ["PRIMARIES.md", "src/model/primary_nomination.py", "DATA.md"] }
      ]
    },

    {
      id: "site", code: "SI", name: "Site: 2026 archive and 2028 preview", short: "Site",
      goal: "Fold 2026 into a compact archive with its scorecard, and turn the front page toward 2028.",
      doneWhen: "The landing page says what the site is and features whatever is live. The 2026 forecast and scorecard sit in one archived section, with old links intact. The model page shows each model and how it was tested.",
      deadline: "",
      cards: [
        { id: "SI-1", title: "Name, address and structure", kind: "decision", phase: "p2",
          why: "The site and the repo are both named for 2026.",
          details: [
            "Decide whether 2028 gets a new address, a new repo, or a section of this one.",
            "Old links to the 2026 forecast should keep working.",
            "Decide the top-level sections: 2028 preview, development results, 2026 archive, election data.",
            "Plan for a repeating cycle: forecast, scorecard, post-mortem, then archive. The 2030 midterms follow 2028, so the structure should take one archived section per election without a redesign.",
            "Decided 2026-11-20, structure and address. One site and one repo; 2028 is a section of it, not a new site. The name is still to be chosen, and the rename is a separate, later step: GitHub redirects the old repo address and the old subdomain can stay attached beside the new one, so nothing in the layout waits for it.",
            "Addresses. Each election gets its year once and keeps it: `/2026/` (opens on the scorecard) and `/2026/forecast/` (the locked forecast); `/2027/` for the Kentucky, Louisiana and Mississippi governor races; `/2028/` for the current cycle, with `/2028/primaries/` the first part to go live. Beside them: `/` the landing page, `/model/`, `/history/` (election data, unchanged) and `/specials/<race>/`. When a cycle ends only its label in the navigation moves, from current to the row of past elections.",
            "A cycle's section has three states: coming (a preview image, a note and the dates); poll averages only, from the day polls are collected or candidates declare; and the forecast, once its model is frozen. No probabilities appear before the freeze.",
            "Landing page: what the site is and does; the live item featured (today the scorecard, next the primaries); an optional callout for a special election, with an end date; links to the model, the election data and past elections. The top row on every page: Home, 2028, Model, Election data, and past elections by year.",
            "Footer on every page: a line naming the author and saying the site is a hobby, the author's one-line disclaimer, and links to the author's LinkedIn, GitHub and X profiles.",
            "Old links. The forecast's tab links (`/#senate`, `/#scorecard` and the rest) are forwarded by a short script on the landing page, because a server never sees what follows `#`. `/data/*` moves to `/2026/data/*` behind a redirect rule, to be checked on a preview build. `/history/*` and `/og.png` stay put. Links inside the site are relative, so the rename only swaps the hostname.",
            "Order of work: (1) shared header and footer, the landing page at `/`, and today's page moved whole to `/2026/forecast/` with its tabs (SI-6, SI-3); (2) the `/2028/` page and a first model page (SI-3, SI-5); (3) once the scorecard is final, 2026 split into its two pages with the post-mortem (SI-2, SI-4); (4) the rename, whenever the name is chosen (SI-9).",
            "2026-11-22: the name and the rename moved to their own card, SI-9, so this card covers the structure and the addresses only. Within a phase the cards are listed in the order of work, and what each one needs follows that order.",
            "Reopened 2026-12-01 by the project owner, on one point: the model page. One page at `/model/` with a section per model turned out too long, and too easy to get lost on. It becomes a page for each model under a main page (SI-11). Every other address decided here stands."
          ] },
        { id: "SI-6", title: "Split the template and the build", kind: "story", phase: "p2", needs: ["SI-1"],
          why: "The site is one large template built for one election.",
          details: [
            "Split it so the archive, the preview and each model page build separately.",
            "Build the archive to scale: each election is one unit holding its locked forecast, scorecard and post-mortem.",
            "Folding in the next election should mean adding its data, not writing a new template. 2026 is the first unit, then 2028, then the 2030 midterms.",
            "Keep the checks that the archived forecast matches the final.",
            "Decided at SI-1: every page shares one header and one footer (the forecast page and the data pages each have their own today). The featured item, the callout and the list of elections come from one small settings file. Each election is a folder under its year.",
            "First step: the landing page at `/` and today's page moved whole to `/2026/forecast/`. The build script changes in the same pull request, because the daily scorecard job rebuilds the committed `site/` folder; a scorecard pull request opened before that merge is closed, not merged.",
            "Decided 2026-11-22, what closes this card: the four items in the checklist. \"Adding the next election is data, not a new template\" cannot be shown with one election, so it carries to SI-2 as a constraint. Links to `/2028/` and `/model/` stay hidden in the top row until those pages exist, and `/2026/` opens on the scorecard tab until SI-2.",
            "Added 2026-11-22: a restyle in the same pull request. One stylesheet for every page; light mode by default, dark by the device's setting or a switch that is remembered; IBM Plex Sans, IBM's files unmodified; and a review of the chart colours for colour-blind readers and contrast, in both modes. Blue and red stay the parties, and amber never shares a chart with them."
          ],
          checklist: [
            { id: "a", text: "One entry point builds the landing page, the 2026 unit and the election data pages from one header, one footer and one settings file" },
            { id: "b", text: "Old links pass on a Cloudflare preview" },
            { id: "c", text: "The scorecard job runs clean on the new layout" },
            { id: "d", text: "One stylesheet with light and dark modes, the new font, and the colour review done" }
          ],
          refs: ["src/site/site.json", "src/site/shell.py", "src/site/landing.py", "src/site/template.html", "src/site/build.py", "src/site/history.py", "site/assets/site.css"] },
        { id: "SI-3", title: "2028 preview front page", kind: "story", phase: "p2", needs: ["SI-6"],
          why: "The landing page should say what is coming, not what is over.",
          details: [
            "What is being built and when: the tracks and the two deadlines.",
            "Key 2028 dates as they become known.",
            "The latest development results, each labeled as work in progress.",
            "No forecast numbers until a model is frozen.",
            "Decided at SI-1: this card is two pages. The landing page at `/` says what the site is, features the live item and carries the optional special-election callout. The dates, the deadlines and what is being built go on `/2028/`, which shows a preview image and a note until there is something to show.",
            "The scorecard numbers on the landing page come from the same build as the scorecard and carry its provisional label. The landing page gets its own link preview (title, description, image).",
            "Development results move to the model page (SI-5).",
            "Decided 2026-11-23: the landing page shows the scorecard's seat counts beside the forecast (polls + fundamentals, the scorecard tab's default), labelled provisional. `/2028/` gets a drawn preview image, which is also its link preview, and shows the May 2027 and May 2028 deadlines as the site's own targets. 2028 joins the top row now.",
            "Added 2026-11-23: `/2027/` in the same coming state, for the Kentucky, Louisiana and Mississippi governor races, and in the top row beside 2028. GV-6 fills it in once the governors model is frozen. Exact election dates go on only once checked against official sources.",
            "Added 2026-11-23 (revisited): the landing page's scorecard card carries a tile map of the 2026 Senate races, built from the same scorecard as the seat lines: each state's winner, states not up left pale, and upsets outlined as on the forecast page (won by the side the forecast gave under 50%). It uses the forecast page's tile layout and updates with the daily scorecard job."
          ],
          checklist: [
            { id: "a", text: "Layout sketched" },
            { id: "b", text: "Copy written" },
            { id: "c", text: "Live on the site" }
          ] },
        { id: "SI-5", title: "Development results pages", kind: "story", phase: "p2", needs: ["SI-6"],
          why: "Each model earns its place by showing its backtest.",
          details: [
            "One page per model as its backtest lands: governors, special elections, electoral college, primaries.",
            "Each shows the backtest table, what was estimated, and how sensitive the result is.",
            "Decided at SI-1: one model page at `/model/` with a section per model, in place of separate pages: House, Senate, governors, electoral college, primaries and special elections. Each section says what goes in, what is estimated, how it was tested, and where it stands (used in 2026, being reworked, in design).",
            "A first version comes with the new layout, from the 2026 method text and the backtests already run. No 2026 governor forecast appears before that design is frozen (GV-4), and the electoral college section is a placeholder until its design note (EC-1).",
            "Decided 2026-11-27, the design: each model is drawn two ways. A flow chart: what goes in, what the model does, what comes out, with each input beside the step that reads it. A timeline: the model through a campaign, with what it sees and what it does at each stage, ending at the lock and the scoring. The timeline describes the model in any cycle, not one year's run. Under both: how it was tested and where it stands.",
            "The timeline's first stage differs by model: the electoral college starts when both nominees are presumptive (before that the page shows the board, EC-8), the primaries when candidates announce, a special election at the vacancy.",
            "Built 2026-11-27: six sections. Every word and number is in `src/site/model.json`, copied by hand from the notes, so a change to a model is made in its note first and then there. The page carries no build date and the daily scorecard job leaves it alone. No forecast numbers from an unfrozen model, nothing from 2024 for the electoral college, and no 2026 governor figures.",
            "Left out for now (2026-11-27): the per-draw file for the electoral college, which `ELECTORAL_COLLEGE.md` section 15 points here. The design is not frozen and no chart on the page needs it yet.",
            "Reversed the same day (2026-11-27): the per-draw file is written and the electoral college section gets a what-if explorer over it, like the 2026 forecast page's. It shows 2020 a week out, the latest election the model has already been scored on. 2024 was asked for first and set aside because it is held out until the design freeze; it replaces 2020 once EC-9 has recorded its score, and 2028 replaces it when there is a forecast (SI-7). The draws are a replay of the run EC-7 scored, checked equal to it before anything was written (`ELECTORAL_COLLEGE.md`, section 18).",
            "2026-12-01: the one page is split into a page for each model (SI-11). The design agreed here, the flow chart and the timeline for each model, carries over unchanged, and so does the copy at the split."
          ],
          checklist: [
            { id: "a", text: "Layout agreed" },
            { id: "b", text: "All six sections written" },
            { id: "c", text: "Live, with Model in the top row" },
            { id: "d", text: "What-if explorer on the electoral college section (2020, a week out)" }
          ],
          refs: ["src/site/model.py", "src/site/model.json", "src/site/model_explorer.js", "site/assets/site.css", "data/processed/pres_draws_2020_7.json"] },
        { id: "SI-11", title: "A page for each model, and the two kinds of model", kind: "story", phase: "p2", needs: ["SI-5"],
          why: "The one model page runs to about 4,700 words in six sections, and it is too easy to get lost on it. Its words for the kinds of model are also 2026's, and the electoral college now has a second model of a different kind.",
          details: [
            "Opened 2026-12-01 by the project owner, reopening SI-1's decision of one model page.",
            "Decided 2026-12-01, the pages: a page for each model; a main models page that explains what the models have in common; and a page of its own for the Bayesian electoral college model in development (EC-10).",
            "Decided 2026-12-01, the kinds of model. There are two. The first is the kind used in 2026, carried forward under one name: it is common to every race, and it is the only kind run for the House, the Senate and governors. 2026 published three versions of it, for the House and Senate only; of those, polls and fundamentals becomes the headline, and polls only and bias-adjusted become reporting footnotes beside it. The second kind is the joint Bayesian model, which only the electoral college has, and it gets a name of its own. The kind gets the new name; the headline version needs none of its own and is simply the forecast.",
            "Decided 2026-12-01, the names: Stepwise for the first kind (so \"House Stepwise\" and so on for each race) and Joint for the second. Considered and set aside: Main and Joint (it would say which electoral college model the site publishes, which EC-10 leaves open); Classic and Dynamic (both models move with every poll); Chained, Collected, Assembled, Modular. To a statistical reader \"stepwise\" can mean stepwise regression, so the main page defines it in one sentence: a model built in steps, each tested alone.",
            "Decided 2026-12-01: the landing page's scorecard card drops its \"polls + fundamentals\" label. The archived 2026 page keeps its own words.",
            "Proposed, what does not change: the archived 2026 forecast page and its data files keep 2026's words, because they are the record of that forecast as locked (SI-1, SI-2). The design notes keep \"the assembled model\" and \"J\" and \"JF\", because their pre-registrations are records too; the note and the main page each carry one line saying which name is which.",
            "Confirmed by the owner 2026-12-01, the addresses and the three pull requests below (the split is PR #150, merged). Addresses: `/model/` is the main page, with `/model/house/`, `/model/senate/`, `/model/governors/`, `/model/electoral-college/`, `/model/primaries/` and `/model/specials/` beneath it, and the Joint model at `/model/electoral-college/joint/` Old links to a section (`/model/#senate`) are forwarded by a short script on the main page, as SI-1 did for the 2026 tabs. The explorer's saved draws stay at `/model/data/`.",
            "Decided 2026-12-01: on the model pages the electoral college model is named \"President\", at `/model/president/`, because the presidency is what a reader wants; its page says that both the popular vote and the electoral college are forecast. The Joint page moves with it, to `/model/president/joint/`, and the two are \"President Stepwise\" and \"President Joint\". The old address redirects. Each model's kind is shown as a tag beside its status, not in its heading. The design note keeps its name. The 2028 page's track follows (decided the same day): it is \"President\" too.",
            "Proposed: finding your way. Every model page carries a row of links to all the models with the current one marked, a short list of what is on the page, and a link back to the main page. Splitting the page does not give these by itself.",
            "Proposed: what moves up to the main page. The order of work (designed, tested on past elections, frozen, locked before the election, scored afterwards, never revised); the shape the models of the first kind share (a starting point, polls, a blend, a simulation) and what each puts out (a margin, a range, a chance); how to read a model page; the rules of testing; the status labels; the two kinds and their names; and the national environment, which the House and Senate pages now each describe in the same words. The governors page points to it with fewer inputs, and special elections and odd-year governor races estimate it another way, with no generic ballot; those pages keep their own account and link to the shared one.",
            "Proposed: the Joint model's page says what the model is, how it differs from the other electoral college model, how it was tested and where it stands. It carries the 2008 to 2020 backtest figures, copied from section 23 of `ELECTORAL_COLLEGE.md`, as the electoral college page already does for an unfrozen design; nothing from 2024 and no 2028 numbers; and it says plainly that which model the site publishes is not decided (EC-10). The electoral college page's line that a second model \"is to be built\" is brought up to date.",
            "Proposed: three pull requests. (1) The split with the copy unchanged: each new page's text is checked against its old section, and a rebuild gives the same bytes, so the daily scorecard job keeps leaving these pages alone; a scorecard pull request open across the merge is closed and rerun, as at SI-6. (2) The main page's copy and the new names, which move and reword copy the owner approved, so the owner reads it first. (3) The Joint model's page.",
            "With this, item a of SI-10 (one page or separate pages) is decided ahead of the freeze. The Gallup discussion still waits for it.",
            "Note, 2026-12-03 (the owner): the Joint model's page no longer draws a flow chart, because the model has no order of steps and the chart, the same kind as the Stepwise page's, misled. It draws the model as one box with the data beside the part it bears on, then how it is fitted (NumPyro, JAX, NUTS and the checks, with a sketch of the sampler, labelled as a sketch), then how it differs from the Stepwise model: both end in simulated elections, but the Stepwise model's draw only the errors around fixed numbers, while each Joint draw is a new setting of everything, the sizes of the errors included. The President Stepwise page carries that comparison in short, with a link. Reviewed by the Neon agent for accuracy and readability before the pull request; its findings were applied."
          ],
          checklist: [
            { id: "a", text: "Names of the two kinds of model settled" },
            { id: "b", text: "The split live: a page for each model under the main page, old links forwarded, copy unchanged" },
            { id: "c", text: "The main page's copy and the new names approved and live" },
            { id: "d", text: "The Joint model's page live" }
          ],
          refs: ["src/site/model.py", "src/site/model.json", "src/site/anatomy.py", "src/site/landing.py", "src/site/site.json", "site/assets/site.css", "ELECTORAL_COLLEGE.md"] },
        { id: "SI-12", title: "Fit charts on the model pages", kind: "story", phase: "p2", needs: ["SI-11"],
          why: "A model page says how a model was tested, but not what its forecasts looked like in the elections it was tested on. A chart of past runs set against the results shows that at a glance.",
          details: [
            "Asked for by the project owner on 2026-12-02, after a chart made for PP-14 (daily nomination odds in four past contests). Every model page under `/model/` shows fit charts for a few past elections: the model's forecast set against what happened.",
            "The template, from PP-14: small multiples, one per contest, each showing every day's chance of a pledged majority for each candidate and for no majority, labelled at the line ends. That chart came from scratch scripts outside the repo; here its data is made by a committed script.",
            "Decided 2026-12-02, pages without a path through the campaign. Only the primaries have a forecast for every day, and President has one at four distances. The House, Senate, governor and special election backtests hold one forecast per race, made in the final weeks. Those pages get a snapshot chart now, labelled as one forecast per race and not a path through the campaign. Rerunning their backtests at several distances would give them a path; that is work for the model tracks, on a pre-registered card of its own, and is not part of this card.",
            "Decided 2026-12-02, designs not yet frozen. The primaries model and both President models are unfrozen, and their pages already carry 2008 to 2020 backtest figures. Their charts follow that precedent: shown now, marked as in development, and redrawn if the design changes. No 2028 number appears on any chart.",
            "Decided 2026-12-02, the format: SVG written by the site build (`src/site/`) into each page, from committed files, with values on hover and a table view. It follows the light and dark modes and adds no dependency to the build. The build runs no simulation and writes no date, so a rebuild gives the same bytes and the daily scorecard job keeps leaving these pages alone.",
            "Decided 2026-12-02, the labels. Each chart says how its numbers were fitted, and no more; how each design was chosen stays in the page's own text.",
            "Holdouts, as standing rules require: nothing from 2024 on either President page until EC-9 has recorded its score, when 2024 joins those charts. The House and Senate snapshots may include 2024, which is held out of the electoral college track only.",
            "Decided 2026-12-02, the primaries chart: the template, for 2008 D, 2016 R, 2016 D and 2020 D. A committed script replays `primary_nomination.simulate()` (seeded, so the same each run) for every day of each contest under the adopted taper (T), with the exit rule's values from run 4 and σ_d with the contest left out, as PP-14's check under T did (`PRIMARIES.md`, section 6). It writes a committed file. 2008 D, 2016 D and 2016 R are checked equal to the `_pp14` check files on the days they share before anything is drawn, as SI-5 did for the explorer's draws. 2020 D has no file of record to check against; its chart says so. Label: each race on values fitted without it.",
            "Decided 2026-12-02, the President charts: for 2008, 2012, 2016 and 2020, the chance the Democrat wins the electoral college at 100, 60, 30 and 7 days out, with the result marked. Stepwise from `pres_sim_asof.json` (last rewritten when the early fundamentals were adopted, 2026-11-29); Joint from `pres_joint_fade_asof.json` (JF), which has 2008 at 30 and 7 days only, so its 2008 panel shows two points. Label: every number fitted on earlier elections only.",
            "Decided 2026-12-02, the House and Senate snapshots: every race from 2004 to 2024 in `backtest_asof_races.csv` (polls and fundamentals), grouped by forecast chance and set against how often the Democrat won. Label: fitted as of each cycle on earlier cycles.",
            "Decided 2026-12-02, the governors snapshot: the same chart from the design of record (`govdesign_adopted`, `BACKTEST.md`), 2004 to 2024, the years the as-of backtest covers; the odd-year races in the first governor backtest (1998 to 2025) are a different design and stay out. The committed table's governor rows may be the baseline's, so the build first checks which design they hold; if needed, a committed rerun writes that design's rows, checked against `backtest_asof_govdesign_adopted_vs_baseline.json`. No 2026 governor figures. Label: fitted as of each cycle on earlier cycles.",
            "Decided 2026-12-02, the special elections snapshot: each race's forecast margin against its result, from the adopted design (Senate: `senate_specials_races.csv`), because these backtests are scored on margins. Label as `SPECIALS.md` states for each set of races.",
            "Decided 2026-12-02: one palette for candidates. Blue and red stay the parties (SI-6), so the candidates of one party get a palette of their own, checked for colour-blind readers in both modes."
          ],
          checklist: [
            { id: "a", text: "Card agreed: the charts, their data and their labels" },
            { id: "b", text: "The primaries' daily file written by a committed script, and checked equal to the `_pp14` check files where they exist" },
            { id: "c", text: "Primaries and President charts live, each with its provenance stated" },
            { id: "d", text: "House, Senate, governors and special elections snapshots live, each with its provenance stated" }
          ],
          refs: ["src/site/model.py", "src/site/model.json", "site/assets/site.css", "src/model/primary_nomination.py", "data/processed/pres_sim_asof.json", "data/processed/pres_joint_fade_asof.json", "data/processed/backtest_asof_races.csv", "PRIMARIES.md"] },
        { id: "SI-13", title: "Endorsements and money on the primaries model page", kind: "story", phase: "p4", needs: ["PP-15"],
          why: "The primaries model has no endorsement or money term, and its page does not say why. Three past races show the reason more plainly than the fit's numbers do.",
          details: [
            "Added 2026-12-18 at the owner's request, after PP-15: a section on the primaries model page, after \"How it was tested\", on what endorsements and money add to the polls.",
            "Text: PP-15's result, that no endorsement or money input passed the bar set before the fit, and three cases read from the committed tables. 2008 D: Kennedy's endorsement of Obama, a week before Super Tuesday. 2016 R: Rubio's lead in endorsements, Trump without any until after South Carolina. 2020 D: Clyburn's endorsement of Biden, three days before South Carolina.",
            "Chart: one panel per race, each main candidate's share of the field's endorsement points and their national polling average over time, with the key dates marked. Its data is written by a committed script from `primary_endorsements.csv` and `primary_avg_national.csv`, and the SVG by the site build, as SI-12's charts are.",
            "Label: the three races were chosen after the result, to illustrate it; they are not a test. The test is PP-15's (PRIMARIES.md, section 10)."
          ],
          checklist: [
            { id: "a", text: "Section and chart drafted and previewed" },
            { id: "b", text: "Published" }
          ],
          refs: ["PRIMARIES.md", "src/site/model.json", "src/site/fit_charts.py"] },
        { id: "SI-2", title: "Archive the 2026 forecast", kind: "story", phase: "p2", needs: ["SC-1", "SI-6"],
          why: "The forecast is history now and should read as a record, not a live page.",
          details: [
            "One compact section: the final forecast as locked, the scorecard and the post-mortem.",
            "The frozen forecast data is shown unchanged. The build already checks it against the final.",
            "Keep the lock label and timestamp.",
            "Trim the parts that only mattered before the election.",
            "Decided at SI-1: two pages. `/2026/` is the scorecard, with the post-mortem as its written part; `/2026/forecast/` is the locked forecast, condensed. The method tabs (how it works, polling bias, backtest, technical appendix, data) stay with the archived forecast: they are the record of the 2026 model as locked, and the model page will keep changing.",
            "Until the scorecard is final, today's page sits whole at `/2026/forecast/` and `/2026/` points at its scorecard tab.",
            "Carried from SI-6 (2026-11-22): folding in the next election should mean adding its data, not writing a new template. One election could not show that, so it is a constraint on this card's layout."
          ],
          checklist: [
            { id: "a", text: "Archive layout sketched" },
            { id: "b", text: "Forecast data verified identical to `data/final`" },
            { id: "c", text: "Scorecard marked final" },
            { id: "d", text: "Old links still load" }
          ],
          refs: ["src/site/build.py", "src/site/template.html", "data/final"] },
        { id: "SI-4", title: "2026 post-mortem page", kind: "story", phase: "p2", needs: ["SC-6", "SI-2"],
          why: "The lessons should be public and in plain terms.",
          details: [
            "What the forecast got right and wrong, drawn from the lessons list.",
            "Moved 2026-12-20 from SC-4 to SC-6: the page is written after the decisions on the lessons, from the list (`src/postmortem/LESSONS.md`) and those decisions.",
            "Final numbers only.",
            "Decided at SI-1: not a page of its own. It is the written part of the scorecard page at `/2026/`."
          ],
          refs: ["src/postmortem/README.md"] },
        { id: "SI-9", title: "The site's name and the rename", kind: "decision", phase: "any", base: "doing",
          why: "The site and the repo are both named for 2026, and the name should outlast one election.",
          details: [
            "Split out of SI-1 on 2026-11-22. The structure and the addresses were decided there; only the name was left open.",
            "Choose one name that lasts across cycles, then rename once: the repo and the site's subdomain.",
            "Nothing in the layout waits for this. GitHub redirects the old repo address, the old subdomain can stay attached beside the new one, and links inside the site are relative, so the rename only swaps the hostname.",
            "The places that carry the old name are listed in the audit of hardcoded 2026 values (OP-1).",
            "Decided 2026-11-23: the name is Early Returns, written that way in the header, page titles and link previews. The repo and the Cloudflare Worker are `earlyreturns`, and the site moves to `earlyreturns.vikramrai.com`. The old address stays up and redirects (301, same path) to the new one.",
            "Decided 2026-11-23: a logo and favicon come with the name. The mark is a race track with a check mark leaving the loop early: an early return out of a loop, a vote cast, and an election as a race. Two cuts of one design: the mark (two lanes and a staggered start) for the header and anything large, the favicon (a dashed infield only) for 16 to 32 px. One colour, the heading blue in light mode and a light grey in dark mode. Drafts in `design/logo/` (nine rounds); the chosen files, ready but not yet on the site, in `src/site/brand/`.",
            "Every place the old name and address appear is listed in `planning/si9-name-audit.md`, with the steps outside the repo in order: the repo rename, the new Worker and its custom domain, the redirect rule for the old address, and re-attaching the repo to Claude environments and scheduled tasks.",
            "Order: SI-3 first (its work also edits the landing page, `site.json` and the plan), then the rename, the logo and the favicon in one pass. The `earlyreturns` Worker is created once that pass is on `main` and the repo is renamed.",
            "Decided 2026-11-23 (SI-9 session): the existing Worker is renamed `earlyreturns` in the dashboard rather than replaced by a new one, because Workers Builds fails a build whose `wrangler.jsonc` name differs from the connected Worker's; the rename and the merge go together, and the old domain stays attached behind the redirect rule. Every page carries `og:site_name` \"Early Returns\"; page titles are unchanged."
          ],
          checklist: [
            { id: "a", text: "Name chosen", done: true },
            { id: "b", text: "Repo renamed" },
            { id: "c", text: "New subdomain attached" },
            { id: "d", text: "Old name replaced in the code and the site" },
            { id: "e", text: "Places carrying the old name audited", done: true },
            { id: "f", text: "Logo and favicon designed", done: true },
            { id: "g", text: "Logo and favicon on the site" },
            { id: "h", text: "Old address redirects to the new one" }
          ],
          refs: ["planning/si9-name-audit.md", "src/site/brand/README.md", "design/logo/", "planning/op1-hardcoded-2026-audit.md"] },
        { id: "SI-8", title: "Election data pages", kind: "story", phase: "p1", base: "doing",
          why: "The historical pages are built and need 2026 once it is final.",
          details: [
            "Built in November 2026: vote shares over time, approval and incumbency, states and regions, polling accuracy, off-cycle elections, and sources."
          ],
          checklist: [
            { id: "a", text: "Pages built and live", done: true },
            { id: "b", text: "Final 2026 results added" }
          ],
          refs: ["src/site/history.py", "DATA.md"] },
        { id: "SI-7", title: "2028 forecast pages", kind: "story", phase: "p5", needs: ["CM-10", "EC-9"],
          why: "The season needs pages for each office and for the map.",
          details: [
            "President and the electoral college map, Senate, House and governors.",
            "The what-if explorer extended to the electoral college.",
            "From SI-5 (2026-11-27): the per-draw file's format and writer exist (`pres_sim.py draws`; `ELECTORAL_COLLEGE.md`, section 18), and the model page already runs an explorer on a past election. The 2028 file is written here, in that format, once there is a forecast; the model page's explorer then moves to 2028 or links here.",
            "Under `/2028/` (SI-1).",
            "From EC-8 (2026-11-24): until both nominees are presumptive, `/2028/` shows the board before the nominees (section 17 of `ELECTORAL_COLLEGE.md`). The forecast replaces it then; the board's code is `board` and `board_data` in `src/site/landing.py`.",
            "From SC-5 (2026-12-23): a reader's tool that shows the forecast if the polls miss by a chosen amount, in place of a bias-adjusted version (CM-7)."
          ] },
        { id: "SI-10", title: "Model pages after the freeze", kind: "story", phase: "p5", needs: ["EC-9", "SI-5"],
          why: "Once the designs are frozen, the model page can say what was settled and why, at more length than a section allows.",
          details: [
            "Asked for by the project owner on 2026-11-29: a dedicated discussion, about two paragraphs, of what the end of Gallup's presidential approval series means for the models, with an anchor link to it from the appropriate page.",
            "What it covers: Gallup stopped publishing presidential approval in February 2026. The electoral college model's fundamentals read approval: Gallup to January 2025, then Reuters/Ipsos among adults plus 0.22 points, chosen over Economist/YouGov on a comparison with Gallup from 2017 to mid-2024 (`ELECTORAL_COLLEGE.md`, section 22). It is one source, and in 2025 it read about 1.2 points above Gallup. The other models that read approval (the House and Senate environment, governors, special elections) say what they use in its place.",
            "This may mean separate model pages in place of the one page's sections (SI-1 decided one page at `/model/`), organized with anchor links. Decided here, when the content is written.",
            "Not before the design freeze: the electoral college design can still change at EC-9, and the page carries nothing from an unfrozen model that it would have to take back.",
            "The same pages take the discussion the owner asked for on EC-9's card: how the model did at each distance from election day.",
            "2026-12-01: the choice between one page and separate pages is made ahead of the freeze, at SI-11: separate pages under a main page. What is left here is the content that waits for the freeze: the Gallup discussion and the discussion by distance from election day."
          ],
          checklist: [
            { id: "a", text: "One page or separate pages decided" },
            { id: "b", text: "The Gallup discussion written, with its anchor link" }
          ],
          refs: ["src/site/model.py", "src/site/model.json", "ELECTORAL_COLLEGE.md"] }
      ]
    },

    {
      id: "college", code: "EC", name: "Electoral college model", short: "Electoral college",
      goal: "A presidential forecast by state, simulated through to electoral votes.",
      doneWhen: "Backtested on 2008 to 2024, frozen by May 2028, and running on 2028 polls.",
      deadline: "May 2028",
      cards: [
        { id: "EC-1", title: "Design note", kind: "story", phase: "p2",
          why: "The presidential race is the one office the 2026 code has never forecast.",
          details: [
            "State margin from state lean, the national environment and state polls, as in the Senate model.",
            "Error layers: national, region and state. The statewide-poll factor is shared with Senate and governor races.",
            "Maine and Nebraska award some votes by district.",
            "Outputs: win probability, the electoral vote range, the tipping-point state, the chance that the popular vote and the electoral college split, and the chance of a tie.",
            "Written 2026-11-20: `ELECTORAL_COLLEGE.md`. It lists every feature and where it comes from, the model, the simulation, and the test.",
            "Decided the same day. The test is an as-of backtest at 100, 60, 30 and 7 days before each election, which needs the poll average as of any date (EC-2) first. 2024 is held out and scored once. The burn-in is two elections for this office, so 2008 is scored. Four targets are scored: state margins and winners, the popular vote, the electoral vote count, and the gap between the tipping-point state and the popular vote.",
            "The check against the lessons list moved to the design freeze (EC-9) on 2026-11-20: the list waits for the final scorecard, and the build (EC-2 to EC-6) does not. The adoption rule for this office was settled the same day (section 8 of the note): a candidate has to beat 19 in 20 of its own scrambled versions, clear simulation noise, and be better in at least three of the four scored elections; then 2024, once."
          ],
          checklist: [
            { id: "a", text: "Design note written" },
            { id: "b", text: "Open questions listed" },
            { id: "c", text: "Check against the lessons list: moved to EC-9", done: true }
          ] },
        { id: "EC-2", title: "Presidential poll average", kind: "story", phase: "p4", needs: ["EC-1", "DA-5"],
          why: "The Senate poll average needs to handle national and state presidential polls.",
          details: [
            "Recency, sample size, pollster effects and voter-population adjustments, as for the Senate.",
            "Check that pollster effects estimated on Senate and generic-ballot polls hold for presidential polls.",
            "Scope widened 2026-11-20: the average says how people would vote today, and the forecast needs election day. The evaluation plan is section 11 of `ELECTORAL_COLLEGE.md`: the nowcast itself, convention windows, reversion and trend, states with few polls, and how state and national numbers add up. Every adjustment is scored as forecast against nowcast.",
            "Decided the same day: only the forecast is published; it starts when both nominees are presumptive, so a test date near 150 days is added; third-party support is dropped and undecided voters are modelled; registered-voter polls are corrected to likely voters; 2024 stays out of every test (one exception since, the pollster-quality test below).",
            "Settled 2026-11-20. Adoption rule for these candidates: judged on the average over 150, 100 and 60 days, with 30 and 7 days not allowed to get worse; on the national series a candidate has to beat 19 in 20 versions with its feature shuffled between elections and be better in two thirds of them. The popular vote and the states come from one draw; letting national polls set the popular vote, with the difference spread over states by uncertainty and size, is a candidate against states-first.",
            "To collect first: convention dates, the date each nominee became presumptive (taken late when in doubt), and a 2020 national series. Candidate favourability is DA-9.",
            "Collected 2026-11-20: convention dates (1948 to 2028), the date each nominee became presumptive (1980 to 2020), and a 2020 national series built from the repo's polls. The rule for presumptive, confirmed the same day: the day news delegate counts gave a majority, the latest where sources differ; the forecast waits for a rival who is still contesting. Next is stage 1, the nowcast.",
            "Stage 1, closed 2026-11-21 (`src/model/pres_nowcast.py`; section 11 of the note): the score is how well the average predicts the next week's likely-voter polls, without the target's own firm. Eleven candidates in three rounds; none passes, so the nowcast is the Senate average's weighting, now fixed. Three candidates leaked the target's own firm; two were corrected (same-week house effects, the national trend) and neither passes corrected. The baseline clearly beats the latest poll and a plain mean of every poll, but not a mean of the latest five firms. The best memory depends on how fast the race moves (2008 disagrees with the other cycles), and thinly polled states are left to stage 4. Still open: the registered-voter lean, which the 2020 paired questions contradict. Next is stage 2, convention windows.",
            "Pollster quality, a separate test (2026-11-21): 538's ratings as they stood before each election, as a weight on each poll, fitted on 2016 and 2020 and run once on 2024 (the one use of 2024 in section 11). It passes at 7 days out in 2024 (gain 1.88, p 0.0085), though most of that is a small shared shift toward the Republican; it is worse at 60 days, and 538's last ratings are from September 2024. Ratings changed a lot from 2020 to 2024 (correlation 0.55), so it was deferred the same day: it returns when the 2028 ratings are known, or with the repo's own tiers (DA-10).",
            "Stage 2, closed 2026-11-21 (`src/model/pres_conventions.py`): convention windows on the national series, 1980 to 2020, scored against results. None of the three treatments passes (a fitted rise and fade, down-weighting the window, a wider range), so the forecast through the conventions is the nowcast. The fitted \"bump\" behaved like a lasting shift after the conventions rather than a bounce, which goes to stage 3. Next is stage 3, reversion and trend.",
            "Stage 3, closed 2026-11-21 (`src/model/pres_reversion.py`): six candidates under small-sample rules, scored against results on the national series. One passes, narrowly: the undecided break, which makes the forecast the raw margin (Democrat minus Republican, in points of all respondents) averaged like the nowcast. The anchor pull, the trend-survival model, durability and approval-linked reversion fail; trend episodes last no longer than shuffled noise. Still open: whether 2028 uses head-to-head or full-field questions for the undecided share. Next is stage 4, states with few polls.",
            "Stage 4, closed 2026-11-21 (`src/model/pres_thin_states.py`): states with no poll in the last 30 days, 2004 to 2020, scored against results. None of the three methods passes (the prior, the average swing, carrying the last poll forward), so thin states keep their own polls however old. On the selection question: unpolled states land further from their lean-based forecast, not closer, because lopsided states are where lean shifts most; and a thin state's 1 to 3 polls beat the prior only 43% of the time. Both point to blending polls with a prior that lets lean move, in the full model. Next is stage 5, the add-up.",
            "Stage 5, closed 2026-11-21 (`src/model/pres_addup.py`): scored at 30 and 7 days on each state's miss beyond the national forecast's miss (the user's score). The even shift passes: national polls set the popular vote and every state moves by the same amount to meet it, replacing section 4's states-first rule, provisionally until it is rerun after EC-4. Spreading the gap by uncertainty and scaling every state toward a tie fail; demographics moved to EC-5 and turnout shares to EC-6.",
            "All five stages are closed. Open items, in section 11 of the note: the registered-voter lean, the range refit, head-to-head or full-field questions for 2028, the deferred pollster-quality weight (DA-10), and the follow-ups on EC-4, EC-5 and EC-6, including stage 5's rerun.",
            "Stage 5's rerun, 2026-11-21, after EC-4 (`src/model/pres_addup.py rerun`; section 13 of the note): with EC-4's blended state estimates in place of each state's own polls, the even shift passes again (better in 4 of 5 elections, p 0.014), so its adoption no longer waits on EC-4."
          ],
          refs: ["src/model/pollavg.py", "src/model/pollster_effects.py"] },
        { id: "EC-3", title: "Presidential fundamentals", kind: "story", phase: "p4", needs: ["EC-1"],
          why: "Polls are thin early, and 2028 is an open seat.",
          details: [
            "Candidates: approval of the outgoing president, the economy, and time in office.",
            "There are few elections to fit on. Show the leave-one-out error and how far the choice of predictors moves the answer.",
            "Round 1, 2026-11-21 (`src/model/pres_fundamentals.py`; section 12 of the note): approval, an equal-weight index of six economic measures (income, GDP, unemployment, inflation, gas prices and the S&P), and a term-limited flag (the user's coding: 2028 counts like 2008 and 2016), shrunk toward approval alone. Alone, approval does most of the work (leave-one-out error about 6 to 7 points against 11 for a constant); a term-limited incumbent's party does a few points worse.",
            "Blended with the polls, the fundamentals cut the error by almost half early (better in 8 of 11 elections, beating every shuffle), but they are worse at 30 days, so under the rule they are not adopted and the national estimate stays polls-only. A weight on the fundamentals that falls faster near the election is the obvious next candidate, and would have to be declared as suggested by these results.",
            "Round 2, 2026-11-21: a fundamentals weight that falls as the election nears, with its rate fitted on earlier elections. The fit chose no decay in every election, so it was round 1 again and failed the same way. A fixed rate (the weight falling in proportion to days) would have passed every clause, but it was not what the fit chose, so it is only reported. EC-3 closes with the fundamentals reported and unused; that blend is a candidate to write down for the design freeze (EC-9) and test on 2024.",
            "Adopted 2026-11-29, in the review of November 2026 (section 22 of the note): that blend, with the fundamentals' weight falling in proportion to days, was written down again under the adoption rule of section 21, passed every gate, and was adopted by the project owner through the 2024 holdout. These results had suggested it, so the pass is not new evidence that the fundamentals help; 2024 is its one untouched test. The fundamentals now carry about three quarters of the national estimate at 150 days, half at 100, a tenth at 30 and under 2% at 7, and nothing on election day. The national range is refitted on the blended estimate's misses.",
            "Approval after Gallup (2026-11-29): Gallup stopped publishing presidential approval in February 2026. 2024 uses the Gallup readings in the 538 archive. From 2025 the series is Reuters/Ipsos among adults plus 0.22 points, chosen over Economist/YouGov on a comparison with Gallup from 2017 to mid-2024. It is one source, and in 2025 it read about 1.2 points above Gallup.",
            "Before EC-9 runs: the 2024 inputs are wired into the code, and the reassessment of the fundamentals and of the national range is placed in EC-9's rounds."
          ],
          refs: ["src/model/pres_fundamentals.py", "src/model/pres_early_fundamentals.py", "src/model/pres_fund_blend.py", "src/model/pres_approval_source.py"] },
        { id: "EC-4", title: "State prior and weight on polls", kind: "story", phase: "p4", needs: ["EC-1", "DA-5"],
          why: "Thinly polled states lean on the prior.",
          details: [
            "Lean from past presidential results.",
            "The weight on polls is estimated from history, as it was for the Senate.",
            "From EC-2's stage 4 (2026-11-21, in-sample, deciding nothing): the prior should never get zero weight. A state's own polls with only 1 to 3 recent polls beat the prior just 43% of the time, and a roughly even mix of polls and prior cut the error by about a third where polling was thin or light. The best weight moved between elections (0.2 in 2008 to 0.85 in 2020) and faded with 4 or more recent polls. So the weight should come from each side's uncertainty and grow with the number of recent polls, learned on earlier elections only (`ELECTORAL_COLLEGE.md`, section 11, stage 4).",
            "Also from stage 4: unpolled states land further from a lean-based prior, not closer, because lopsided states are where lean shifts most (toward the Democrat in 2008, the Republican in 2016). A prior that lets the lean move (a two-election trend, or demographics from DA-4) is a candidate, with a wider range for lopsided states.",
            "Carried from EC-2 (closed 2026-11-21): once this card's blended state estimates exist, rerun EC-2's stage 5 (the add-up, `src/model/pres_addup.py`) with its pre-registration unchanged. Its adoption of the even shift is provisional until then, because the blend itself moves the states' sum toward the national estimate.",
            "Human gate (added 2026-11-21): once this card's pre-registration is drafted, and before its first run, stop and prompt the project owner for an off-tracker review. Nothing on this card is run until the owner says that review is done.",
            "Run 2026-11-21, after the owner's review (`src/model/pres_prior.py`; section 13 of the note). One round on 2004 to 2020 at 30 and 7 days, scored on how well each state is placed against the nation, with every number fitted on earlier elections only (2000's late polls are used for fitting). The note says first how little of the test is blind: EC-2's stage 4 and an off-tracker search by another agent (the overfitting challenge), read before the draft, had both scored these elections.",
            "A fixed weight passes: every polled state is pulled 10% to 29% of the way toward its prior (the national estimate plus last election's lean) at 30 and 7 days, and more earlier in the campaign. It is better in all five elections. Two flags sent it to the project owner: it is slightly worse in close states, and the overfitting challenge had already scored the idea on 2012 to 2020. The owner adopted it provisionally until 2024 is scored at the design freeze (EC-9).",
            "A weight that grows with the number of polls fails: it does no better than the fixed weight and beats only 88.5% of its shuffled versions. A prior with a fitted slope on lean, with or without the lean before, is worse in every election, so the prior keeps last election's lean as it is. The gain is where polling is thin and in lopsided states. The wider range for lopsided states is left to the assembly.",
            "Stage 5's rerun followed the same day and the even shift passes again. Carried to EC-9: the fixed weight's one untouched test on 2024, and a version with no pull in close states, suggested by these results. The demographic term from the overfitting challenge waits for EC-5 and DA-4."
          ],
          checklist: [
            { id: "a", text: "Off-tracker review: owner prompted after the pre-registration is drafted, before the first run" }
          ],
          refs: ["src/model/pres_prior.py"] },
        { id: "EC-5", title: "How state errors move together", kind: "story", phase: "p4", needs: ["EC-1", "DA-5", "DA-11"],
          why: "The electoral college is decided by correlated misses in a handful of states.",
          details: [
            "Estimate national, regional and state-level components from past presidential polling misses.",
            "Test demographic similarity between states against plain regions.",
            "At most three candidates, judged by the rule in `ELECTORAL_COLLEGE.md`, section 8. The baseline they have to beat already has regions and a tilt by lean.",
            "Moved here from EC-2's stage 5 on 2026-11-21: do demographics (age, race, education) explain state polling errors that move together, as in 2016, apart from any national miss? 2016's state errors were correlated across states without the national polls missing, so this is about how state errors co-move, not about reconciling state and national polls. Needs DA-4, so each election is tested on its own demographics rather than one late-2010s snapshot.",
            "Changed 2026-11-21: this card now needs DA-11, the state demographics by election year split out of DA-4, in place of DA-4. The demographic term from the overfitting challenge (EC-4) is tested here, with its size allowed to differ by election.",
            "Changed 2026-11-21: the card's ref is the new `src/model/pres_errors.py`, written for this test. `error_structure.py` is the Senate and governor structure and is not touched. The pre-registration is section 14 of the note.",
            "Round 1, run 2026-11-21 (section 14 of the note): a degree draw fails; a draw on the white share without a degree passes (4 of 4) and is adopted provisionally until the design freeze (EC-9), its pass flagged because the overfitting challenge had scored that feature; similarity between states in place of regions passes the rule but a diagnostic after the run shows it widens demographically unusual states against the rest, so the user authorized a second round against a spread-matched control (2026-11-22) rather than waiting for EC-9. The challenge's fixed-sign term passed its reported clauses and goes to EC-9.",
            "Round 2, run 2026-11-22: similarity beat a control given its own pattern of spreads and the baseline's correlations (gain 2.45 in log density, 3 of 4 elections, above the shuffle and planted-noise thresholds; the gain is concentrated in 2016). The user confirmed it provisionally until EC-9. EC-5's structure: similarity on six by-year measures in place of regions, the tilt by lean, and the white-without-a-degree draw. Spread alone was worth 0.83 and goes to the assembly as evidence for a wider range in unusual states; the challenge's signed term and its overlap with 2016 go to EC-9."
          ],
          refs: ["src/model/pres_errors.py"] },
        { id: "EC-6", title: "Simulation and outputs", kind: "story", phase: "p4", needs: ["EC-4", "EC-5"],
          why: "State odds only become a forecast once they are added up to 270.",
          details: [
            "538 electoral votes, 270 to win.",
            "Maine's and Nebraska's districts are simulated as their own races.",
            "A 269 to 269 tie is reported as its own outcome.",
            "Turnout by state (raised at EC-2's stage 5, 2026-11-21): the popular vote adds states up by their share of the previous election's vote, so differential turnout is invisible. In 2004 to 2020 that put the popular vote 0.1 to 0.2 points off. A forecast of each state's turnout share (population growth, registration, early vote) is a candidate here.",
            "Changed 2026-11-22: the pre-registration is section 15 of the note. It assembles EC-2 to EC-5 as they stand, estimates the two spreads the earlier cards left to the assembly (each state's range by days out and poll count; the national range around the adopted centre), and tests two flagged range candidates (wider for lopsided states, wider for demographically unusual states) and two turnout-share candidates under the rule. Electoral votes and Maine's and Nebraska's district results come from the cached Wikipedia pages through a new collector. The code is the new `src/model/pres_sim.py`; `forecast.py` and `error_structure.py` are not touched.",
            "Decided with the user 2026-11-22, before the run: the electoral count is computed exactly given the shared draws (a convolution over the contests, Maine and Nebraska as blocks), with plain simulation on the same draws for the tipping point, the gap and the popular-vote split; a demographic swing model for the five districts (the aggregate analogue of an MRP, which the repo's toplines cannot support) is tested inside the card; the states' structure is centred on the turnout shares and the national draw sized as the remainder, so the popular vote's spread is the national range exactly. The joint Bayesian rival the user raised is EC-10.",
            "Run 2026-11-22, one round (section 15 of the note): both range candidates fail, so the range is section 6's form fitted on the lean errors; its coverage is too wide at 100 days and too narrow at 7 (42% in the 50% range), and the national range refitted from 1952 is too wide for the modern era: both go to the design freeze as suggested by results. T1, each state's turnout share moved a third of the way along its own trend, passes with no flag and is adopted provisionally until 2024; T2 (population growth) and the district swing model fail. The as-of outputs for 2008 to 2020 are written for EC-7 and were not read here."
          ],
          refs: ["src/model/pres_sim.py", "src/collect/electoral_college.py"] },
        { id: "EC-7", title: "Backtest, 2008 to 2020", kind: "story", phase: "p4", needs: ["EC-2", "EC-3", "EC-6"],
          why: "Five elections is a small sample, so the backtest has to be read with care.",
          details: [
            "Each election forecast with only what was known then.",
            "Score the states (Brier and log loss), the winner, the electoral vote range and the tipping point.",
            "Report the small sample plainly.",
            "Decided at EC-1: 2008 to 2020 are scored as of each election, at four dates before it; 2024 is held out of every fit and choice and scored once when the design is frozen. The popular vote and the gap to the tipping-point state are scored beside the states and the count.",
            "Decided 2026-11-24: this card scores 2008 to 2020 only. 2024 is scored once at the design freeze (EC-9), by the recipe fixed here. The scoring plan is section 16 of the note, written and confirmed before any output was read: the scores for each target, two naive benchmarks (last election's result repeated; recent polls with a fallback for thinly polled states), and six signs of a plainly wrong model. The card tests no candidate and changes nothing in the model.",
            "Run 2026-11-24, rerun 2026-11-28 on corrected inputs and twice on 2026-11-29, with the national range fitted from 1980 and then with the early fundamentals adopted (sections 16, 19 and 22 of the note): none of the six signs fires. A week out, the model's state error is 5.3 points against 8.7 for last time's result and 6.9 for recent polls; its 50% and 80% ranges held 50% and 84% of results; the popular vote was inside its 80% range in all four elections and the electoral vote count in three (2016 fell outside); it favoured the winner in three of four and gave the 2016 winner about 1 in 5. Neither last time's result nor recent polls beats it on state error in any of the four elections. Four elections cannot show the model is right, only that it is not plainly wrong.",
            "With the early fundamentals (2026-11-29), by distance: the state error is 5.5 points at 100 days, 5.3 at 60, 5.1 at 30 and 5.3 at 7, each a little better than before. The winner's odds are worse at 100 and 60 days (three elections; winner log loss 0.78 and 0.79 against 0.68 and 0.72), because the early range is narrower and 2016 and 2020 lose by it. At 100 days the 50% range still holds 73% of results.",
            "Carried to EC-9, suggested by these results: the forecast's centre is no closer a week out than 100 days out on 2012 to 2020; the ranges are too wide early (85% of results inside the 50% range at 100 days); the gap between the tipping-point state and the popular vote is forecast too close to zero, outside its 80% range in two of four.",
            "Retitled 2026-11-24: the card was \"Backtest, 2008 to 2020, and the 2024 holdout\". The 2024 holdout is scored at EC-9.",
            "Corrected before the run: the coverage reported here (51% and 83% a week out) is of each state's whole margin, national miss included. EC-6's 42% and 73% are of the states' part alone, with the national miss taken out, and still stand. The scoring plan first said the two would agree; that was caught before any score was read. Whole-margin coverage is reported and is not one of the six signs.",
            "The two figures together suggest offsetting errors a week out: the states' part too narrow and the national part too wide, adding up to ranges that look about right. This is an inference from two numbers, not a test. Decided 2026-11-24: it may be evaluated after the 2024 holdout is scored, so it shapes nothing before then.",
            "A diagnostic, declared after the results and before its run: the recent-polls benchmark gets much worse in the last weeks of 2020. Split by how each state's figure was built, most of that comes from states where one firm supplied all three of the latest polls (16 of 19 such states, missing by 10.9 points against 3.2 for the other three). The model gets worse in the same states. The benchmark stands as registered; the question goes to EC-9."
          ],
          refs: ["src/model/pres_backtest.py"] },
        { id: "EC-8", title: "What to show before the nominees are known", kind: "decision", phase: "p4",
          why: "Nominees are unknown until mid-2028.",
          details: [
            "Options: nothing until there are nominees, a generic party matchup, or the leading candidates' matchups.",
            "Mostly answered at EC-2 on 2026-11-20: there is no forecast until both nominees are presumptive. Still open: what the page shows in the meantime.",
            "Decided 2026-11-24 (section 17 of the note), from mocks: no generic or hypothetical matchups are shown. Until both nominees are presumptive, the 2028 page shows the board: a tile for each state, DC and each Maine and Nebraska district, with its 2028 electoral votes and a strip of seven bars for how it voted from 2000 to 2024. The tiles are grey; only the bars carry party colour. A drawn elephant and donkey, in faded party colours, frame the heading. The link-preview card shows the same board.",
            "The five districts' 2024 winners are a display-only table in the site code, sourced from NBC News's results pages (National Election Pool data). The model never reads it, and the 2024 holdout stands. The board links to the primaries forecast once that is live."
          ],
          refs: ["ELECTORAL_COLLEGE.md", "src/site/landing.py"] },
        { id: "EC-9", title: "Design freeze", kind: "milestone", phase: "p4", due: "May 2028", needs: ["EC-7", "EC-8", "EC-10", "EC-12", "SC-6"],
          why: "After this the model only takes in new polls.",
          details: [
            "Backtest published on the site.",
            "Parameters frozen for the season.",
            "Before the freeze, the design is checked against the 2026 lessons list (moved here from EC-1). From SC-4 (2026-12-20): the check waits for the decisions on the lessons (SC-6), not for the list alone.",
            "From EC-4 (2026-11-21), to be scored once on 2024: the fixed weight on a state's polls, adopted provisionally, and a version of it with no pull in close states (prior within 10 points), which EC-4's results suggested. Each one's exact fit is written down before 2024 is opened (`ELECTORAL_COLLEGE.md`, section 13).",
            "Decided 2026-11-24: the joint Bayesian rival (EC-10) comes before the freeze. Both models meet 2024 at the same time, so neither is built after the other's 2024 score is known.",
            "From EC-7 (2026-11-24): 2024 is scored here, once, by the recipe EC-7 fixed and used on 2008 to 2020 (section 16 of the note), unchanged: the same scores, the same two benchmarks, the same six signs of a plainly wrong model, run by `src/model/pres_backtest.py`.",
            "Decided 2026-11-24, what happens after 2024 is scored (section 7 of the note), for this model and the rival alike. The first score is the holdout score: recorded and published as the only out-of-sample number, with every later score on 2024 labelled as made after seeing it. The tests already parked here belong to that first opening.",
            "Changes after that are limited, to avoid fitting the design to the holdout. A round of changes opens only if one of EC-7's six signs fires on 2024 or a provisional adoption fails. At most two rounds and three changes in all, each written down before it is run. Removing a piece or widening a range needs less than adding one; an addition needs the project owner's sign-off. If the budget is spent and nothing passes, the design that earned the first score is frozen. Refitting the frozen design's numbers on every election including 2024 is not a round.",
            "Each change is declared general or recent. A general change must not be worse on 2008 to 2020. A recent change names the election its effect began at and must not be worse on the elections from then up to 2020; earlier elections are reported and decide nothing. This lets a change capture new behaviour of voters, polls or candidates. A change that helps 2024 and is worse on the elections just before it is fitting 2024, under either label.",
            "From EC-7's results, each suggested by them and so declared with anything built on it: the forecast's centre is no closer a week out than 100 days out on 2012 to 2020; the ranges are too wide early, and most of the excess looks like the national part; a week out the states' part looks too narrow and the national part too wide, so correcting one alone could unbalance the other (decided 2026-11-24: this may be evaluated after the 2024 holdout is scored, not before); the gap between the tipping-point state and the popular vote is forecast too close to zero.",
            "From EC-7's diagnostic (2026-11-24): in the last weeks of 2020, one firm's repeated releases were the only recent polls in many thinly polled states, and both the recent-polls benchmark and the model got worse there. How the average treats one firm polling alone and often is a question for the freeze.",
            "From EC-8 (2026-11-24): the 2028 page's board shows the five Maine and Nebraska districts' 2024 winners from a display-only table in `src/site/landing.py` (`DISTRICTS_2024`), because the collector never opens 2024. When this card collects the 2024 district results, the board's build stops on purpose; delete the table then.",
            "From SI-5 (2026-11-27): the model page's what-if explorer shows 2020 a week out. Once 2024 has its recorded score here, and not before, write its draws (`pres_sim.py draws 2024 7`, which refuses 2024 until that refusal is lifted on purpose) and point the page at them (`explorer` in `src/site/model.json`).",
            "Decided 2026-11-27 (section 16 of the note), amending the line above that fixes two benchmarks: 2024 is also scored against a third, a plain average of every poll that ended in the final 7 days before the election, over all 56 contests, set against the model's forecast on election day (EC-12). The model beats it only if it wins on both state error and the electoral count; a tie counts for the model. A loss opens a round of changes, as a fired sign does, within the same budget. The reason: on election day, when interest in the forecast is greatest, it should tell you more than the polls alone, and if it does not, that is said plainly. The benchmark was chosen after seeing 2008 to 2020 under it, so it is blind on 2024 only.",
            "Asked for by the project owner on 2026-11-28: once 2024 has been scored here, the backtest and model pages get a short discussion of how the model did at each distance from election day (100, 60, 30, 7 and 0 days). The figures are already in the note (sections 16, 19 and 20)."
          ],
          checklist: [
            { id: "a", text: "Design checked against the lessons list" }
          ] },
        { id: "EC-10", title: "A joint Bayesian model as a rival", kind: "story", phase: "p4", needs: ["EC-6", "EC-7"],
          why: "The assembled model tests one piece at a time. A model that fits all 56 margins jointly is a genuinely different design, and the site may be better served by two different models than by three variants of one.",
          details: [
            "Opened 2026-11-22 at EC-6, on the user's reference: Han, Gelman and Vehtari, *Efficient scenario analysis in real-time Bayesian election forecasting via sequential meta-posterior sampling* (arXiv 2510.19133). Their method reweights the posterior draws of an already fitted Bayesian poll model (The Economist's, in Stan) along a perturbation path, so what-if and sensitivity analyses run without a refit. It is a tool on top of a joint model, so the joint model comes first.",
            "The rival: a Bayesian model of the 56 margins fitted jointly (state trends, polling errors, house effects, a fundamentals prior, a demographic correlation structure), run as of 2008 to 2020 at the same four dates as the assembled model and scored on EC-7's targets, then once on 2024 at the design freeze. A design of this family has seen those elections, which is declared with any result.",
            "Then the meta-posterior as the live season's scenario tool: polling-bias what-ifs, inserted polls, sensitivity to the priors.",
            "Needs a probabilistic-programming toolchain that the machine does not have (none of Stan, PyMC or JAX, and no C++ compiler, as of 2026-11-22): the install is a go-ahead item.",
            "Toolchain decided by the project owner on 2026-11-29: JAX, NumPyro and ArviZ, run on the CPU, in place of the Stan toolchain planned on 2026-11-22 (CmdStan with BridgeStan), which was never installed. They are in the locked environment (`pyproject.toml`, `uv.lock`), and `src/model/ec10_smoke.py` checks them on a toy model: parallel chains on the CPU, the sampler's diagnostics, and the log density's gradient that the meta-posterior's rejuvenation step needs (9 of 9 on 2026-11-29). The Economist's model, the paper's baseline, is written in Stan, so reproducing it here means porting it.",
            "Decided at EC-6 (2026-11-22): whether the site shows two different models or variants of one is settled here, on how the rival does; part of this work feeds the site cards (SI-5, SI-7)."
          ] },
        { id: "EC-11", title: "Memory in the poll averages, against results", kind: "story", phase: "p4", optional: true, needs: ["DA-13"],
          why: "The 60-day memory was borrowed from the Senate average. Against results it has been checked only by two diagnostics on the national series, and not at all in the states, where heavy polling makes a shorter memory most plausible.",
          details: [
            "Added 2026-11-27, on the project owner's word. It reopens a question stage 1 closed (its third round was the last, whatever it showed), under a different score: results, not the next poll.",
            "Decided 2026-11-27: optional. It is done only if DA-13 turns up a lot more data; on the national series alone it would turn two diagnostics into a registered test and is unlikely to overturn them. Widened the same day, at the project owner's prompting, from the national average alone to the states' average too.",
            "What exists already (`ELECTORAL_COLLEGE.md`, section 11). Stage 1 scored memory against the next poll by another firm: no memory candidate passed, and a diagnostic found short memory best only for the nation and for heavily polled states. Against results, on the national series for 1980 to 2020, stage 2's diagnostic found a 7-day half-life worse than 60 days, most clearly at 30 and 7 days out, and stage 3 reported a 14-day half-life scoring better than 60 over 150, 100 and 60 days out. Both decided nothing.",
            "The national test: a grid of half-lives on the same series (`president_national_poll_days.csv`, 1952 to 2020), each scored election fitted only on those before it, scored against the result at the model's dates, on the adopted centre (the raw margin). One candidate may let the half-life depend on the days left: the two diagnostics suggest it, and it is declared as suggested by results.",
            "The state test, if DA-13 finds the polls: memory in a state's own average, against that state's result, with the half-life allowed to depend on how heavily the state is polled. Stage 1 found short memory best in heavily polled states only against the next poll, and its held-out version failed. Elections before 2004 are out of sample for that finding.",
            "Limits. The national series is one reading a day, thin before 1980, with no firms, so firm rules cannot be tested on it, and it says nothing about states. Older state polls will be fewer and mostly late in the campaign.",
            "Written into the note and agreed before it runs: the candidates, the score, the rule, and what a pass may change before the design freeze (EC-9). 2024 is in neither test.",
            "Parked 2026-12-01 with DA-13, which found no state polls before 2000 to run the state test on. By the condition set on 2026-11-27, the national test alone does not justify the card."
          ],
          parked: { since: "2026-12-01", revisit: "2027-03",
            why: "Optional, and conditional on DA-13 finding a lot more data; DA-13 found none before 2000.",
            unblock: "DA-13 unblocked: dated state polls before 2000 that clear its bar." },
          checklist: [
            { id: "a", text: "Candidates, score and rule written into the note and agreed" },
            { id: "b", text: "Run once and reported" }
          ],
          refs: ["ELECTORAL_COLLEGE.md", "src/model/pres_conventions.py", "src/model/pres_reversion.py"] },
        { id: "EC-12", title: "A forecast on election day", kind: "story", phase: "p4", needs: ["EC-6"],
          why: "Interest in the forecast is greatest on election day, and the model's last date is a week before it. The third benchmark, the last week's polls plainly averaged, is set against an election-day forecast, so that forecast has to exist.",
          details: [
            "Added 2026-11-27 from the project owner's decision on the third benchmark (`ELECTORAL_COLLEGE.md`, section 16).",
            "The model forecasts at 100, 60, 30 and 7 days, and each stage is fitted at those dates: the weight on a state's polls, the add-up to the national figure, the range. This card runs every stage at day 0 as well, for 2008 to 2020, each election with only what was known then.",
            "Written into the note and agreed before it runs: what day 0 means for each stage (which polls count, the national series' three-day lag, the range at zero days) and the checks. No candidate is tested and nothing in the model changes: it is the assembled design at one more date. The effort is not yet scoped.",
            "Then scored by EC-7's recipe at day 0, beside the third benchmark: the model wins only on both state error and the electoral count, a tie counting for the model. The result is reported whichever way it goes. 2024 is not run here: it is run once at the design freeze (EC-9).",
            "The 2028 season needs the same thing, a final forecast on election day.",
            "Run once on 2026-11-28 (`ELECTORAL_COLLEGE.md`, section 20; `src/model/pres_election_day.py`). The model beats the third benchmark in 2 of 4 elections: 2016 and 2020. In 2008 it has the smaller state error (5.02 against 5.79) and loses on the electoral count (off by 16 against 12). In 2012 it loses on both (4.62 against 4.57; 35 against 29). Each side calls 12 of the 224 contests wrong. No warning sign of EC-7 fires at day 0. The last week adds little to the model: its state error is 5.25 on election day against 5.33 a week out.",
            "How it was built: a module of its own, so no forecast at the other dates moved. At day 0 the national average reads every reading dated before election day (no three-day lag); 2000 is in the fits; the ranges are evaluated at zero days, not refitted. The result is also on the model page."
          ],
          checklist: [
            { id: "a", text: "What day 0 means for each stage written into the note and agreed" },
            { id: "b", text: "Every stage run at day 0 for 2008 to 2020; checks pass" },
            { id: "c", text: "Scored beside the third benchmark and reported" }
          ],
          refs: ["src/model/pres_sim.py", "src/model/pres_prior.py", "src/model/pres_addup.py", "src/model/pres_backtest.py"] }
      ]
    },

    {
      id: "primaries", code: "PP", name: "Presidential primaries", short: "Primaries",
      goal: "Forecast the 2028 nomination contests in both parties. Decided 2026-11-20 (PP-1).",
      doneWhen: "A first version by May 2027, with a backtest on past contests behind it.",
      deadline: "May 2027",
      cards: [
        { id: "PP-1", title: "Go or no-go", kind: "gate", phase: "p2",
          why: "The deadline is May 2027, so this has to be decided early.",
          details: [
            "For: both parties have open contests, and it gives the site something live in 2027.",
            "Against: few past cycles to learn from, an order of states that is new and not yet set, and its own polls, rules and results data.",
            "A middle path: polling averages only, with no win probabilities."
          ] },
        { id: "PP-2", title: "Scope", kind: "decision", phase: "p2", needs: ["PP-1"],
          why: "The track can stop at three different depths.",
          details: [
            "Level 1: national and early-state polling averages.",
            "Level 2: state win probabilities, once the calendar is known.",
            "Level 3: delegate projection and nomination odds.",
            "Both parties, decided with PP-1 on 2026-11-20.",
            "Decided 2026-11-23: Level 2. The first version (May 2027) gives the chance of winning each state, built and backtested on past calendars; withdrawals are part of it (PP-5). Poll averages (Level 1) go live on the site in 2027.",
            "Level 3 is built too, because an extended contest is settled on delegates. Its nomination odds are published only once the field is down to three candidates, with that definition fixed before any backtest runs; before then a delegate projection is never realized, because candidates drop out. Due between May 2027 and the first contest, ideally by September 2027, before the early states are heavily polled (PP-7).",
            "No holdout: there are too few open contests to keep one back. Every run is reported.",
            "Availability checked 2026-11-23 (sources and terms only; nothing collected). Polls: good for 2012 and 2016 (archived Pollster files, every candidate, state and national), probably for 2008 (pages partly archived; Wikipedia as a second source), thin for 2000 and 2004 (state polls with the top two only), and close to nothing free before 2000 (sparse national tables, no early-state polls). Primary results with dates: the FEC's yearly reports for 2004 to 2020; caucuses are not in them, and other sources mix votes, delegate equivalents and delegates. Delegate rules and counts: the Green Papers, listed for 2008 to 2024 (2008 not yet opened), with no stated licence. 2028 polls: VoteHub's API (national only, behind by weeks), with Wikipedia's pages for state polls. Detail on DA-6.",
            "So Level 2's backtest rests on seven open contests, 2008 to 2024 (2008 D and R, 2012 R, 2016 D and R, 2020 D, 2024 R), with 2000 and 2004 possible on weaker polls. Level 3 is checked on the extended contests in that range (2008 D, 2016 D and R) and reported, with no pass threshold."
          ] },
        { id: "PP-3", title: "Polling averages", kind: "story", phase: "p3", needs: ["PP-2", "DA-6"],
          why: "The first useful output, and the base for everything else.",
          details: [
            "National and state averages per candidate, with the same pollster handling as the general-election averages.",
            "Many candidates, and a field that changes as candidates enter and withdraw.",
            "Rules decided 2026-11-24, before any average was computed (PRIMARIES.md, section 1). Every question counts, with any candidate it names; where a poll asks more than one, the one with the most declared candidates is used. Raw shares, undecided kept. Weights as in the general-election averages, with no sponsor shift: internal polls are left out, and overlapping tracking releases thinned. Half-lives of 30 days before the first contest and 7 days from it. A line ends at withdrawal, or at the first contest for a candidate not yet declared by then. A candidate is shown at 100 / (2n + 1) points or more, n being the candidates with a live average in that place. No lag on poll dates; each average carries the spread of its polls. Nothing is tuned against results.",
            "Deferred 2026-11-24: no collector for 2028 primary polls is built in this card. The sources may change before they are needed, 2028 polls are not needed until after the design freeze, and Wikipedia's page history lets the poll list be rebuilt as of any date later. The collector is PP-11."
          ],
          refs: ["PRIMARIES.md", "src/model/pollavg.py"] },
        { id: "PP-10", title: "Build the polling averages", kind: "story", phase: "p3", needs: ["PP-3", "DA-6"],
          why: "PP-3 fixed the rules; the averages themselves are still to be built and run.",
          details: [
            "Added 2026-11-24, after PP-3 closed with its rules written but nothing built.",
            "Build the averages exactly as PRIMARIES.md section 1 sets them out, on the past poll files (2008 to 2024), able to rebuild any average as of any past date, which PP-6 needs.",
            "Report what section 1 lists, with no pass mark: coverage by cycle, party and place, and each contest's last average beside its result. A rule changed after results are seen is declared as suggested by them.",
            "Not here: the 2028 poll collector, deferred at PP-3 until after the design freeze (PP-11).",
            "Built 2026-11-25. Fifteen readings of section 1 written into the note before any average was computed, four of them agreed then (pollster names keyed by hand, 2008's 406 Wikipedia names to 115; one poll entered as several merged and put through the question ladder; a line's last day inclusive; the result beside each average from the vote where it stops) and the rest agreed after the first build, unchanged except the committed national file, cut to the window for size. A check script confirms an average is unchanged when later polls are deleted. Rule 15's report is in the note: the leader in the last average won 190 of 222 contests."
          ],
          refs: ["PRIMARIES.md", "src/model/primary_avg.py", "src/check_primary_averages.py", "data/supplement/primary_pollster_names.csv"] },
        { id: "PP-11", title: "2028 primary poll collector", kind: "story", phase: "p4", needs: ["PP-9", "DA-6"],
          why: "The frozen averages need 2028 polls to run on, and none are collected yet.",
          details: [
            "Added 2026-11-24. Deferred at PP-3: the sources may change before they are needed, and 2028 polls are not needed until after the design freeze (PP-9).",
            "Sources as decided at DA-6: Wikipedia's nationwide and statewide 2028 primary polling pages first, VoteHub's API as a poll-by-poll cross-check, pollsters by hand only to fill a specific gap. Check first that these still hold, and add any free source that has appeared since (a 538 successor, say).",
            "Rebuild the poll list from Wikipedia's page history so the averages can be shown as they stood on any date since the pages began, and carry the same fields as the past poll files (each candidate's status on the poll's end date, population, sample size, internal flag where a source gives one).",
            "Confirm VoteHub's licence (reportedly CC BY), still open from DA-6."
          ],
          refs: ["src/collect/primary_polls.py", "PRIMARIES.md"] },
        { id: "PP-4", title: "Calendar and rules as inputs", kind: "story", phase: "p3", needs: ["PP-2"],
          why: "The 2028 order of states is not set.",
          details: [
            "The model takes the calendar and each party's delegate rules as data, so it can be rerun when they change.",
            "Track announcements from each party.",
            "Rules decided 2026-11-25, before anything was built (PRIMARIES.md, section 2). One loader serves past cycles and 2028 alike, so the backtest runs on calendars the model was not fitted on; PP-10 takes its first contest and voting days from it. A place's contest is the vote of ordinary voters that feeds delegate selection; where there are two, the other is non-binding. Past contests are read with their dates as known on any day, from the date changes announced within each open contest's window. Delegate rules are carried as data, with a five-way allocation class; no allocation is built here (PP-7).",
            "Built 2026-11-25. Main and non-binding contests flagged by hand for the 17 places with two a cycle; territories and Democrats Abroad added from TheGreenPapers.com; 105 past date changes and cancellations entered with sources (the 2020 postponements among them); a check script confirms every change reads back. Research gaps are listed in the note.",
            "2028 as known on 2026-11-25: the DNC's early window (South Carolina 22 January, Nevada 1 February, New Hampshire 8 February, New Mexico 15 February, Michigan 22 February, Virginia 29 February; approved August 2026) and its adopted delegate allocation; the RNC's order (Iowa, New Hampshire, Nevada, South Carolina; no dates); and the dates in state law. Unset dates and the Republican rules stand in from 2024, and every 2028 forecast says how many. Changes are logged as they are seen; a scheduled check is optional."
          ],
          refs: ["PRIMARIES.md", "src/model/primary_calendar.py", "src/check_primary_calendar.py", "data/supplement/primary_calendar_2028.csv"] },
        { id: "PP-5", title: "State model and momentum", kind: "story", phase: "p3", needs: ["PP-10", "PP-4"],
          why: "Primaries are sequential, and early results move later states.",
          details: [
            "From national standing to state results.",
            "How early results shift later states.",
            "Withdrawals, and where a candidate's support goes.",
            "Rules decided 2026-11-25, before anything was built or run (PRIMARIES.md, section 3). Each candidate's state share starts from the national average, with undecided voters shared out in proportion. Standing relative to national is borrowed from states that have voted or been polled: a level, discounted for momentum, and a pattern carried by similarity in demographics and region. A state's own polls are blended in. Territories and Democrats Abroad use the national average. Only announced withdrawals are used; simulating future ones moves to PP-7.",
            "Six values are fitted (momentum, shrinkage, the weight on a state's own polls and three error sizes), each with the contest being forecast left out, on forecasts made 30 days and 7 days before each contest and on its voting day, in the 50 states and DC. Non-binding votes are not evidence. Everything else is a judgment written down first. Plain baseline for PP-6: the state average where there is one, the national average otherwise.",
            "The build is PP-12."
          ],
          refs: ["PRIMARIES.md"] },
        { id: "PP-12", title: "Build the state model", kind: "story", phase: "p3", needs: ["PP-5", "PP-10", "PP-4"],
          why: "PP-5 fixed the rules; the model itself is still to be built and fitted.",
          details: [
            "Added 2026-11-25, after PP-5 closed with its rules written but nothing built.",
            "Build the state model exactly as PRIMARIES.md section 3 sets it out, as of any past date, with the fitting grids written into the note before any run.",
            "Fit the six values with each open contest left out in turn, report every fitted value, and keep the draws in calendar order for PP-7.",
            "Fit the baseline's error sizes the same way, for PP-6's comparison.",
            "Built 2026-11-25. Readings and grids written into the note before any run; four agreed then (a candidate with no line in a state's result is no evidence from it; the weight on a state's polls counts the polls naming the candidate; the draws are rebuilt from a seed, not stored; the grids) and five agreed after the first run, unchanged. The fit ran twice: after the first, the field was limited to announced candidates (polled non-candidates had been in 62 of 987 forecasts before the first contest), and the second run is reported beside the first. The point values did not move.",
            "Fitted on all seven: momentum 0.7, no shrinkage of the pattern (the end of its grid, in every fold), half a poll's weight against a state's own polls, and error sizes 0.3, 0.3 and 0.4 on the log scale. 335 contests fitted on 987 forecasts. Late contests of settled races have no national polls and so no forecast (48 contest-dates). The losses in the note are on the fitted contests; the test is PP-6."
          ],
          refs: ["PRIMARIES.md", "src/model/primary_state.py", "src/check_primary_state.py", "data/processed/primary_state_values.csv"] },
        { id: "PP-6", title: "Backtest on past contests", kind: "story", phase: "p3", needs: ["PP-12"],
          why: "The order differed in every past cycle, which is the property to test.",
          details: [
            "Past open contests in both parties, forecast in order with what was known before each state voted.",
            "Check that the model handles a calendar it was not fitted on.",
            "Scope decided at PP-2 (2026-11-23): state win probabilities in every open contest from 2008 to 2024. No holdout. The delegate model's check on the extended contests belongs to PP-7, after the first version, so it does not hold this card up.",
            "Rules written and agreed 2026-11-25, before any left-out forecast was scored (PRIMARIES.md, section 4). Each race is scored on the values fitted without it, in the 50 states and DC, 30 days and 7 days before each contest and on its day, against the plain baseline. One pass mark: the winner's log loss below the baseline's in at least 5 of the 7 races and pooled, on forecasts with two or more candidates. The mark was suggested by the fit's losses, already seen, and is declared as such. A miss would mean the first version publishes the baseline's odds. Everything else is reported with no mark.",
            "Run once, 2026-11-25. The mark is met, narrowly: 5 of 7 races, pooled 0.613 against 0.625 (303 contests, 864 forecasts). The fifth race, 2008 D, is ahead by 0.0014, which cannot be told from zero. The model is worse than the baseline in 2016 R on every measure, and slightly in 2024 R. Its gain is in states with no polls, close to the vote, once five or more states have voted; in polled states, at 30 days and before five states have voted it is level with the baseline.",
            "Chances of winning are close to what happened, apart from the top bin (99% stated, 94% won). The share ranges are too narrow: a result falls from the 10th to the 90th percentile 60% of the time against a nominal 80% (79% on the day, 46% at 30 days), in model and baseline alike.",
            "Second reading, a calendar from a year not fitted on: refitted with both parties of 2008, and of 2016, left out together. The model's own scores barely move. The baseline's improve, and on that reading the count would be 4 of 7, a miss; the mark is read on the first reading, as registered.",
            "The owner chose one declared round of changes, on the share ranges. A diagnostic, written down before it ran, found most of the shortfall is candidates who left the race between the forecast and the vote: at 30 days 38% of the candidates forecast had left by voting day, and 85% of those finished below their range. Among candidates still in, a result falls within the range 79% of the time on the day, 73% at 7 days and 67% at 30 days; for the top two, 84%, 78% and 75%. The owner's decision: no change to the model and no rerun, so the first run's verdict stands. Future withdrawals are PP-7's."
          ],
          refs: ["PRIMARIES.md", "src/model/primary_backtest.py", "data/processed/primary_backtest.csv"] },
        { id: "PP-7", title: "Delegate simulation", kind: "milestone", phase: "p4", due: "September 2027", needs: ["PP-12"],
          why: "Nominations are won on delegates, not states.",
          details: [
            "Allocation rules by state and party, including viability thresholds, through to the nomination.",
            "Decided at PP-2 (2026-11-23): built, after the first version and ideally by September 2027. Nomination odds are published only once the field is down to three candidates; what counts as a candidate still in the race is fixed before any backtest runs.",
            "Checked on the extended contests from 2008 to 2024 and reported, with no pass threshold: there are too few to test against one.",
            "From PP-5 (2026-11-25): simulating future withdrawals moved here, since the state model uses only announced ones. Built on PP-12's draws, which are kept in calendar order.",
            "From PP-6 (2026-11-25): the share ranges in the draws are too narrow away from the vote. A result falls from the 10th to the 90th percentile 60% of the time against a nominal 80%, and 46% at 30 days. Most of the shortfall is candidates who withdrew between the forecast and the vote, which the simulated withdrawals here should mend. A smaller one is left among candidates behind the top two (57% to 69% within their range). Viability thresholds are read from these draws, so check coverage again once withdrawals are simulated.",
            "Rules decided 2026-12-02, before anything was built or run (PRIMARIES.md, section 5). Simulated withdrawals act on the delegate layer only, so the state chances PP-6 scored are unchanged. Within each draw the contests run voting day by voting day; after each, a candidate other than the delegate leader may leave, with a chance fitted on the seven open contests from their delegates against the leader's, their latest shares, whether they have won a state, and their national polling average. District shares spread around the statewide share by an amount estimated from the 2016-2024 district tables. A candidate wins with a majority of pledged delegates, else no majority; odds are shown only once the field is down to three. The build stays on this card. Fundraising and self-funding are not modelled (no data in the repo).",
            "Checked on 2008 D, 2016 D and 2016 R, reported with no pass mark: the allocator on real results, the final delegates against the projection, the nominee's chance, the exit rule, the state ranges with withdrawals, and a national shock that runs as a path over time.",
            "Built and checked 2026-12-02 (PRIMARIES.md section 5), run once. The final delegates fell within the projected 10th-90th range 88% to 96% of the time; the chance of no pledged majority rose towards 1 in 2008 D from March and peaked at 0.41 in 2016 R in early April. Simulated withdrawals bring the state ranges at 30 days from 36-76% within to 85-92% in these contests, though partly through false exits: the exit rule, applied after every voting day, takes a runner-up like Sanders out in about 60% of draws. It beats a flat rate in five of seven contests but leaves too few early exits in a crowded field (2016 R). A path-over-time national shock changes nothing material.",
            "Reviewed by a Neon agent (2026-12-02, on #163): bugs fixed and a second run reported beside the first; places with no usable result now keep their delegates. The exit rule's rework (fewer inputs, a chance of leaving tied to how much a day decides) is deferred to the round with DA-14's money data. Then two amendments by the owner, each run again and reported: the district spread from the open contests only (no material change), and delegations counted as seated on each date (2008 D: Florida and Michigan stripped until 31 May 2008, then half). With that, the model made Obama the favourite for a pledged majority from 9 February 2008 and gave it 0.98 by 13 May; in 2016 R it made Trump the favourite from the first forecast but saw him certain only once his rivals left in May.",
            "Decided 2026-12-02: once the 2028 rules are known, add diagnostics for anything in them not seen or modelled before (the owner). Unbound delegates count towards the majority bar but go to no one, which made 2008 R and 2012 R look like no majority; left as it is, since binding has been required since 2016."
          ],
          checklist: [
            { id: "a", text: "Rules agreed (PRIMARIES.md, section 5)", done: true },
            { id: "b", text: "Allocator built, with the hand-entered Republican rules for 2016 and 2024" },
            { id: "c", text: "Exit rule and district spread fitted" },
            { id: "d", text: "Simulation built" },
            { id: "e", text: "Check reported" }
          ],
          refs: ["PRIMARIES.md", "src/model/primary_state.py", "src/model/primary_calendar.py"] },
        { id: "PP-8", title: "Primaries pages on the site", kind: "story", phase: "p3", needs: ["PP-10", "PP-11", "SI-6"],
          why: "The track is only useful once it is published.",
          details: [
            "Averages first, then state odds and delegates as each level is built.",
            "At `/2028/primaries/` (SI-1). Poll averages can go up as soon as polls are collected; odds wait for the frozen model.",
            "From PP-3 (2026-11-24): the 2028 poll collector was deferred, so the averages go up only once one is built, after the design freeze (PP-11).",
            "From EC-8 (2026-11-24): once the primaries pages are live, the board before the nominees on `/2028/` links to them (its words are `previews.2028.board` in `src/site/site.json`)."
          ] },
        { id: "PP-9", title: "First version", kind: "milestone", phase: "p3", due: "May 2027", needs: ["PP-10", "PP-6"],
          why: "The fixed date for this track.",
          details: [
            "At the least: polling averages and the chance of winning each state, backtested on past calendars (raised from averages and a backtest at PP-2, 2026-11-23). The delegate model and nomination odds follow by September 2027 (PP-7)."
          ] },
        { id: "PP-13", title: "Endorsements as a signal", kind: "story", phase: "p4",
          why: "Endorsements from elected officials and other notable figures are the other obvious thing the primaries model lacks: party support may decide who stays in and who gains, apart from the polls.",
          details: [
            "Added 2026-12-02 at the owner's request, from PP-7's check. Hard to track and to collect, so an availability check comes first: sources, coverage, dating and terms only. No endorsement is loaded and nothing is compared with a result.",
            "Leads to check, none verified: endorsement tallies kept by news outlets for recent cycles, and whether any is public with terms that allow derived tables; Wikipedia's endorsement lists for each candidate, which are not always dated; academic collections for older cycles. Each must say when an endorsement was made, so a forecast date sees only those made by then.",
            "What counts must be decided before any data is read: whose endorsement (governors, senators, House members, others), and whether it is weighted.",
            "If enough exists: a collection, and the question of where it enters, as an input to PP-7's exit rule, to the state model's momentum, or both, written into PRIMARIES.md and agreed before any fit. Each source goes through DA-8.",
            "2026-12-18: FiveThirtyEight's trackers collected and built into one table (PRIMARIES.md section 7). The owner chose both entry points; a draft of the rules is in section 8, not agreed. The fit is paused and moves to PP-15, after DA-14, so that money and endorsements enter together."
          ],
          checklist: [
            { id: "a", text: "Sources, coverage, dating and terms listed" },
            { id: "b", text: "Decided: collect, or stop" }
          ],
          refs: ["PRIMARIES.md"] },
        { id: "PP-14", title: "Ageing polls out of a state's forecast smoothly", kind: "story", phase: "p3", needs: ["PP-6"],
          why: "A state's forecast jumps when its last poll leaves the 42-day window: the weight on its own average counts polls and ignores their age, so a six-week-old poll keeps two thirds of the weight until the day it drops to none.",
          details: [
            "Added 2026-12-02 at the owner's request, from PP-7's check. Found while explaining 2016 R: on 5 April, the first forecast date after New Jersey lost its last poll (on 29 March, corrected after the run), Trump's forecast there fell from 59 to 40 and his chance of winning its 51 winner-take-all delegates from 0.78 to 0.46, which explains part of his chance of a majority falling from 0.68 to 0.60 that morning, before Wisconsin voted.",
            "The mechanism (PRIMARIES.md section 1 rule 9, section 3 rule 11): r_s = w × own r + (1 − w) × prior r_s, with w = n / (n + λ), n the polls in the window and λ = 0.5. Recency weights (half-life 7 days once voting starts) set the mix within the average only. One poll gives w = 0.67 whether it is a day old or 41 days; at 43 days w = 0, and the state's shock moves from σ_p to σ_u the same day.",
            "How often, read from the state forecasts behind PP-6's check: 204 changes from polled to unpolled between forecast dates in the seven checked contests (66 contest-states), with mean moves in a candidate's share of 5 to 8 points and twelve of more than 17. The moves include anything else that changed between the two dates, so they are an upper bound.",
            "Candidate, suggested by this finding and declared as such: n_eff = sum of the polls' recency weights in place of n, so w fades as polls age (one 41-day-old poll: w about 0.03), and the same w blending σ_p and σ_u. λ is refitted, since it means something different on n_eff. Other candidates may be listed before anything runs.",
            "The owner's choices, 2026-12-02 (PRIMARIES.md section 6, revised after a Neon review): calibration, not fitting. The candidate is an edge taper with all six values held: each poll, candidate line and state average fades linearly over the 14 days before it would leave, through all three exits (the 42-day window, the 60-day rule, and the window shrinking on the first contest's morning), acting on w, the state shock, the evidence weight and the poll's weight in the average; the baseline is tapered too. The n_eff candidate above, with λ refitted, is run beside it as a description only. Adopted if fit is not materially worse (a pooled tolerance and still ahead of the tapered baseline) and large one-day moves in share and chance of winning fall by at least a fifth.",
            "Run once 2026-12-02 and adopted the same day (the owner's call): fit slightly better (log loss 0.613 to 0.610), quiet-day moves above 5 points from 110 to 3; the committed table is now made under the taper. PRIMARIES.md section 6.",
            "Not the poll-count weight closed twice on the electoral college track (2026-11-21 and 2026-11-27): that was adding a count-based weight to the general-election model; here the primaries model already has one, and the question is how it ages.",
            "Pre-registered in PRIMARIES.md and agreed before any fit. Scored on PP-6's check, plus a measure of stability between forecast dates that the check does not have, defined before the run (for example the mean absolute change in a state's forecast between successive dates, apart from changes on the state's own result). PP-7's check is rerun on the result. Adoption is the owner's call."
          ],
          checklist: [
            { id: "a", text: "Candidates, stability measure and adoption rule written into PRIMARIES.md and agreed" },
            { id: "b", text: "Run once and reported, with PP-7's check rerun" },
            { id: "c", text: "Decided: adopt, or keep the cliff" }
          ],
          refs: ["PRIMARIES.md", "src/model/primary_avg.py", "src/model/primary_state.py", "data/processed/primary_state_forecasts.csv"] },
        { id: "PP-15", title: "Money and endorsements in the primaries model", kind: "story", phase: "p4", needs: ["DA-14", "PP-13"],
          why: "Beyond the polls, the primaries model has no measure of party support or of money, and either may decide who stays in the race and who gains.",
          details: [
            "Added 2026-12-18 at the owner's request, from PP-13: the endorsement fit was paused before anything was fitted, so that money (DA-14) and endorsements enter together. DA-14 comes first.",
            "Endorsements: the table built under PP-13 (PRIMARIES.md section 7) and the draft rules of section 8: one term in PP-7's exit rule and one in the state model's momentum, on FiveThirtyEight's 2016 points for governors, senators and House members. The draft was not agreed and is revised with the money inputs.",
            "Money: DA-14's filings, dated as filed. The exit rule's deferred rework (PRIMARIES.md section 5) is done here.",
            "Pre-registered in PRIMARIES.md and agreed before any fit: each open contest left out, one specification per input and entry point, expected signs and adoption rules written first. PP-6's and PP-7's checks are rerun on the result. Adoption is the owner's call.",
            "For 2028, an adopted input needs a live source. FiveThirtyEight's endorsement trackers ended with 2024, so a 2028 collector would be a card of its own; the FEC's filings continue."
          ],
          checklist: [
            { id: "a", text: "Inputs and rules written and agreed" },
            { id: "b", text: "Fitted and scored once" },
            { id: "c", text: "Decided: adopt, or not" }
          ],
          refs: ["PRIMARIES.md", "src/collect/primary_endorsements.py", "src/model/primary_nomination.py", "src/model/primary_state.py"] }
      ]
    },

    {
      id: "specials", code: "SP", name: "Special elections", short: "Special elections",
      goal: "Forecast a single House or Senate special election whenever one is called.",
      doneWhen: "A special can be forecast within a day of being called, with a backtest behind it.",
      deadline: "No fixed date. Sooner is better.",
      cards: [
        { id: "SP-1", title: "House specials data and environment", kind: "story", phase: "p1", base: "done",
          why: "Built in November 2026.",
          details: [
            "79 House specials from 2007 to 2026, of which 77 are usable.",
            "The first half of a presidential term behaves like a midterm or stronger. The second half shows no midterm effect.",
            "A recent-specials term picks up shifts in who turns out for specials."
          ],
          refs: ["src/collect/specials.py", "src/model/special_model.py", "data/interim/house_specials.csv"] },
        { id: "SP-2", title: "Single-race forecast path", kind: "story", phase: "p1", base: "done",
          why: "Built in November 2026.",
          details: [
            "One race on one date, using only what was known before it.",
            "Tested in date order on 68 House specials from 2008 to 2026: margin error 11.5 against 13.8 for carrying the last House vote forward.",
            "Its 50, 80 and 95% intervals covered 49, 82 and 100% of results."
          ],
          refs: ["src/model/single_race.py"] },
        { id: "SP-3", title: "Senate special elections", kind: "story", phase: "any",
          why: "The single-race path covers House specials and off-cycle governors, not Senate specials.",
          details: [
            "A history like the House one: results against state lean and the environment.",
            "Few races, so borrow the House pattern and test it.",
            "Source: Wikipedia's list of Senate special elections and each race's page (1970 on). The Downballot's Special Elections Index (1989 to 2022, House and legislative specials, no Senate races; store-and-link, OP-8) was used for a recent-specials term before 2008, tested and not adopted."
          ],
          checklist: [
            { id: "a", text: "Senate specials history collected" },
            { id: "b", text: "Environment pattern tested" },
            { id: "c", text: "Added to the single-race path" }
          ] },
        { id: "SP-4", title: "Polls of past specials in the backtest", kind: "story", phase: "any",
          why: "No historical special-election polls are collected, so the backtest uses the prior alone.",
          details: [
            "Collect polls for past specials.",
            "Estimate how much weight they deserve against the prior.",
            "Done 2026-11-26 (SPECIALS.md, section 2): rules agreed before any poll was compared with a result, then one scoring run on the 31 polled House specials 2008 to 2026 (FiveThirtyEight's poll file and the 2023 to 2026 Wikipedia pages). The code's poll weighting passes against the prior alone (RMSE 10.8 to 7.7), mostly on 2008 to 2016 races; nonpartisan polls only, a shift for sponsored polls and a specials-specific poll error each fail. On the six 2023 to 2026 races the prior alone did best. Senate specials were reported only; single_race.py senate now takes --poll, with all polls unshifted."
          ],
          refs: ["SPECIALS.md", "src/model/special_polls.py", "src/collect/special_polls.py"] },
        { id: "SP-5", title: "Recent specials as a signal for off-year governors", kind: "story", phase: "any",
          why: "The recent-specials term helped House specials. It has not been tested on governor races.",
          details: [
            "Test it on off-year governor races.",
            "Done 2026-11-27 (SPECIALS.md, section 3): rules agreed before any run, then one scoring run on the 26 off-year governor races 2007 to 2025, each forecast as of its year with polls, against the term-year estimator. Adding the House recent-specials shift to every race cut the margin error from 14.2 to 12.8, but the gain rests on Louisiana 2007 (no polls) and disappears with 2007 left out, so it fails. Adding it only in New Jersey and Virginia changes almost nothing, because the polls carry about 0.9 of the weight. On the prior alone both versions are worse. Nothing adopted: the 2027 path keeps the term-year estimator."
          ],
          refs: ["SPECIALS.md", "src/model/specials_governors.py", "src/model/environment.py"] },
        { id: "SP-6", title: "Swap in the reworked district model", kind: "story", phase: "p4", needs: ["CM-10"],
          why: "The specials prior is the frozen 2026 House district model.",
          details: [
            "Update it when the rework lands, then rerun the backtest."
          ] },
        { id: "SP-7", title: "Runbook and page for a live special", kind: "story", phase: "any", optional: true,
          why: "Being ready early is the nice-to-have for this track.",
          details: [
            "The steps from a special being called to a published page: race details, lean on the lines in force, polls, run, publish.",
            "Decide where a special lives on the site.",
            "Decided at SI-1 (2026-11-20): `/specials/<race>/`, one page per race, with an optional callout on the landing page that carries an end date.",
            "Decided 2026-11-27, before the build: dry runs on one House and one Senate special, their pages on a local preview only and never published; Minnesota's page goes up in a coming state with the landing callout before it can be run; pages are rerun by hand following the runbook, not by a scheduled job.",
            "Built 2026-11-27 (SPECIALS.md, section 5; PR 114): one record per race in `data/specials/`; `single_race.py --save` appends each run to it without changing the model (`check_frozen.py` passes); one page template with coming, forecast and result states; a callout with a link and an end date; an 11-step runbook from the SP-8 pull request to the result.",
            "Dry runs on TN-7 (2025) and the Alabama Senate special (2017). Neither is a fresh test: Alabama was among the races the Senate error was set on, and TN-7 was scored in SP-4 with the same polls. The steps worked; findings are in the note.",
            "Minnesota's Senate special (November 2027) is live in the coming state. It waits on DA-12 (the certified 2026 House vote), the appointee, the nominees and the exact date from the state.",
            "Decided 2026-11-27, after the merge: the poll window stays as SP-4 set it for now. The page lists every poll entered, and a run averages only those in the window, so polls from months out show but move nothing."
          ],
          checklist: [
            { id: "a", text: "Runbook written" },
            { id: "b", text: "Page template built" },
            { id: "c", text: "Dry run on a past special" }
          ],
          refs: ["SPECIALS.md", "src/model/single_race.py", "src/site/special.py", "data/specials/mn-senate-2027.json"] },
        { id: "SP-8", title: "Watch list", kind: "story", phase: "any",
          why: "Specials are called on short notice.",
          details: [
            "Vacancies and scheduled specials, checked monthly.",
            "The Downballot keeps a special elections sheet for 2027 to 2028, with results as they come.",
            "Built 2026-11-27 (SPECIALS.md, section 4): a weekly check of the House Clerk's vacancy list and Wikipedia's Congress pages, House and Senate, run by GitHub Actions and ending in a pull request when the list changes. A live special it finds is handed to SP-7. The Downballot's 2027 to 2028 sheet holds results, not vacancies, so it is linked, not used. News APIs were checked and not used: NewsAPI's free plan is for development only, World News API's forbids storing derived data, and GDELT failed a reliability test (5 of 19 requests accepted at one every 10 minutes). The first run on Actions was clean, so GitHub's runners can reach both sources. Moves to the cron Worker with the other jobs when OP-3 is built."
          ],
          checklist: [
            { id: "a", text: "Sources and rules agreed" },
            { id: "b", text: "Check and watch file built" },
            { id: "c", text: "Weekly run in place" },
            { id: "d", text: "First scheduled run reviewed" }
          ],
          refs: ["SPECIALS.md", "src/collect/specials_watch.py", ".github/workflows/specials-watch.yml", "data/interim/specials_watch.csv"] }
      ]
    },

    {
      id: "governors", code: "GV", name: "Governors", short: "Governors",
      goal: "A governors forecast for 2027 and 2028, tested honestly on 2026.",
      doneWhen: "A frozen design, scored once on 2026, run live on the 2027 races, and part of the 2028 simulation.",
      deadline: "May 2028",
      cards: [
        { id: "GV-1", title: "Results history, state lean and the 2026 races", kind: "story", phase: "p1", base: "done",
          why: "Built in November 2026.",
          details: [
            "All 370 governor races from 1998 to 2025.",
            "State presidential results from 1992 to 2024.",
            "The 36 races of 2026 as they stood before the election. Results are deliberately not collected yet."
          ],
          refs: ["src/collect/governors.py", "data/interim/governor_history.csv"] },
        { id: "GV-2", title: "First model and backtest", kind: "story", phase: "p1", base: "done",
          why: "Built in November 2026.",
          details: [
            "Prior from lean, the environment and incumbency. Weight on polls of 0.84.",
            "Backtest on 353 races from 1998 to 2025: Brier 0.0772, against 0.0796 for polls alone.",
            "The environment for off-cycle races depends on the year of the presidential term."
          ],
          refs: ["src/model/governor_model.py", "src/model/environment.py"] },
        { id: "GV-3", title: "Open design questions", kind: "story", phase: "p2",
          why: "The first model leaves four questions open.",
          details: [
            "Lean: presidential lean explains little. Test a composite of recent statewide results against it.",
            "Poll average: generalize the Senate average to governors for the 2026 snapshot.",
            "Off-cycle environment for 2025, using figures as of each date.",
            "Intervals look too wide in cycles with ten or more races. Suggestive, not conclusive.",
            "Worked through 2026-11-20. Six changes were each written into BACKTEST.md before being run, then judged by the adoption rule on the as-of backtest (\"Candidates\" there has the table).",
            "Lean: presidential lean stays. A composite of recent Senate and governor results, alone or beside it, and the previous governor margin all failed.",
            "Poll average: `src/model/governor_inputs.py` builds the 2026 poll table from the final forecast's snapshot in the shape the backtest uses, with the published weighted average beside it. No results are read. A surname-matching fault in `pollavg.statewide()` was fixed on the way.",
            "Found while building it: a race with no poll in the final 21 days was forecast from the prior alone. Using its polls from 22 to 60 days out passes the rule; in the 17 past races concerned, the margin error falls from 22 to about 10 points. This is the one change that passed. It is not switched on in the harness: that is GV-4's decision.",
            "Off-cycle environment: built for every odd-year election day from 1999 to 2025 and tested with every fit as of the date. The term-year estimator holds up; the generic ballot of the day does not beat it.",
            "Intervals: about right race by race, and the count of wins was inside its range in all 11 cycles. The \"too wide\" reading does not survive the as-of test. Widening the races forecast from the prior alone failed the rule. No change.",
            "Added the same day, a seventh change: presidential approval in the prior, by party agreement between governor and president and by state lean. It failed the rule (the gain is under the floor), though the lean term keeps its sign in every fit. Worth rerunning when DA-2 adds cycles.",
            "A governor's own approval could not be tested: there is no such data in the repo. The backtest shows where it would matter: races with few or no polls, where a popular incumbent can beat the prior by 20 points, and any forecast made before polls exist. Finding a source is a data question, not yet a card.",
            "Seven more changes followed, all the same day. Failed: borrowing the polled races' gap for unpolled states (flat or by demographic similarity, using The Downballot's state tables), the incumbent's own last margin, more weight on polls, wider ranges, and both of those together. The incumbent's last margin, like the previous governor margin, cannot be tested fairly without governor results from before 1998 (DA-2).",
            "Passed, narrowly: expert ratings (Cook, Sabato, Rothenberg / Inside Elections) in the prior, parsed from the cached Wikipedia pages for 2002 and every even year from 2006. The gain is in races with few or no polls; in polled races it is a wash, and the ranges become too narrow. Used only for races without polls, ratings pass clearly and leave every polled race untouched; that is the version to carry forward, with the earlier-polls change. Fifteen changes were run in all and two ideas passed, both for races the polls do not reach. The spread of a ratings-only race is too narrow and needs re-estimating before the freeze."
          ],
          checklist: [
            { id: "a", text: "Lean measure tested" },
            { id: "b", text: "Governor poll average built" },
            { id: "c", text: "2025 environment as of each date" },
            { id: "d", text: "Interval width reviewed" }
          ],
          refs: ["src/model/governor_model.py", "src/model/pollavg.py", "src/model/governor_inputs.py", "BACKTEST.md"] },
        { id: "GV-4", title: "Freeze the design before touching 2026 results", kind: "gate", phase: "p2", needs: ["GV-3"],
          why: "2026 is only a real test if the design is fixed first.",
          details: [
            "2026 governor results stay uncollected and unscored until this gate is passed.",
            "Record the frozen design: the commit, the parameters and the scoring rule.",
            "Three decisions come from GV-3: whether to adopt the earlier-polls change (and in which of its two versions), which poll average the design names (the plain 21-day mean the model was fitted on, or the published weighted one), and what to do with a race that is three-way in the polls, since the model covers two-way races. A fourth: ratings in the prior for races without polls, which passed, with the spread of those races re-estimated first.",
            "Decided 2026-11-20: adopt the earlier-polls change in its forecast-only version; adopt ratings for races without polls, once their spread is re-estimated and the 2026 ratings are added; feed the model the plain 21-day mean; and treat a three-way race as the Democrat against the strongest opponent in the polls, with a wider range, checked on the 13 past three-way races. None of this is built into the harness's default yet, and the gate is not passed.",
            "Built 2026-11-23 (BACKTEST.md, \"The governor design freeze\"). Every step was written down before it ran: two spread candidates, the three-way rule and its check, the frozen design and the 2026 scoring rule.",
            "Both spread candidates failed the rule: wider ranges for races on earlier polls (candidate 16) or on ratings alone (17). Wider ranges cover more of those races' results, but those races are lopsided and the scores do not improve, so the spreads stay and the ranges are known to be narrow.",
            "Three-way rule: a third candidate at 15% or more in the polls. Against an independent the forecast is the polls alone, and the range is 1.5 times wider either way. In 2026 this applies only to Rhode Island. Of the 13 past three-way races, 9 can be scored; the check left the factor as it was.",
            "2026 ratings come from the Wikipedia page as it stood before polls closed. The generic ballot is the published forecast's average, because the snapshot has a single late poll.",
            "The frozen design is `backtest_asof.py --gov-design frozen` (tag `governor-design-2026`). Its 2026 forecast is written beside the old design's, before any result is collected. Scoring both is GV-5."
          ],
          checklist: [
            { id: "a", text: "Spread candidates run and judged" },
            { id: "b", text: "Three-way rule set and checked on past races" },
            { id: "c", text: "2026 ratings collected from before the election" },
            { id: "d", text: "Frozen design recorded and tagged, 2026 forecast written" }
          ],
          refs: ["BACKTEST.md", "src/model/backtest_asof.py", "data/processed/governor_2026_forecast.json"] },
        { id: "GV-5", title: "Score 2026", kind: "story", phase: "p2", needs: ["GV-4", "SC-1"],
          why: "One clean out-of-sample test.",
          details: [
            "Run the frozen design on the snapshot from before the election.",
            "Then collect certified results and score once.",
            "The forecast was written at the freeze (GV-4, 2026-11-23): `data/processed/governor_2026_forecast.json`, with the old design's beside it. The scores and comparison are fixed in BACKTEST.md."
          ],
          checklist: [
            { id: "a", text: "Forecast run on the frozen snapshot" },
            { id: "b", text: "Certified results collected" },
            { id: "c", text: "Scored and written up" }
          ] },
        { id: "GV-6", title: "2027 races as a live run", kind: "story", phase: "p4", needs: ["GV-5"],
          why: "The first live use, and a dry run for the site and the results collectors.",
          details: [
            "Kentucky, Louisiana and Mississippi elect governors in fall 2027.",
            "Uses the single-race path with the term-year environment.",
            "On the site: `/2027/` (SI-1)."
          ],
          refs: ["src/model/single_race.py"] },
        { id: "GV-7", title: "2028 governors in the joint simulation", kind: "story", phase: "p4", needs: ["CM-8", "GV-5"],
          why: "In 2028 governors share a ballot with the president.",
          details: [
            "A state-level component shared with that state's presidential and Senate races."
          ] },
        { id: "GV-8", title: "Governors page on the site", kind: "story", phase: "p4", needs: ["SI-6"],
          why: "Planned since the first governors design.",
          details: [
            "Win probability per race and the count of governorships, with its range.",
            "In the cycle's own section, `/2028/` (SI-1). How the model works goes on the model page."
          ] }
      ]
    },

    {
      id: "pipeline", code: "OP", name: "Pipeline and operations", short: "Pipeline",
      goal: "Make the code reusable across cycles and offices, and the routine runs dependable.",
      doneWhen: "A new cycle is a config change, polls come from two sources, and scheduled work runs on time.",
      deadline: "",
      cards: [
        { id: "OP-1", title: "Audit of hardcoded 2026 values", kind: "story", phase: "p2",
          why: "The code was built against one election date and one map.",
          details: [
            "Seats not up, key dates, the poll-closing time, and filenames with 2026 in them.",
            "Move them into one cycle config that can describe any election, midterm or presidential.",
            "Include the scorecard and post-mortem scripts, so the cycle of forecast, scorecard, post-mortem and archive repeats for 2028 and 2030 without rewriting them.",
            "Confirm the frozen 2026 forecast still rebuilds exactly.",
            "Step (a) done 2026-11-20: planning/op1-hardcoded-2026-audit.md lists every occurrence, sorted into config values, historical constants and 2026-by-design, with a proposed config and the order for steps (b) and (c). Those two wait until the daily scorecard has finished in mid-December, since they touch the modules it imports."
          ],
          checklist: [
            { id: "a", text: "Hardcoded values listed" },
            { id: "b", text: "Cycle config in place" },
            { id: "c", text: "Frozen forecast rebuild check passes" }
          ],
          refs: ["planning/op1-hardcoded-2026-audit.md", "src/model/forecast.py", "src/run_all.py"] },
        { id: "OP-2", title: "Two poll sources and a blocklist", kind: "story", phase: "p4",
          why: "The poll audit on the scorecard page found polls missing from our one source, and polls from a pollster that should have been left out.",
          details: [
            "Ingest a second source and reconcile the two.",
            "Keep the pollster blocklist as data.",
            "Check that every House poll is matched to its district.",
            "Have a fallback if the main source goes away."
          ],
          checklist: [
            { id: "a", text: "Second source ingested" },
            { id: "b", text: "Reconciliation rule written" },
            { id: "c", text: "District matching checked" },
            { id: "d", text: "Fallback tested" }
          ],
          refs: ["src/model/pollavg.py", "src/model/poll_audit.py", "src/collect/wiki_polls.py"] },
        { id: "OP-3", title: "Dependable scheduled runs", kind: "decision", phase: "p3",
          why: "GitHub's scheduler has run the daily job hours late or not at all.",
          details: [
            "Decided 2026-11-20: an outside trigger, a small Cloudflare cron Worker that starts the workflow through workflow_dispatch with a fine-grained token. Not built for 2026, where a late scorecard run costs nothing; built when the first 2027 daily job exists, the primaries refresh.",
            "One Worker serves every scheduled job after that: the 2027 governor and 2028 primaries scorecards, the specials check (SP-8) and the redistricting watch (OP-6). A new job is one more cron line and a workflow name.",
            "Until then late runs are tolerated and a missed run is dispatched by hand. Every run still ends in a pull request.",
            "The token expires within a year, so building it in spring 2027 lines up its lifetime with the 2028 season."
          ],
          checklist: [
            { id: "a", text: "Worker written and deployed, token stored as a secret" },
            { id: "b", text: "GitHub cron removed from the workflow it replaces" },
            { id: "c", text: "A missed GitHub run no longer possible: one week of on-time triggers" }
          ],
          refs: [".github/workflows/scorecard.yml", "wrangler.jsonc"] },
        { id: "OP-4", title: "Results collectors for 2027 and 2028", kind: "story", phase: "p4", needs: ["OP-1"],
          why: "The scorecard collectors are written for the 2026 races.",
          details: [
            "Official state counts where a source can be scripted, Wikipedia otherwise.",
            "Some state sites block cloud runners. Keep the saved-copy fallback."
          ],
          refs: ["src/collect/official_senate.py", "src/collect/results_margins.py"] },
        { id: "OP-5", title: "Automatic results feed", kind: "story", phase: "any",
          why: "A nice-to-have. Only an automatic feed is worth building.",
          details: [
            "Options to evaluate: state and county election-night files, and paid wire tiers.",
            "Dry runs: special elections, the 2027 governor races and the 2028 primaries."
          ] },
        { id: "OP-6", title: "Redistricting watch", kind: "story", phase: "any",
          why: "District lines can change again before 2028.",
          details: [
            "Track passed plans and court rulings.",
            "Rebuild district lean on the lines in force.",
            "The Downballot's redistribution analyses show how each new district is built from old ones; see CM-9.",
            "Decided 2026-12-01, the scope: detect and refuse now, rebuild later. A weekly check flags any change to a state's map; a person sets the state's status (on its 2026 lines, in doubt, or on new lines), because no source gives statuses a script could read. The House lean lookup refuses a state on new lines and warns for one in doubt. Rebuilding lean on new lines waits until a change trips, or for CM-9. The rules are in `SPECIALS.md`, section 6, agreed before any code.",
            "Not watched, by the owner's decision: how Maine and Nebraska award their electoral votes. A change there would be widely reported and needs no code.",
            "Sources: Wikipedia's 2027–2028 and 2025–2026 redistricting pages, by state section, and the time All About Redistricting (Loyola Law School) last modified each state's page (times and links only; it states no reuse licence). Democracy Docket and the Redistricting Data Hub were ruled out: their terms bar automated collection.",
            "Built 2026-12-01. Replayed over the 2025–2026 page's history, the check flags all eleven states whose plans passed, each within a week of its enactment. A first replay found Ohio flagged seven months late, because it sat only in the page's table, so the check also reads what a page says of a state outside its own section. While redistricting is active it will open a pull request most weeks. The seed has every state on its 2026 lines. For a later rebuild, the Census Bureau publishes district shapes for the 2026 lines."
          ],
          checklist: [
            { id: "a", text: "Rules agreed and written into the note" },
            { id: "b", text: "Watch built; the replay flags every plan that passed in 2025 and 2026 within two weeks" },
            { id: "c", text: "The House lean lookup refuses a state on new lines" },
            { id: "d", text: "First weekly run on GitHub Actions clean" },
            { id: "e", text: "Lean rebuilt for the first state whose lines change (or at CM-9)" }
          ],
          refs: ["SPECIALS.md", "src/collect/redistricting_watch.py", "data/interim/redistricting_watch.csv", ".github/workflows/redistricting-watch.yml", "src/model/single_race.py"] },
        { id: "OP-7", title: "Freeze routine for 2028", kind: "story", phase: "p4", needs: ["OP-1"],
          why: "The final-forecast routine handles one election date and two chambers.",
          details: [
            "Freeze, tag and lock label, extended to more offices and more than one date."
          ],
          refs: ["src/run_all.py"] },
        { id: "OP-8", title: "Store for sources that are linked, not committed", kind: "story", phase: "p2",
          why: "The Downballot's data is free to use with a citation and a link, but it asks that whole spreadsheets not be reproduced. The repo commits its raw inputs, which would do just that.",
          details: [
            "A gitignored raw store for such sources, filled by script and rebuilt on demand. A committed manifest records each fetch: sheet id, tab, date.",
            "Only derived tables are committed, each cited in DATA.md with a link to the source's page.",
            "Where the site would link to our copy of the data, it links to the source's own page instead.",
            "Needed before the first Downballot table is used: specials history (SP-3), state presidential results (DA-5), presidential results by district (CM-9, OP-6), district demographics (DA-4)."
          ],
          checklist: [
            { id: "a", text: "Gitignored store and committed manifest in place" },
            { id: "b", text: "Fetch helper for Google Sheets tabs" },
            { id: "c", text: "DATA.md and LICENSE-DATA.md describe the convention" },
            { id: "d", text: "Site build links to the source where a data link would be" }
          ],
          refs: ["DATA.md", "LICENSE-DATA.md", "src/collect/common.py", ".gitignore"] }
      ]
    }
  ]
};
