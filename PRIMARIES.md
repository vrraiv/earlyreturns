# Presidential primaries: design note

This is the note for the primaries track (work plan cards PP-1 to PP-14 in `planning/plan.js`). It was started on
November 24, 2026, with PP-3. Rules are written here before anything they govern is built or run, and they are agreed
with the project owner. Every run is reported. PP-2 kept no holdout, since there are too few open contests, so nothing
is tuned against results unless it is declared as such.

## 1. Polling averages (PP-3)

### Rules (written and agreed 2026-11-24, before any average was computed)

Nothing below is built yet, and no value in it was fitted: every value is a judgment, fixed before any run. The poll
files are `data/interim/primary_polls.csv` (2008, 2020, 2024) and `data/interim/primary_polls_huffpost.csv` (2012,
2016), described in `DATA.md`. "Declared" means running or exploratory on the poll's end date, or in the candidate
timeline with no announcement date (Keyes and Cox in 2008, minor 2024 candidates). "Undeclared" covers both
`not_yet` and `not_running`: the files tell them apart only by how the cycle ended, so no rule here separates them.

**What goes in**

1. **Questions.** Every question counts, with any candidate it names. There is no filter on ballot or status. A
   ballot test built from results (only candidates who later got votes) was considered and rejected: it uses what
   was not known on the poll's date.
2. **One question per poll.** Where a poll asks more than one (in 2020 and 2024 only), the question chosen has, in
   order:
   1. the most declared candidates;
   2. then the fewest withdrawn candidates;
   3. then the most candidates named;
   4. then likely voters over registered voters over adults;
   5. then the first listed in the file.
3. **Measure.** Each candidate's raw share as published. Undecided, other, uncommitted and write-ins stay in each
   poll's share and get no line; nothing is rescaled to 100.
4. **Internal polls** (538's flag, 2020 and 2024) are left out. Party-sponsored polls stay in. 2008 and the Pollster
   files carry no internal flag, so nothing is dropped there.
5. **Who was surveyed.** Party voters and all voters count. Pollster's samples of independents only (three rows) are
   left out.
6. **Tracking polls.** Within the same pollster, place and party, releases whose field dates overlap are thinned:
   keep the latest release, then the latest one that ended before that release started, and so on back. This is
   applied as of each date, on field dates, in every cycle (538's `tracking` flag is not needed).

**Weights** (as in the general-election averages, `src/model/pollavg.py`)

7. Each poll's weight is its recency weight × √(sample size / 600), with the sample capped at 3,000 and a missing one
   counted as 600, × the population weight from `data/processed/poll_settings.json` (a missing population, as in
   every 2008 row, counts as likely voters), ÷ √k, where k is the pollster's number of polls in the average. No house
   effects, no sponsor shift.
8. **Recency.** A half-life of 30 days until the cycle's first contest, then 7 days. The half-life goes by the date
   the average is computed: from the day of the first contest every poll is reweighted at 7 days. The first contest is
   the first state contest held for that party, sanctioned or not (Iowa in every cycle but the 2024 Democrats, whose
   first was New Hampshire's unsanctioned primary on 23 January).
9. **Window.** An average uses only polls that ended within six half-lives of its date: 180 days before the first
   contest, 42 days from it. k counts polls in the window only.

**The field and the map**

10. **Lines.** A candidate's line ends on their withdrawal date (`data/interim/primary_candidates.csv`); their earlier
    polls still count for everyone else, and nothing is reallocated (that is PP-5). A candidate undeclared on the day
    of the first contest has their line end that day.
11. **What is shown.** A candidate is shown where their average is at least 100 / (2n + 1) points and they have at
    least one poll in the past 60 days. n is counted per place (national, and each state): the candidates named in at
    least one poll in that place's window whose line has not ended. The cut is for display only; the output keeps
    every line, for PP-5.
12. **Places.** One national average and one per state, each from its own polls. A state has an average only with a
    poll from the past 60 days; nothing is borrowed from the national average or other states (PP-5). A state's
    average stops on the day it votes.

**Time**

13. **As of a date.** The average for a date uses polls that ended on or before it (no lag; the files carry end
    dates, not release dates). A contest's last average includes polls that ended on the day of the vote. Every
    average can be rebuilt as of any past date, which PP-6 needs; 2008's list comes from Wikipedia's page history.
14. **Band.** Each average carries the weighted spread of its polls (the 10th to 90th percentile of poll readings),
    labelled as the spread of the polls, not as a range for the result. Calibrated ranges belong to PP-5. Each average
    also shows its number of polls, number of pollsters and latest poll date.

**What is reported, and what may not be changed**

15. Reported, with no pass mark: coverage by cycle, party and place; and each contest's last average beside its
    result, as a description. Neither feeds any choice above. A value changed after results have been seen is
    declared as suggested by them.

### Readings for the build (PP-10, 2026-11-25)

Section 1 is silent or slightly wrong on the points below. All fifteen readings were written into this note before any
average was computed. The owner agreed R2, R3, R8 and R12 then. R4 to R7 and R9 to R11 were agreed later the same day,
after the first build and with the comparison of last averages and results already computed, and are unchanged from
what was written before it. R13 was changed at that point, for file size only. R1, R14 and R15 were not put as
questions. The data checks behind the readings are in "What was built" below.

**Polls and pollsters**

R1. **A poll** is (cycle, party, `poll_id`). 538 and HuffPost give one `poll_id` to a poll that asked both parties'
    voters; that is two polls here, one per party.
R2. **Pollster names.** One pollster key per name within a cycle, from a hand-kept file,
    `data/supplement/primary_pollster_names.csv` (raw name, key), built by a mechanical clean-up checked by hand. k
    (rule 7) and tracking (rule 6) use the key. Mainly 2008: Wikipedia gives 406 raw names, among them variants of one
    pollster ("Rasmussen Reports", "Rasmussen Reports Poll", "Scott Rasmussen (Rasmussen Reports)") and citation text.
R3. **One poll entered as several.** Rows with the same pollster key, place, party and field dates are one poll with
    several questions, and rule 2's ladder chooses among them. Wikipedia 2008 lists ABC/Washington Post's Iowa poll
    three ways; HuffPost 2012 lists one Fairleigh Dickinson question twice. Rule 2's "in 2020 and 2024 only" is wrong:
    HuffPost 2012 has four polls with more than one question.
R4. **Population.** HuffPost's "Likely Voters - Republican" and the like are read as likely voters, registered voters
    or adults; 538's `v` (six polls) as likely voters, as in `pollavg.py`.

**The average**

R5. A candidate's average is over the polls in the window that name them. A poll that does not name them does not
    count as zero for them.
R6. k is counted per place: the pollster's polls in that place's window after thinning, the same for every candidate.
R7. **Band.** The weighted 10th and 90th percentiles of the readings, by the inverted CDF: the smallest reading at
    which the cumulative share of weight reaches 10% (or 90%).

**Lines and places**

R8. A line's last day is the withdrawal date itself, and for rule 10's cut the day of the first contest, so the first
    contest's last average still has every candidate.
R9. The national average runs to the last vote held for that party in the cycle.
R10. A place with polls but no vote (2016 Republicans in Colorado, 2020 Republicans in Nevada and South Carolina, 2024
    Democrats in Florida and Republicans in South Dakota) has its average stop on the day the cancellation was known
    (the loader's dates as known); no result is set beside it.
R11. **Cycles.** Every cycle and party in the poll files is built, the incumbents' parties too (2020 Republicans, 2024
    Democrats). Reports mark the seven open contests, which are the ones PP-6 uses.

**The report (rule 15)**

R12. The result beside a place's last average is that of the vote on its voting day, where the average stops (section
    2, rule 7). Where that vote is non-binding, the main contest's result is shown too. The share is the results file's
    (one measure per contest: votes, or delegate equivalents for some caucuses), in points. Ranked-choice contests use
    the first round, since polls ask first preferences (Alaska and Kansas Democrats 2020).

**Outputs**

R13. Committed: the national average day by day from the start of the window (180 days before the first contest) to
    the last vote; each place's last average beside its result; the coverage table. Any other date is rebuilt by the
    function. (The owner's call, 2026-11-25, on file size: every day from the first national poll came to 14 MB.) Averages for 2012 and 2016 come from the HuffPost file: they credit HuffPost
    Pollster and are non-commercial, as `LICENSE-DATA.md` says for anything derived from it.
R14. The coverage table flags HuffPost contests whose only archived file may predate the contest (`file_rule` 3).
R15. **Checks.** Rebuilding an average with every later poll deleted gives the same number (thinning, k and n as of the
    date); small hand-worked cases for the weights, the ladder, the thinning chain and the switch to a 7-day half-life.

### What was built (PP-10, 2026-11-25)

`src/model/primary_avg.py` builds every average as the rules and readings above set them out; `average(cycle, party,
place, as_of)` rebuilds any one as of any date, for PP-6. Outputs in `data/processed/`: `primary_avg_national.csv`,
`primary_avg_last.csv`, `primary_avg_coverage.csv`, `primary_avg_report.csv` (described in `DATA.md`). `src/check_primary_averages.py` passes:
60 random averages are unchanged when rebuilt from the raw rows with every later row deleted (a sanity case confirms
the comparison can fail), and hand-worked cases agree for the weights, the band,
the thinning chain, the ladder (two 2012 polls), the half-life switch and window, a line's last day and a state's last
day.

Data notes from the build:

- Pollster keys (R2): 2008's 406 raw names come down to 115 keys, 2012's 103 to 86 and 2016's 220 to 151; 2020 and
  2024 keep 538's names.
- Merges in the pollster keys that rest on who conducted a poll rather than on its name: Concord Monitor, the two Reno
  Gazette-Journal names and a bare "2000" to Research 2000; bare CNN and "CNN Poll" to Opinion Research Corporation;
  bare Fox News to Opinion Dynamics; CNN/WMUR to the University of New Hampshire; Cook Political Report to RT
  Strategies; the Keystone Poll names (WTAE/Pittsburgh Tribune-Review among them) to Franklin & Marshall; Des Moines
  Register to Selzer; Whit Ayres to Ayres McHenry; and Reuters/Zogby/ARG (three national polls, late 2007) to Zogby,
  the least certain of these.
- FiveThirtyEight's late 2008 polls (Democratic state polls after 7 February, top two only) are dated by their middle
  day, not their last, so they enter an average a day or two before they ended.
- One 2008 poll (American Research Group, Iowa Republicans) has its start after its end in the file; its dates are
  taken in order.
- Kept under the rules as written, and listed here for the owner rather than acted on: 2008's Wikipedia lists include
  campaign polls the file has no flag for (Global Strategy Group for Edwards, Harstad for Obama, Fairbank, Maslin for
  Richardson), which rule 4 keeps because 2008 carries no internal flag; and 94 polls by Strategic Vision (53 Democratic, 41 Republican), which AAPOR
  censured in 2009 for not disclosing its methods and which was then suspected of fabricating results. Leaving either
  out would be a new rule.
- 2020 Republicans in Nevada and South Carolina have polls but no vote and no date-change rows (date changes were
  collected for the open contests only), so they never have an average.

**Report (rule 15; a description, no pass mark).** Of the readings above, R4 to R7 and R9 to R11 were agreed with
this comparison already computed, and are as written before it; R13 changed after it, for file size. Nothing else
changed. Written by `primary_avg.py` to `primary_avg_report.csv`. By cycle and party: states
with any poll; states with a last average (a poll in the 60 days before the vote); polls (after the question ladder,
before thinning); HuffPost places whose only file may predate the contest; and, for the places with a last average,
how often the leader in it won (the winner being the top candidate in the results file for that vote), the mean absolute miss on the top two's margin, and the share of candidate lines whose
result fell inside the poll spread.

| Cycle | Party | Open | States with polls | With a last average | State polls | National polls | HuffPost file may predate | Leader won | Top-two margin miss (points) | Result inside poll spread |
|---|---|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 2008 | D | yes | 45 | 40 | 816 | 242 | | 32 of 40 | 8.5 | 38% |
| 2008 | R | yes | 40 | 27 | 630 | 219 | | 23 of 27 | 6.4 | 50% |
| 2012 | R | yes | 21 | 18 | 438 | 353 | 0 | 15 of 18 | 7.8 | 52% |
| 2016 | D | yes | 38 | 33 | 555 | 360 | 6 | 28 of 33 | 12.4 | 35% |
| 2016 | R | yes | 44 | 34 | 695 | 363 | 15 | 29 of 34 | 9.2 | 49% |
| 2020 | D | yes | 42 | 28 | 578 | 514 | | 23 of 28 | 10.1 | 60% |
| 2020 | R | no | 23 | 8 | 74 | 115 | | 8 of 8 | 4.4 | 12% |
| 2024 | D | no | 23 | 12 | 100 | 307 | | 12 of 12 | 8.9 | 31% |
| 2024 | R | yes | 41 | 22 | 797 | 979 | | 20 of 22 | 11.0 | 32% |

In all, the leader in the last average won 190 of 222 contests (170 of 202 in the open contests), and the top two's
margin was missed by 9.2 points on average. Since undecided voters stay in each poll's share (rule 3), winners usually
finish above their averages, and the poll spread is not a range for the result (rule 14): calibrated ranges are PP-5's.
Where the first vote was non-binding (Nevada Republicans 2024, among others), the result beside the average is that
vote's, with the main contest's next to it (R12).


**Not in PP-3**

- **2028 polls.** No collector is built now: the sources (Wikipedia first, VoteHub as the cross-check, decided at DA-6)
  may change before they are needed, and 2028 polls are not needed until after the design freeze. Wikipedia's page
  history lets the 2028 poll list be rebuilt as of any date later, so nothing is lost by waiting.
- States with no polls, where support goes when a candidate withdraws, and calibrated ranges: PP-5.

## 2. Calendar and delegate rules as inputs (PP-4)

### Rules (written and agreed 2026-11-25, before anything was built)

Nothing below is built yet. The past files are DA-6's: `data/interim/primary_calendar.csv` (dates),
`primary_delegate_rules.csv`, `primary_delegate_events.csv` and `primary_greenpapers_events.csv` (TheGreenPapers.com,
attributed and linked). This card adds a loader, `src/model/primary_calendar.py`, and hand-kept files in
`data/supplement/`. It builds no delegate allocation (PP-7).

**One input for every cycle**

1. **One loader.** The model reads the calendar and the rules only through `primary_calendar.py`, for past cycles
   and 2028 alike, so the backtest (PP-6) runs the same code on a calendar it was not fitted on. PP-10 takes the first
   contest (section 1, rule 8) and each state's voting day (rule 12) from it, with no copy of its own.
2. **Places.** Every place with delegates in that cycle's rules for that party: states, DC, the territories and
   Democrats Abroad. A place with no contest gets a row that says so (rule 6).
3. **Fields per contest.** Cycle, party, place; date; kind (primary or caucus); party-run or state-run; main or
   non-binding (rule 4); the date as known on any given day (rule 5); total delegates, split into pledged (bound) and
   unpledged; the threshold; the allocation class (rule 8); the source of each.

**Which event is the contest**

4. **Main contest.** A place's contest is the vote of ordinary voters from which its delegates are chosen, directly or
   through later conventions. Where a place holds two such votes for a party in a cycle (17 cases in 2008 to 2024,
   such as Washington's 2016 caucus and primary, or Nevada's 2024 Republican primary and caucus), the one that feeds
   delegate selection is the main contest and the other is kept, labelled non-binding. The flags are entered by hand
   in `data/supplement/primary_contest_flags.csv`, each with its source (the Green Papers page for that state and
   party), and each one is listed in this note. For 2024, they are checked against the Green Papers events file's
   "major delegate selection event" column. Whether a non-binding result counts as information about the candidates
   is for PP-5.

**Dates as they were known**

5. **Held and scheduled dates.** `primary_calendar.csv` holds the dates contests were held. For each contest whose
   date changed, or which was cancelled, on or after the start of its cycle's window (180 days before the first
   contest, as in section 1, rule 9), the earlier date and the day the change was announced are entered in
   `data/supplement/primary_date_changes.csv`, each with a source. Changes before the window count as known from its
   start. The loader then gives the calendar as it stood on any date, and PP-6 forecasts each state on that calendar,
   not the one held. The 2020 Democratic postponements are the main case; every cycle is checked.
6. **Cancelled contests.** A cancelled contest (four in 2024: Delaware and South Dakota Republicans, Delaware and
   Florida Democrats) has no date and no result. It is known as cancelled from the day it was announced (rule 5). The
   row is kept, so a place never looks merely missing.
7. **The first contest and voting day, for section 1.** The first contest stays as section 1, rule 8 has it: the
   first vote held for that party, sanctioned or not, main or non-binding (New Hampshire's Democratic primary on
   23 January 2024). A place's voting day for rule 12 is its first vote of either kind, since results are public from
   then. These clarify section 1 and do not change it; neither was set with any average computed.

**Delegate rules: only what PP-5 needs**

8. **Allocation class.** The Green Papers' "selection" text, which has some 25 forms, is kept as written and mapped by
   hand to one of five classes: proportional, winner-take-all, winner-take-most or mixed (any rule that gives most or
   all of the delegates to the leader at some level), unbound (delegates not tied to the vote) and no contest. The
   mapping is listed in this note. Thresholds, district and at-large splits and bonus delegates are carried as data
   for PP-7 and used by nothing in this card.

**2028**

9. **The 2028 file.** `data/supplement/primary_calendar_2028.csv`: one row per place and party, with the date, kind,
   status, source link and the date recorded. Status is one of: set by law, set by the party, proposed, assumed. Every
   change is appended to `data/supplement/primary_calendar_2028_log.csv` (date seen, field, old value, new value,
   source), never edited over. Nothing goes in from memory: each value is looked up, or marked "to be checked".
10. **Stand-ins for an unset date.** In order: a date set in state law (status "set by law"); else the party's 2024
    date for that place (status "assumed"); else, where that party's 2024 contest was cancelled, the other party's
    2024 date for that place (status "assumed"). A date the national party sets for the early states, once adopted,
    overrides the stand-in for those states.
11. **Stand-ins for unset rules.** Each party's 2024 rules for each place (totals, threshold, allocation class),
    status "assumed", until that party's 2028 rules are adopted and published. Totals that depend on 2024 results
    (Republican bonus delegates, Democratic allocation formulas) stay assumed until published.
12. **Shown with every forecast.** Every 2028 forecast states how many of its contests have an assumed date and how
    many have assumed rules.

**Keeping it current**

13. **Sources to watch.** The two national parties' calendar and rules decisions; state election offices and
    legislatures; TheGreenPapers.com's 2028 pages; Wikipedia's 2028 primaries pages. Checked by hand whenever the
    primaries track is worked on, until a scheduled routine is set up (optional, the owner's call).
14. **Checks.** A script confirms that every place the model uses has a main contest, a date or a cancelled status,
    a delegate total and an allocation class, as of any date. Known disagreements (such as the 20 of 538 dates that
    are not among the Green Papers' events) are listed, not fixed. The gaps DA-6 closed as unresolved are not reopened.

### What was entered (2026-11-25)

**Main and non-binding contests (rule 4).** In `data/supplement/primary_contest_flags.csv`, each with its reason.

- Main contest the caucus, primary non-binding: Democrats in Idaho 2008, Nebraska 2008, 2012 and 2016, Washington
  2008 and 2016; Missouri Republicans 2012 (the February primary was a beauty contest); Nevada Republicans 2024.
- Main contest the primary: Washington Republicans 2008 (it bound 19 delegates; the caucuses started the election of
  18 who went unpledged); New Hampshire Democrats 2024 (the party-run primary of 27 April; the unsanctioned state
  primary of 23 January is non-binding but stays the first contest under section 1, rule 8).
- Not votes of ordinary voters, so not contests: Nebraska Republicans' 2012 "caucus" (the state convention),
  Washington Republicans' 2016 precinct caucuses, Michigan Republicans' 2024 convention, Colorado and North Dakota
  Republicans 2016 (preference votes cancelled) and Wyoming Republicans 2016 (the state convention; the precinct
  caucuses tallied no preference vote), labelled `convention`. The test is whether a vote of ordinary voters was held
  and counted, not what the Green Papers call the event: Northern Mariana contests they call conventions (Republicans
  2012 and 2016, Democrats 2016 and 2020) have candidate vote counts in `primary_results.csv` and are contests.
  Wyoming Republicans' other cycles were not examined this way. Calendar rows for contests that were
  never held for that party (Utah Democrats' 2012 primary, Idaho Democrats' 2016 primary, DC and Kentucky
  Republicans' 2016 primaries) are labelled `not_held`.
- Added from the Green Papers' event lists (the owner's call, 2026-11-25): the territories and Democrats Abroad, which
  the FEC calendar never listed (`primary_calendar_additions.csv`). Three of them have only a convention and no vote
  counts (Virgin Islands Democrats 2008 and 2012, South Carolina Republicans 2020) and so have delegates but no
  contest. Northern Mariana and Nevada Republicans 2020 (not an open contest) are left as gaps.
- The flags are as held, not as known: where a party switched which vote binds during the cycle (Missouri Republicans
  2012, Nevada Republicans 2024), the switch is in the date changes, but a forecast made before it still sees the
  final main contest.

**Allocation classes (rule 8).** In `data/supplement/primary_allocation_classes.csv`. Every Democratic contest is
proportional (15% threshold). Republican wording: "Proportional" and "Combined Selection [ Proportional Primary with
Caucus/Convention ]" are proportional; "Winner-Take-All" in a primary or caucus is winner-take-all; winner-take-all by
district and statewide, winner-take-most, and the majority-trigger rules are winner-take-most or mixed; "Caucus/
Convention" (2008 and 2012), "Delegate Selection" caucuses and primaries and "Advisory Primary" are unbound. The
loophole primaries are mapped by state: Illinois winner-take-most (delegates listed with a candidate), Pennsylvania
unbound. A cancelled contest is "no contest". Checked against the rules file's thresholds and triggers and, for
2016-2024, the hard delegate totals; the stored pages then moved four to winner-take-most or mixed: North Dakota
Republicans 2008 and Kansas Republicans 2012 (caucuses that allocated every delegate from the vote) and West Virginia
Republicans 2012 and 2016 (delegates elected by name with a candidate listed, as in Illinois). Iowa and Nevada
Republicans 2008 stay unbound: their "5%" is the Green Papers' own estimate. A Democratic place with no vote keeps
"proportional", which then applies at the convention.

**Dates as known (rule 5).** 105 changes in `data/supplement/primary_date_changes.csv`, scoped to the seven open
contests. A blank earlier date means no date was set before the change; the loader then shows the contest with no
date until it was announced. Where sources disagree on a date, the note names both; the one used is stated. A change
whose sources name another kind of contest than the calendar does (Hawaii Democrats 2020: a party-run primary the
calendar calls a caucus) is matched to the row whose held date its last change produced. Checked: every change
reads back; on the eve of every main contest the known date is the held one.

Not found, so a missing row does not mean no change: decision dates for 2008 Kansas (both parties), North Dakota,
New Mexico Democrats, West Virginia, Alaska and Maine Republicans; the 2008 and 2012 territories and Democrats Abroad;
2024 DC Republicans' switch to a party-run primary and Montana, Oregon and South Dakota Republicans' switch to
conventions. Two changes concern contests not in the calendar (Montana Republicans' 2008 caucus, Idaho Republicans'
2012 primary) and are listed by the check. Changes before each window were collected too but are not entered: rule 5
counts them as known from its start.

**2028 (rules 9 to 11).** `data/supplement/primary_calendar_2028.csv`, as known on 2026-11-25: the DNC's early window
(South Carolina 22 January, Nevada 1 February, New Hampshire 8 February, New Mexico 15 February, Michigan 22 February,
Virginia 29 February; the Rules and Bylaws Committee on 24 July 2026, the full DNC in August), the RNC's order with no
dates (Iowa, New Hampshire, Nevada, South Carolina; 10 September 2026), and the dates that follow from state law. Where
the DNC's date and state law differ (New Mexico and Virginia Democrats), the DNC's date is used under rule 10's last
sentence.

**Agreed with the owner (2026-11-25).** Choices made while building, put to the owner afterwards and agreed:

1. A national party's date over state law where they differ (New Mexico and Virginia Democrats).
2. A 2028 stand-in date keeps the 2024 date's weekday and week of the month (Tuesday 5 March 2024 becomes Tuesday
   7 March 2028), not its day of the month.
3. Date changes collected for the seven open contests only, though rule 5 says every cycle.
4. The `convention` and `not_held` labels for calendar rows that are not votes of ordinary voters.
5. Matching a change to a calendar row by the date its last change produced, where the kinds differ.
6. 2028 Democratic rules: adopted and published (August 2026), so under rule 11 they replace the 2024 stand-ins.
   Loaded from Appendix B of the adopted Call (`data/supplement/primary_rules_2028_d.csv`): 3,774 pledged and 744
   automatic delegate votes, 4,518 in all, matching the Call's own totals. The automatic delegates follow
   office-holders and may change. Republican 2028 rules stay assumed.

PP-4's place before PP-10 (PP-10 takes its dates from this loader) is understood but not written into the plan, by
the owner's call.

## 3. State model (PP-5)

### Scope (the owner's choices, 2026-11-25, made before any rule below was drafted)

The four questions were put as options. These are the options chosen, as worded then:

- **Fitting.** "A short pre-registered list of fitted values (e.g. undecided split, error size, momentum strength),
  each fitted with the cycle being forecast left out, so PP-6 scores each cycle on values not fitted to it.
  Everything else fixed by judgment."
- **Withdrawals.** "Each forecast uses the field as known that day; a withdrawn candidate's support is shared out
  among those left. Simulated future withdrawals move to PP-7, which needs them for delegates."
- **Split.** "This session writes section 3 of PRIMARIES.md (the rules, pre-registered) and adds a new build card
  (PP-12) to plan.js. PP-6 would then need PP-12."
- **States with no polls.** "Each candidate's share relative to national, predicted from state demographics and
  region, then updated with how they did in states that have already voted (similar states weigh more). Also handles
  momentum. Territories and Democrats Abroad stay on the national average." PP-6 compares the method against a plain
  baseline: the state average where there is one, the national average otherwise.

**Where the rules depart from the last choice (agreed by the owner 2026-11-25):**

- There is no separate demographic prediction. Demographics and region enter only through similarity: a state's
  standing is borrowed from similar states that have voted or been polled (rule 10). Before any state has voted or
  been polled, every unpolled state sits at the national average. A fitted regression on demographics per candidate
  would need values fitted within each cycle, from very few states.
- States polled but not yet voted count as evidence too, at half the weight of a result (rule 9).

**Already seen:** the PP-10 report (section 1). In each open contest, between a third and two-thirds of the places that
voted had no state average. Rule 6 is marked as suggested by that report.

### Rules (written 2026-11-25 before anything was built or run; agreed with the owner the same day)

The owner agreed four questions put after the draft: the two departures above; the dates scored (rule 16);
leaving out one contest, not one year (rule 16); and a proportional undecided split (rule 6). Everything else was
written as a judgment and not put as a question, except three put to the owner in a third round the same day and agreed (rules 9, 11 and 16, marked).
After an advisor review the same day, before anything was built or run, rules 3, 6, 10, 11 and 16 were tightened
(each contest's own 30-day and 7-day dates, a flat other share before any result, the region term in d², the
own-average exclusion, a floor on the log loss).

**What is forecast**

1. **Contests.** Every main contest (section 2, rule 4) of the seven open contests, 2008 to 2024. Incumbent-party
   contests (2020 R, 2024 D) are built but neither fitted nor scored. The four contests whose results measure is
   "unclear" (North Dakota D 2008, American Samoa R 2012, Maine D 2016, Guam D 2024) are forecast but neither fitted,
   scored nor used as evidence. A contest with no date as known on the forecast date is not forecast that day.
2. **Measure and winner.** Each candidate's share by the contest's own measure (votes, or delegate equivalents for some
   caucuses), as in R12. The winner is the top candidate by that measure.
3. **Forecast dates.** On every voting day of the cycle, as of the morning (results of that day unknown, polls that
   ended that day included, as in section 1, rule 13), every contest still to come is forecast. Also, for each
   contest, on the days 30 and 7 days before it (only that contest is forecast on those days, unless they are
   voting days). The eve-of-contest forecast is the one made on its own voting day.
4. **As known.** The calendar as known on the forecast date (section 2, rule 5), the field as known (announced
   candidacies and withdrawals, `primary_candidates.csv`), results of contests already held, and polls that had ended.
   Main-contest flags are as held (section 2, "What was entered").

**From polls to a result share**

5. **Field.** The live candidates on the forecast date who have a national average. A candidate who withdraws is
   dropped from every later forecast; their support goes to the others by rule 6. Ballot access is not modelled: a
   candidate absent from a state's ballot (Clinton alone in Michigan's 2008 Democratic primary, Romney and Paul alone
   in Virginia's 2012 Republican primary) is forecast there all the same. Votes cast before a withdrawal (early and
   absentee ballots) are not modelled either.
6. **Undecided and other.** On the poll scale the live candidates' averages sum to less than 100. Each is scaled up
   proportionally, so that the live candidates sum to 100 less an "other" share. *Suggested by the PP-10 report*
   (winners finish above their averages). Proportional is a judgment: EC-2 adopted the raw margin for the general
   election, which splits the undecided evenly between two candidates, and an even split in points was the
   alternative, and the owner chose proportional.
   - **The other share** in a voted state is 100 less the summed shares of the candidates live on the morning of its
     vote. It therefore includes uncommitted, write-ins, minor candidates and votes for withdrawn candidates still on
     the ballot.
   - **The forecast uses** the mean other share over the cycle's voted states so far, each weighted equally.
      - **Before any result** it is 2 points in every cycle (judgment). A previous contest's other share was rejected
     as the default: late states with one live candidate count every other vote as other, which inflates it.
7. **Scale.** A candidate's standing in a state is r = log(state share / national share), both on the result scale.
   Shares are floored at 1 point before the log.

**A state's expected share**

8. **National standing.** The national average on the forecast date (section 1), on the result scale (rule 6).
9. **Evidence from other states.** For each live candidate there are two kinds of observation r_t, both on the result
   scale:
   - each state already voted, at weight 1: its result against the national average on the morning it voted;
   - each state with a current average (section 1, rule 12) that has not yet voted, at weight ½ (judgment): that
     average against the national average on the forecast date.
   Only the 50 states and DC count as evidence. Territories and Democrats Abroad have no demographics, and small
   electorates move a lot. Non-binding votes are not evidence: their fields often differ, as in Nevada's 2024
   Republican primary. Section 2, rule 4 left this to PP-5; the owner's call.
10. **Level and pattern.** The level is the weighted mean of r_t over all observations, by rule 9's weights: does the
    candidate run above or below their national polls everywhere? The pattern is each observation's gap from the level.
    A state s gets:

        prior r_s = β × level + (W / (W + κ)) × the kernel-weighted mean of the pattern,

    where W is the summed kernel weight (kernel × rule 9 weight) over the observations.
    - **The kernel** has the same form as EC-5's similarity, exp(−d² / 2m²), m the median distance between states.
      d² is the squared distance on six standardized measures, plus 1 (judgment) where the two states are in
      different census regions; this is the region term, and m is computed with it included. The measures are degree share, log median income, and the white, Black and
      Latino shares from `state_demographics.csv` (the year before the election, per
      `state_demographics_vintages.csv`), with the rural share from `state_rural_share.csv` (the census in force).
      These are DA-11's tables, not the seven Downballot measures in `state_similarity()`.
    - **β carries momentum.** After a candidate beats their polls in early states, national polls move too, so β
      below 1 avoids counting it twice.
    - **Territories and Democrats Abroad** take r = 0: the national average, as chosen.
11. **A polled state.** A state with its own current average blends it with its prior on the log scale: r_s = w ×
    own-average r + (1 − w) × prior r_s, where w = n / (n + λ) and n is the polls in that average (section 1's
    `n_polls`). Its own average does not enter its own prior, neither the level nor the pattern.
    - **A main contest held after a non-binding vote** (Nevada R 2024, Missouri R 2012, and the rest in section 2): the
      state's average stopped on the first vote (section 2, rule 7). That last average is used as its own, as of the
      first vote. The owner's call.
12. **Expected shares.** National share × exp(r_s) for each live candidate, rescaled to sum to 100 less the other share.

**Uncertainty and draws**

13. **Error.** In each draw, on the log scale:
    - **National shock.** Each candidate gets one national shock, the same in every state. Its SD is τ × √(days to the
      contest / 30), with days floored at 1.
    - **State shock.** Each candidate also gets one shock per contest: SD σ_p in a polled state and σ_u in an unpolled
      one, × 1.5 in a caucus (judgment). The state shocks are correlated across states by the kernel (rule 10).
    - **Totals.** Shares are re-normalised after the shocks. There are 10,000 draws.
14. **No updating within a draw.** A simulated early result does not move later states within that draw. The shared
    national shock and the correlated state shocks are what link them. (Judgment, for the first version.) Rule 16 scores
    contests one at a time, so this joint structure is never tested here. It is a judgment, checked at PP-7, which
    depends on it.

**Fitted values, and how**

15. **The list.** Point values β, κ, λ; spread values τ, σ_p, σ_u. Six in all, nothing else fitted.
16. **How.** Each open contest is left out in turn and the values are fitted on the other six by grid search, on grids
    written down before the run. Leaving out 2008 D still fits on 2008 R, the same year (the owner's call, over
    leaving out the whole year).
        - **Dates scored** (the owner's call): each contest's forecasts made 30 days and 7 days before it and on its own
      voting day, each taken as the latest forecast date on or before that day. Each contest is weighted equally, and
      each of its three dates equally within it. Far-ahead dates are not fitted: announced-only withdrawals leave a
      field there that later shrinks, and those misses would dominate the loss.
    - **Point values** are fitted by the mean squared error of candidate shares, in points. Every candidate live on
      the forecast date is scored against their share in the result, 0 if absent; a withdrawal before the vote is a
      real miss.
        - **Spread values** are fitted next, by the log loss of the winner, with the winner's chance floored at one
      draw in 20,000.
    - **Which places are fitted and scored** (the owner's call): the 50 states and DC only. Territories and Democrats Abroad
      are forecast with the fitted errors but neither fitted nor scored: they sit at the national average and would
      pull σ_u and τ toward their misses.
    - **Reporting.** The fitted values for each left-out contest are all reported. The 2028 values are fitted on all
      seven.

**Output**

17. **For every forecast date and contest:** each live candidate's expected share, 10th and 90th percentiles, and
    chance of winning; whether the contest was polled; and W. The draws are kept for PP-7's thresholds: shares per
    candidate per contest, in calendar order, with the national shocks shared.
18. **Baseline (for PP-6).** The state average where there is one, otherwise the national average, both on the result
    scale (rule 6). It gets its own τ, σ_p and σ_u, fitted the same way (rule 16).

**Known gaps and open questions**

- **Home states** are not in the first version. A candidate's home state is almost always polled, so rule 11
  covers it. A home-state bonus would need a hand-entered home state per candidate.
- **Caucus results as evidence for primaries,** and the reverse, are treated alike. 2008 D (Obama far stronger in
  caucuses) suggests they differ. Left open.
- **Judgments that could be fitted instead:** rule 9's half weight, rule 10's region penalty, and rule 13's caucus
  multiplier. Fitting any of them takes the list past six.

### Readings and grids for the build (PP-12, 2026-11-25)

Written before any forecast was compared with a result. Three things were computed first, none of which reads a
result: the kernel (rule 10) for each cycle, the summed kernel weight W a state gets from 1, 5, 15 and 30 other states,
and the number of polls in each last average (already in `primary_avg_last.csv`). They set the scale of the κ and λ
grids. The PP-10 report (section 1) had been seen: its 9-point average miss on the top two's margin is why the σ grids
run as wide as they do.

**Put to the owner as questions and agreed, 2026-11-25, before any run** (each agreed as proposed):

S1. **A live candidate with no line in a voted state's result** (rule 9 is silent; Obama in Michigan 2008, most of the
    field in Virginia 2012): no observation for that candidate from that state. Rule 7's floor would otherwise give
    r = log(1 / national share), a very large negative number, to the level of every later state. The other
    candidates' results there still count. The forecast and the scoring are unchanged (rules 5 and 16: forecast all
    the same, scored as 0).
S2. **Rule 11's n** is the candidate's own `n_polls` in the state's average (polls that name them), as the rule's
    wording has it, so w differs by candidate within a state. The alternative was the place's poll count, the same
    for every candidate.
S3. **Keeping the draws** (rule 17). Draws are not stored: 10,000 draws for every contest, candidate and forecast
    date is several gigabytes. A function rebuilds them from a fixed seed, identically each time, and a check
    confirms it. Committed: the summary table of rule 17.
S4. **The grids**, below.

**Grids (rule 16).** Point values, searched jointly (11 × 9 × 9 = 891 points):

| Value | Grid | Corners |
|---|---|---|
| β | 0, 0.1, 0.2, … 1.0 | 0: the level is ignored; 1: taken in full |
| κ | 0, 0.5, 1, 2, 4, 8, 16, 32, ∞ | 0: the pattern in full; ∞: no pattern |
| λ | 0, 0.5, 1, 2, 4, 8, 16, 32, ∞ | 0: a polled state is its own average; ∞: its own polls are ignored |

W is about 0.6 per observed state (the median kernel value between two states is 0.61 in every cycle, m = 3.1): about
3 with five states observed, 9 with fifteen, 18 with thirty. A last average has a median of 5 polls per candidate
(a tenth have 1, a tenth 26 or more).

Spread values, on the log scale, searched jointly after the point values are fixed (8 × 8 × 8 = 512 points):

| Value | Grid |
|---|---|
| τ (at 30 days) | 0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6 |
| σ_p | 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8 |
| σ_u | 0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 1.5 |

- **Ties** go to the first point in grid order (β slowest, then κ, then λ; τ, then σ_p, then σ_u; each ascending).
- **An edge.** A fitted value on the end of its grid is reported as such. No grid is extended or refined without the
  owner, and any such change is declared as suggested by the results.
- **Seed.** 2028, combined with the cycle, party and forecast date, so any forecast's draws can be rebuilt alone.
- **The spread fit** uses the same 10,000 standard draws for a forecast at every grid point. Scored one contest at a
  time, the winner's chance depends only on that contest's total SD (the candidates' shocks have the same SD, and
  re-normalising does not change who is top), so the kernel correlation plays no part in the fit.
- **The baseline** (rule 18) is the same code at β = 0, κ = ∞, λ = 0; only its three spread values are fitted.

**Readings not put as questions before the run.** After run 1 the owner was asked about the ones that move numbers
(S10, S11, S13, S24, S26) and agreed them as written; S9 was changed, as it says.

*Dates and the calendar*

S5. The 30-day and 7-day dates are counted back from the date the contest was held. The forecast made that day uses
    the calendar as known that day, so the days to the contest in rule 13 are to its date as then known. A contest
    with no date known that day, or known as cancelled, has no forecast that day and that date is not scored (the
    contest's other dates keep equal weight among themselves).
S6. A voting day (rule 3) is a day with any vote, main or non-binding, as held. A state has voted once its main
    contest's date is before the forecast date; contests on the forecast date itself are not evidence for each other.
S7. A state between its non-binding vote and its main contest has no current average (section 1, rule 12), so it is
    not half-weight evidence. Its last average still serves as its own (rule 11), set against the national average
    of the day of the first vote.
S8. A caucus, for rule 13's multiplier, is a main contest the calendar calls a caucus or a convention.

*Shares*

S9. The field (rule 5) is the candidates whose national line is live on the forecast date (section 1, rule 10 and
    R8) and who have a national average that day. **Changed after run 1** (the owner's call; see "What was built"):
    and who are in the candidate timeline and had announced, or were exploring, by that date. A candidate in the
    timeline with no date counts as announced, as in section 1.
S10. The other share (rule 6) is averaged over the main contests of the 50 states and DC held before the forecast
    date, those with a result. In each it is 100 less the summed shares of the field as it stood on the morning of
    that vote.
S11. The result scale: the field's averages are multiplied by one factor so that they sum to 100 less the other
    share. A state's average is scaled by its own factor, over the field candidates it names.
S12. A voted state's observation sets its result against the national average on the morning it voted, on the result
    scale as it stood that morning (that morning's field and other share). Only candidates in today's field are
    observed.
S13. A field candidate missing from a state's average takes the prior alone (w = 0) in that state, and that state's
    average is no observation for them elsewhere.
S14. With no observation at all, the prior r is 0 (the national average). W and the kernel-weighted mean leave out
    the state itself; the level leaves out only the state's own average (rule 11), so it is the same for every
    state that is not itself an observation.
S15. A polled state, for σ_p, is one with an average of its own that day (S7's included); every other is unpolled.

*Draws*

S16. Each candidate gets one standard national draw per forecast date, scaled by each contest's own horizon (τ ×
    √(days / 30)), so the national shock is perfectly correlated across contests of different dates. A path over time
    (independent increments) is the alternative, and matters only jointly: flagged for PP-7.
S17. State shocks are drawn per candidate, independently between candidates, with correlation across the 50 states
    and DC equal to the kernel. Territories and Democrats Abroad get independent shocks at σ_u (× 1.5 in a caucus).
S18. The other share is fixed within a forecast's draws. The expected share (rule 17) is rule 12's value, not the mean
    of the draws; the percentiles and the chance of winning come from the draws. A tie for top is split.
S19. The winner is the top candidate line in the result. A winner outside the field gets rule 16's floor.

*Fitting and outputs*

S20. A main contest with no result row is forecast but neither scored nor used as evidence; the count is reported.
S21. The committed forecasts of each open contest use the values fitted with that contest left out; the incumbents'
    contests use the values fitted on all seven. Every row names the values it used. The all-seven values, for 2028,
    are reported beside them.
S22. Outputs for 2012 and 2016 derive from the HuffPost file and carry its terms (`LICENSE-DATA.md`).
S23. **Checks.** A forecast is unchanged when every later poll, result, withdrawal and date change is deleted; changing
    a left-out contest's results leaves that fold's fitted values unchanged; the kernel has no negative eigenvalue;
    a hand-worked case for rule 10; the baseline corner returns the state average or the national one; the seed
    rebuilds the same draws.

*Added while the code was written, still before any forecast was compared with a result; not put as questions*

S24. **The squared error of a forecast** (rule 16) is the mean over the field candidates, so a contest counts the
    same whatever the size of its field. A contest's loss is the mean over its scored dates, and a fit's loss the
    mean over its contests.
S25. **The floor and the baseline.** Rule 7's 1-point floor sits inside r, so at the baseline's corner a candidate
    below 1 point in a state's average or nationally is not returned exactly at their state average. The check in
    S23 is made where every share is at least 1 point.
S26. A contest is forecast only until its date as then known has passed (reworded before any run; see "What was
    built").
S27. The spread fit and the committed chances use the same draws: a forecast date's standard draws are fixed by the
    seed whatever is forecast from them, so a fitted chance is the chance the table shows at those values.

### What was built (PP-12, 2026-11-25)

`src/model/primary_state.py` builds the model as the rules and readings above set them out. `Race(cycle,
party).forecast(as_of, values)` gives rule 17's table for any date, `.draws()` the 10,000 draws behind it, contests in
calendar order (S3), and `fit()` the values. Outputs in `data/processed/`: `primary_state_values.csv` and
`primary_state_forecasts.csv` (described in `DATA.md`; 42,232 rows, 4.7 MB, every forecast date of rule 3 for the model
and the baseline). `src/check_primary_state.py` runs S23's checks, and passes. The owner agreed to commit the whole table and to the line in
`LICENSE-DATA.md` for its 2012 and 2016 rows.

**One change to S23 as written.** "Every later date change is deleted" could not be done as such: the calendar file
holds each contest's date as held, so deleting its later changes does not give the date as known earlier. The check
instead hides from the model every contest not yet held, so that it can reach a date only through the loader as of
the forecast date (whose own check is `src/check_primary_calendar.py`). Writing that check changed S26 before any
run: as first coded, a contest was dropped once its known date had passed only if it was never held, which needs the
future to tell.

**The runs.** The fit was run twice, both times on the grids as written.

*Run 1* used S9 as first written. A listing of its field then showed people who were polled nationally but never
ran, kept by the averages until the first contest (section 1, rule 10): Gore (15 points) in 2008 D, Gingrich (8) in
2008 R, Giuliani (10) in 2012 R, Biden, Warren, Cuomo and Gillibrand (15, 6, 2 and 1) in 2016 D, Hillary Clinton and
Kerry (9 and 6) in 2020 D, and nine names at 2 points or less in 2024 R. They were in 62 of the 987 fitted forecasts,
all on the 30-day and 7-day dates of early states, took share in rule 6's scale-up and were scored against 0. Rule 4
says the field is announced candidacies. The owner chose the announced field and a rerun. The change was made with
run 1's losses already seen; it was found from the listing of the field, not from the losses.

*Run 2* is the model as it stands, and what the outputs hold. The point values are the same as run 1's in every
fold. Three spread values moved by one grid step (σ_u from 0.4 to 0.6 with 2012 R left out, τ from 0.3 to 0.4 with
2016 R left out and from 0.3 to 0.2 with 2024 R left out), and three of the baseline's.

Run 2:

| Left out | β | κ | λ | τ | σ_p | σ_u | Squared error (fit) | Log loss (fit) | Baseline τ | σ_p | σ_u | Squared error | Log loss |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2008 D | 0.6 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 158.4 | 0.527 | 0.4 | 0.3 | 0.4 | 164.7 | 0.544 |
| 2008 R | 0.7 | 0 | 0.5 | 0.2 | 0.3 | 0.4 | 159.1 | 0.484 | 0.3 | 0.3 | 0.4 | 166.6 | 0.494 |
| 2012 R | 0.6 | 0 | 0.5 | 0.3 | 0.3 | 0.6 | 168.6 | 0.520 | 0.3 | 0.3 | 0.6 | 174.6 | 0.528 |
| 2016 D | 0.6 | 0 | 0 | 0.4 | 0.3 | 0.4 | 150.7 | 0.527 | 0.4 | 0.3 | 0.4 | 154.0 | 0.538 |
| 2016 R | 0.9 | 0 | 0.5 | 0.4 | 0.3 | 0.4 | 160.0 | 0.538 | 0.4 | 0.3 | 0.6 | 169.8 | 0.557 |
| 2020 D | 0.7 | 0 | 0.5 | 0.4 | 0.3 | 0.4 | 161.6 | 0.550 | 0.3 | 0.3 | 0.6 | 169.2 | 0.561 |
| 2024 R | 0.6 | 0 | 0.5 | 0.2 | 0.3 | 0.4 | 166.0 | 0.592 | 0.3 | 0.3 | 0.4 | 174.3 | 0.609 |
| none (for 2028) | 0.7 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 160.7 | 0.534 | 0.4 | 0.3 | 0.4 | 167.6 | 0.548 |

Run 1 (superseded):

| Left out | β | κ | λ | τ | σ_p | σ_u | Squared error (fit) | Log loss (fit) | Baseline τ | σ_p | σ_u | Squared error | Log loss |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2008 D | 0.6 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 157.7 | 0.528 | 0.4 | 0.3 | 0.4 | 163.8 | 0.545 |
| 2008 R | 0.7 | 0 | 0.5 | 0.2 | 0.3 | 0.4 | 158.8 | 0.485 | 0.3 | 0.3 | 0.4 | 166.0 | 0.495 |
| 2012 R | 0.6 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 168.0 | 0.522 | 0.3 | 0.3 | 0.6 | 173.7 | 0.530 |
| 2016 D | 0.6 | 0 | 0 | 0.4 | 0.3 | 0.4 | 150.7 | 0.527 | 0.4 | 0.3 | 0.4 | 154.0 | 0.539 |
| 2016 R | 0.9 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 159.4 | 0.539 | 0.4 | 0.3 | 0.4 | 169.0 | 0.560 |
| 2020 D | 0.7 | 0 | 0.5 | 0.4 | 0.3 | 0.4 | 160.8 | 0.551 | 0.4 | 0.3 | 0.4 | 168.1 | 0.562 |
| 2024 R | 0.6 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 165.6 | 0.593 | 0.3 | 0.3 | 0.4 | 173.6 | 0.611 |
| none (for 2028) | 0.7 | 0 | 0.5 | 0.3 | 0.3 | 0.4 | 160.3 | 0.535 | 0.4 | 0.3 | 0.4 | 166.9 | 0.550 |

Both losses are on the contests each row was fitted on, not on the one left out: they say how the fit went, and are no
test. Scoring each contest on values not fitted to it is PP-6. (The check script also runs the fit twice on 300
draws, to compare a fold before and after its left-out contest's results are shuffled.)

- **On an end of its grid:** κ, at 0, in every fold of both runs (the pattern is taken in full, with no shrinkage; 0
  is the lowest value κ can take), and λ, at 0, with 2016 D left out. Reported as S4 requires; no grid was changed.
- **How flat the fit is** (run 2, all seven; squared error): 160.7 at the fitted point. β from 0.5 to 0.9 stays
  within 0.3 of it; β = 0 gives 163.2 and β = 1 gives 161.3. κ = ∞ (no pattern) gives 165.2. λ = 2 gives 163.6 and
  λ = ∞ (own polls ignored) 191.1. Everything at the national average gives 200.9. Seven contests do not pin β down.
- **By date and by whether the state was polled** (run 2, all-seven values; squared error, model against baseline):
  on the day, 71.6 against 70.9 in polled states (201 forecasts) and 251.2 against 282.5 in unpolled ones (124); 7
  days before, 100.0 against 100.4 (188) and 233.6 against 250.0 (139); 30 days before, 123.0 against 129.1 (135)
  and 228.8 against 228.4 (200). What the model adds on these fitted contests is in the unpolled states, close to
  the vote. A description on the fitted contests, not a test.
- **In the averages:** 123 of the 987 forecasts have a field of one candidate, which no fitted value moves. In no
  forecast was the winner outside the field or at the floor of rule 16.
- **S27 holds:** the fitted chance of each winner equals the chance in the committed table (291 forecasts compared).

**What was scored.** 345 main contests in the 50 states and DC have a usable result; 335 are fitted, on 987 forecasts.

- **No national average, so no field (rule 5):** 48 contest-dates, among them all three dates of 10 contests. These
  are late contests of races already settled, where no national poll fell in the 42-day window. All three dates:
  eight Republican contests of May and June 2008 (Idaho, Kentucky, Montana, Nebraska, New Mexico, Oregon, South
  Dakota, West Virginia) and the Democrats' Connecticut and Louisiana in 2020. The last two dates: Indiana, North
  Carolina and Pennsylvania R 2008, Utah R 2012, and Delaware, Kentucky, New Jersey and New York D 2020. The day
  itself: Kentucky and Oregon R 2024. The model makes no forecast there.
- **Measure unclear (rule 1):** North Dakota D 2008, Maine D 2016.
- **No result row (S20):** Hawaii and Wyoming R 2008, Missouri R 2012 (the caucuses after its non-binding primary),
  Wyoming R 2024, and DC R 2016, whose convention result is in the file with no date. Forecast, not scored, not
  evidence. Collecting them would be a data card's work.

**Flagged for the owner, not acted on**

- **The other share is large after an odd contest.** On 5 February 2008 the Democratic other share is 8.6 points,
  mostly from Michigan (Obama and Edwards off the ballot, 40% uncommitted). Rule 6 as written; every later forecast
  that cycle carries it.
- **Late contests with no national polls** have no forecast at all (above). A rule for them (carry the last
  national average forward, say) would be new.
- **S16** (one national draw scaled by horizon) and rule 14 are untested here and are PP-7's to check.

## 4. Backtest on past contests (PP-6)

### Scope (the owner's choices, 2026-11-25, made before any left-out forecast was scored)

Four questions were put as options. The options chosen:

- **Pass mark.** One mark, on the winner's log loss (rule 4 below); everything else is reported with no mark. A miss
  means the first version (PP-9) publishes the baseline's odds, not the model's.
- **A calendar not fitted on.** The test is the left-out-race forecasts already committed. A second reading refits
  with both parties of 2008, and of 2016, left out together, and scores those four races again beside the first.
- **A field of one candidate.** Out of the headline; the all-forecasts figures are reported beside it. (The question
  as put said these forecasts "score perfectly" for model and baseline. That holds for the winner's chance. Their
  squared error is not zero, only the same for both.)
- **If the test suggests a change.** One declared round: after the report the owner may choose one set of changes,
  written into this note before the rerun, and both runs are reported side by side.

### What had been seen when this was written

- **The fit's losses** (section 3, run 1 and run 2): the model's and the baseline's squared error and log loss on the
  contests each fold was fitted on, and on all seven. The model is below the baseline on both in every fold. The point
  values barely move between folds, so each left-out race's squared error is roughly implied by its fold's loss set
  against the all-seven loss, and much the same for the log loss. **The pass mark is therefore suggested by numbers
  already seen**, and is declared as such. No left-out score had been computed.
- **Section 3's descriptions on the fitted contests:** how flat the fit is, and the squared error by date and by
  polled or unpolled.
- **The PP-10 report** (section 1).
- **Choices settled with all seven races in view:** the grids, S9 as changed after run 1, and readings S10, S11, S13,
  S24 and S26, agreed after run 1. Leaving a race out removes it from the six fitted values, not from these.
- **Not seen:** calibration, the coverage of the 10th-to-90th range, the Brier score, any score by race on left-out
  values, and anything on the forecast dates that were not fitted.

### Rules (written 2026-11-25 before any score was computed)

Rules 1, 4, 6 and 10 carry the owner's four choices. The rest are judgments, put to the owner as a whole before the
run. (Corrected 2026-11-25, after the run: the choice on a field of one is rule 3, not rule 1, as rule 3 itself says.
The four are rules 3, 4, 6 and 10.)

**What is scored**

1. **The forecasts.** The rows of `primary_state_forecasts.csv` as committed (PP-12, run 2): each open contest's
   rows use the values fitted with that race left out (S21). Nothing is refitted for the headline. Before any score is
   printed the script confirms that every scored row's `values` names its own race, and that the scored set comes to
   335 contests and 987 forecasts, as in section 3.
2. **The scored set** is PP-12's (rule 16 of section 3; `scored_set()`): main contests of the seven open contests in
   the 50 states and DC with a usable result, on the days 30 and 7 before each and on its own day. The winner is S19's.
   Results are read through the model's own functions, not derived again.
3. **A field of one.** A forecast whose field has one candidate is out of the headline (the owner's call). A contest
   with no other scored forecast drops out of the headline with it. Every table also gives the all-forecasts figure,
   and the counts of each.

**The mark**

4. **Winner's log loss** (the owner's call; suggested by the fit's losses, as above). The loss of a forecast is −log
   of the chance given to the winner, floored at one draw in 20,000. A contest's loss is the mean over its scored
   dates in the headline; a race's is the mean over its contests; the pooled figure is the mean over all contests, each
   weighted equally (as S24). **The model passes if its loss is below the baseline's in at least 5 of the 7 races and
   in the pooled figure.** Equal is not below. A miss on either part is a miss.
5. **A miss** means PP-9 publishes the baseline's odds. No other figure in the report rescues a miss, and none turns
   a pass into a miss; the owner may still act on what the report shows, and says so if they do.
6. **The rerun** (the owner's call: one declared round). The mark is read on the first run. If the owner chooses a set
   of changes afterwards, it is written here before the rerun, the second run is reported beside the first, and its
   figures are described as following a change suggested by this test. A second run is no longer a test of anything it
   changed, and it does not turn a first-run miss into a pass (judgment; the standing rule that a diagnostic never
   rescues a fail). What PP-9 publishes after a rerun is the owner's call, written here.

**What is reported, with no mark**

Each for the model and the baseline, pooled and by race, and at 30 days, 7 days and the day; pooled figures also by
whether the state was polled (S15).

7. **Measures.**
   - **Winner's log loss,** as rule 4.
   - **Brier score:** the sum over the field's candidates of (chance of winning − 1 if they won, else 0)², weighted as
     rule 4.
   - **Squared error of shares,** as S24.
   - **Winner called:** the share of forecasts in which the candidate with the highest chance won.
   - **Coverage:** the share of field candidates whose result (0 if absent) lies from the 10th to the 90th percentile,
     ends included. 80% is the nominal figure. One count per candidate per forecast.
   - **Calibration:** every field candidate's chance of winning, in bins with edges at 0, 5, 15, 30, 50, 70, 85, 95 and
     100% (a chance on an edge goes to the upper bin; 100% to the last). For each bin: the count, the mean chance and
     the share who won. One count per candidate per forecast, pooled over races and dates, and once more on the day's
     forecasts alone. Candidates in one forecast are not independent, and no test is made.
8. **How the comparison is read.** As seven paired differences, one per race. The contests of a race share candidates
   and a national shock, so they are not separate tests, and seven are too few for a significance test. None is made;
   the seven differences are listed.
9. **By place in the calendar** (the card's question, described on the left-out forecasts). The headline's log loss
   and squared error by how many of the 50 states and DC had voted before the forecast date (S6): none, 1 to 4, 5 to
   19, 20 or more.
10. **The year left out** (the owner's call; second reading). `fit()` gains two folds: 2008 D and R left out together,
    and 2016 D and R together. Their fitted values are reported with any on a grid's end. The four races are forecast
    again on their scored dates at those values, model and baseline, and every measure of rule 7 is given beside the
    first reading's for those races. No mark. 2012 R, 2020 D and 2024 R are alone in their years and are unchanged.
11. **The other forecast dates.** Every row of the table for the 50 states and DC (rule 3 of section 3: every voting
    day, every contest still to come), with a field of two or more, by days to the contest as then known: 0, 1 to 7,
    8 to 14, 15 to 30, 31 to 60, 61 or more. Log loss and squared error, model against baseline, each row counted
    once. A description: these dates were not fitted, and a contest far ahead has many rows.
12. **Territories and Democrats Abroad.** Their forecasts on the day, where the results file has a usable result:
    log loss and squared error, counted apart from everything above. They sit at the national average in model and
    baseline alike, so the two differ only in their spread values.
13. **Not scored,** and listed as such: the 48 contest-dates with no forecast (late contests of settled races, so not
    a random gap), the two contests with an unclear measure and the five with no result row (section 3).

**Outputs**

14. `src/model/primary_backtest.py` writes one row per scored forecast and model to
    `data/processed/primary_backtest.csv` (the winner, the chance given to them, the losses, the reading) and prints
    the tables. It is run once for the first reading and once for the second; every run is reported here.

### What was run (PP-6, 2026-11-25)

The owner agreed the rules above as written, and rule 6's reading of the rerun, before anything ran.
`src/model/primary_backtest.py` scores the forecasts; `data/processed/primary_backtest.csv` holds one row per scored
forecast (described in `DATA.md`). The first reading ran once.

**The mark is met.** On the headline forecasts (a field of two or more: 303 contests, 864 forecasts), the model's
log loss is below the baseline's in 5 of the 7 races and in the pooled figure, 0.613 against 0.625. It is met with
nothing to spare on the count of races, and the pooled gap is 0.011. The mark was suggested by the fit's losses, as
declared above.

First reading, headline, each race on the values fitted without it (model, then baseline):

| Race | Contests | Log loss | | Brier | | Squared error | | Favourite won | | In the 10th-90th range | |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2008 D | 50 | 0.573 | 0.575 | 0.380 | 0.382 | 174.3 | 184.0 | 64% | 59% | 60% | 62% |
| 2008 R | 41 | 0.905 | 0.945 | 0.492 | 0.504 | 172.2 | 174.5 | 64% | 63% | 52% | 54% |
| 2012 R | 50 | 0.646 | 0.668 | 0.338 | 0.348 | 116.1 | 127.8 | 75% | 75% | 77% | 75% |
| 2016 D | 50 | 0.586 | 0.608 | 0.400 | 0.421 | 222.9 | 245.4 | 73% | 67% | 80% | 77% |
| 2016 R | 42 | 0.625 | 0.585 | 0.332 | 0.305 | 109.0 | 85.3 | 76% | 81% | 58% | 63% |
| 2020 D | 32 | 0.712 | 0.762 | 0.384 | 0.400 | 79.4 | 84.8 | 74% | 72% | 47% | 46% |
| 2024 R | 38 | 0.249 | 0.240 | 0.106 | 0.104 | 101.9 | 100.5 | 95% | 95% | 55% | 56% |
| Pooled | 303 | 0.613 | 0.625 | 0.351 | 0.356 | 144.3 | 148.9 | 74% | 73% | 60% | 61% |

- **The seven differences** (rule 8; log loss, model less baseline): −0.001, −0.040, −0.022, −0.022, +0.040, −0.050,
  +0.009. The same five races favour the model on the Brier score and on squared error. The model is worse in both
  2016 R (clearly, on every measure) and 2024 R (slightly). In 2008 D the two are level.
- **With fields of one included** (335 contests, 987 forecasts): log loss 0.549 against 0.560, Brier 0.314 against
  0.319, squared error 162.4 against 167.6, the favourite won in 77% against 75%, coverage 58% against 59%. The
  same five races favour the model. The baseline's 167.6 is the figure section 3 gives for it on all seven, as it
  should be: its point values are not fitted.
- **The ranges are too narrow.** A candidate's result lies from the 10th to the 90th percentile 60% of the time,
  against a nominal 80%, and the baseline's ranges are no better (61%). By date: 79% on the day, 63% at 7 days, 46% at
  30 days (baseline 79%, 63%, 48%). By race it runs from 47% (2020 D) to 80% (2016 D). Two possible reasons, neither
  tested: the spread values were fitted to the winner's chance, not to shares; and announced-only withdrawals leave
  candidates in the field at 30 days who are gone by the vote and are scored against 0.
- **The chances of winning are close to what happened** (every field candidate, all three dates; model, then
  baseline):

  | Chance | Count | Mean chance | Won | Count | Mean chance | Won |
  |---|--:|--:|--:|--:|--:|--:|
  | 0 to 5% | 1,441 | 0.7% | 1.0% | 1,414 | 0.8% | 1.0% |
  | 5 to 15% | 438 | 9% | 7% | 474 | 10% | 7% |
  | 15 to 30% | 342 | 22% | 18% | 335 | 22% | 19% |
  | 30 to 50% | 442 | 40% | 38% | 457 | 39% | 41% |
  | 50 to 70% | 350 | 59% | 63% | 332 | 59% | 60% |
  | 70 to 85% | 156 | 77% | 83% | 148 | 77% | 82% |
  | 85 to 95% | 141 | 91% | 96% | 144 | 90% | 93% |
  | 95 to 100% | 108 | 99% | 94% | 114 | 99% | 96% |

  From 5 to 50% candidates win a little less often than stated, and from 50 to 95% a little more: the middle of the
  scale is slightly underconfident. The top bin is the exception, 94% won at a stated 99% (six misses in 108; the
  baseline four in 114). On the day's forecasts alone the pattern is the same, on a third of the counts (the 30 to 50%
  bin: 41% stated, 34% won; the top bin 95% won at 98.5%). No test is made (rule 7).
- **By date** (log loss, squared error): on the day 0.516 against 0.537, and 112.0 against 123.3; at 7 days 0.615
  against 0.638, and 141.9 against 148.1; at 30 days 0.772 against 0.768, and 179.9 against 180.7. The model's gain
  is close to the vote. At 30 days there is none.
- **By whether the state was polled:** unpolled, 0.769 against 0.789 and 216.4 against 224.4 (361 forecasts); polled,
  0.524 against 0.523 and 84.6 against 83.6 (503 forecasts). As on the fitted contests in section 3, what the model
  adds is in the states with no polls. In a polled state it is no better than the state's average.
- **By place in the calendar** (rule 9; states voted before the forecast date; log loss, squared error): none, 0.810
  against 0.804 and 93.4 against 96.2 (85 forecasts); 1 to 4, 0.815 against 0.805 and 196.1 against 197.0 (294);
  5 to 19, 0.645 against 0.679 and 166.4 against 173.4 (223); 20 or more, 0.395 against 0.414 and 127.6 against 137.8
  (262). With fewer than five states voted the model is level with the baseline or slightly behind on the winner;
  from five on it is ahead on both.
- **The other forecast dates** (rule 11; every row, a field of two or more, a mean over forecasts; log loss, squared
  error): on the day 0.516 against 0.537 and 112.0 against 123.3 (277 forecasts); 1 to 7 days, 0.624 against 0.648
  and 137.5 against 145.1 (498); 8 to 14, 0.603 against 0.620 and 169.2 against 175.7 (322); 15 to 30, 0.713 against
  0.721 and 192.0 against 194.4 (932); 31 to 60, 0.791 against 0.785 and 240.1 against 244.3 (854); 61 or more, 0.727
  against 0.712 and 333.0 against 321.9 (1,044). Beyond 30 days the model is behind on the winner, and beyond 60 on
  shares too. These dates were not fitted.
- **Territories and Democrats Abroad** (rule 12): only 10 forecasts on the day have a usable result and a national
  average, 6 of them with a field of two or more. On those 6, log loss 0.743 against 0.603 and squared error 438
  against 422; on all 10, 0.446 against 0.362 and 271 against 260. Too few to read. Rule 12 said the two differ only
  in their spread values. That was wrong: a territory with polls of its own is blended with them under rule 11, at
  the model's λ against the baseline's 0, so the expected shares differ too.
- **Not scored** (rule 13): 48 contest-dates with no forecast, 10 contests on all three dates; North Dakota D 2008
  and Maine D 2016 (measure unclear); Wyoming and Hawaii R 2008, Missouri R 2012, DC R 2016 and Wyoming R 2024 (no
  result row). As in section 3.

**The second reading: the year left out** (rule 10; run once, no mark). `fit()` took two more folds, and section 3's
folds came out unchanged. The rebuilt forecasts of the four races match the committed table at the committed values
(3,974 rows) before any were rebuilt at the new ones.

| Left out | β | κ | λ | τ | σ_p | σ_u | Baseline τ | σ_p | σ_u |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2008 D and R | 0.6 | 0 | 0.5 | 0.2 | 0.3 | 0.4 | 0.3 | 0.3 | 0.4 |
| 2016 D and R | 0.9 | 0 | 0.5 | 0.4 | 0.3 | 0.4 | 0.4 | 0.3 | 0.4 |

κ is on the end of its grid, as in every fold. Against the race-left-out values, 2008 D's τ moves from 0.3 to 0.2
(baseline 0.4 to 0.3); 2008 R's β moves from 0.7 to 0.6; 2016 D's β moves from 0.6 to 0.9 and its λ from 0 to 0.5;
2016 R's are the same, and its baseline's σ_u moves from 0.6 to 0.4.

Headline forecasts of the four races, the race left out and then the year left out (model, baseline):

| Race | Log loss, race out | | Log loss, year out | | Squared error, race out | | Squared error, year out | |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 2008 D | 0.573 | 0.575 | 0.570 | 0.569 | 174.3 | 184.0 | 174.3 | 184.0 |
| 2008 R | 0.905 | 0.945 | 0.903 | 0.945 | 172.2 | 174.5 | 171.9 | 174.5 |
| 2016 D | 0.586 | 0.608 | 0.580 | 0.608 | 222.9 | 245.4 | 216.5 | 245.4 |
| 2016 R | 0.625 | 0.585 | 0.625 | 0.566 | 109.0 | 85.3 | 109.0 | 85.3 |
| The four | 0.663 | 0.669 | 0.660 | 0.663 | 172.1 | 176.0 | 170.3 | 176.0 |

- **The model's own figures barely move** with the same year's other party out of the fit: its log loss on the four
  goes from 0.663 to 0.660 and its squared error from 172.1 to 170.3. A calendar from a year not fitted on does it no
  harm.
- **The comparison narrows on the winner,** because the baseline's spread values change: the gap on the four goes
  from −0.006 to −0.003. 2008 D turns from just below the baseline (−0.001) to just above (+0.001), and 2016 R's
  deficit grows from 0.040 to 0.059. On this reading the model is below the baseline in two of the four races, not
  three. The mark is read on the first reading (rules 4 and 10); had it been read with the year left out, the count
  would be 4 of 7, a miss. 2008 D decides it, on a difference of a thousandth either way.
- **The deciding margin cannot be told from zero.** 2008 D's difference is −0.0014 on the first reading and
  +0.0010 on the second, each a mean over 150 forecasts whose own differences have a standard deviation of 0.107.
  Were the 150 independent, that mean would have a standard error near 0.009, six times the margin; they are not
  independent, which makes it larger. How much the 10,000 draws add was not measured (model and baseline share
  their standard draws on a date, so it is less than it would be otherwise), and no run on another seed was made.
  The verdict stands as registered, because rule 1 scores the committed table.
- **Calibration on the second reading** (the four races, every field candidate, all three dates; model, then
  baseline):

  | Chance | Count | Mean chance | Won | Count | Mean chance | Won |
  |---|--:|--:|--:|--:|--:|--:|
  | 0 to 5% | 738 | 0.7% | 0.8% | 745 | 0.8% | 0.8% |
  | 5 to 15% | 218 | 10% | 10% | 248 | 10% | 10% |
  | 15 to 30% | 232 | 22% | 19% | 207 | 22% | 19% |
  | 30 to 50% | 286 | 40% | 40% | 277 | 40% | 44% |
  | 50 to 70% | 270 | 59% | 59% | 248 | 60% | 54% |
  | 70 to 85% | 126 | 77% | 80% | 132 | 77% | 82% |
  | 85 to 95% | 74 | 90% | 96% | 74 | 90% | 92% |
  | 95 to 100% | 22 | 98% | 100% | 35 | 98% | 97% |
- **The other measures** (the four pooled, race out then year out, model against baseline): Brier 0.400 against
  0.402, then 0.399 against 0.399; the favourite won in 69% against 67%, then 69% against 67% (2016 D's falls from
  73% to 70%); coverage 60% against 62%, then 60% against 61%. By race, with the year left out (the race-left-out
  figures are in the first table):

  | Race | Brier | | Favourite won | | In the 10th-90th range | |
  |---|--:|--:|--:|--:|--:|--:|
  | 2008 D | 0.381 | 0.380 | 64% | 59% | 58% | 60% |
  | 2008 R | 0.491 | 0.504 | 64% | 63% | 52% | 54% |
  | 2016 D | 0.400 | 0.421 | 70% | 67% | 80% | 77% |
  | 2016 R | 0.332 | 0.290 | 76% | 81% | 58% | 61% |

**What the test does and does not show**

- The model meets the mark it was set, by the smallest count allowed, and the mark was itself suggested by losses
  already seen. The pooled gain on the winner is about 2% of the baseline's log loss. It is not a strong result.
- What the model adds is where it was built to add it: states with no polls, close to the vote, once five or more
  states have voted. In polled states, at 30 days and before five states have voted, it is level with the plain
  baseline.
- It is clearly worse in 2016 R. Nothing here says why, and no cause was looked for (rule 6: any change is the
  owner's one declared round).
- The share ranges are too narrow in model and baseline alike, most of all far from the vote. The chances of
  winning are much closer to what happened than the ranges are, apart from the top bin.
- A warning the fit prints (a log of zero in `win_chances`, so some candidate has an expected share of zero at
  some point) is in PP-12's code as built and is left alone. Which candidate was not looked up; with a log of minus
  infinity that candidate wins no draw.

**Put to the owner, not acted on:** whether to use the declared round (rule 6), and on what. Candidates the report
suggests, each of which would be declared as suggested by this test: the spread of shares (the ranges), the top of
the chance scale, and the dates beyond 30 days.

### The declared round: the share ranges (the owner's choice, 2026-11-25, after the report above)

The owner chose to use the round of rule 6, on the share ranges. Run 1's forecasts, values and scores stay in the repo
as they are; anything a change produces goes under its own label, so the verdict can be rebuilt.

**A diagnostic first** (written 2026-11-25 before it ran; run once, all of it reported). No change is proposed
before it: one total spread per forecast sets both the share ranges and the winner's chance, the chances are close
to what happened, and coverage on the day is 79%, so the shortfall is in the 30-day and 7-day forecasts. Those carry
more candidates (4.9 a forecast at 30 days against 3.2 on the day). The diagnostic asks whether the misses are
candidates who had left by the vote, the whole field moving together, or surviving leaders missing both ways. It
reads results already scored, so whatever follows from it is suggested by this test.

On the headline candidate rows of the first reading, for the model and the baseline, at 30 days, 7 days and the day:

- **D1.** The share of results below the 10th percentile, within the range, and above the 90th.
- **D2.** D1 split by whether the candidate was still in the field on the morning of the vote (section 3, S9) or had
  left it; and, of those who had left, how many have no line in the result.
- **D3.** D1 for candidates still in on the morning of the vote, split by the top two by expected share and the rest.
- **D4.** The other share: per forecast, 100 less the summed results of the forecast's field, set against the other
  share the forecast used. The mean and median difference, and the share of forecasts where it is more than 5 points
  either way.
- **D5.** The calibration table of rule 7 on the 30-day forecasts alone.

**What each outcome would mean** (written before the run):

- Mostly candidates who had left, scored at or near 0, with those still in above the 90th: no spread value mends
  this. It is the simulated withdrawals of PP-7. The proposal to the owner would be no change to the model, coverage
  among candidates still in at the vote as an added measure, and a reworded line on PP-7.
- The whole field off one way together: letting the other share vary in the draws would widen the ranges without
  moving the chances of winning.
- Candidates still in missing both ways: a change to the spread by horizon is defensible, at a cost to the winner's
  chance that would be put to the owner.

**The diagnostic, run once** (`primary_backtest.py --ranges`; 3,418 candidate rows in 864 forecasts). The model's
figures. The baseline's are within two points of them, except for trailing candidates still in, where more of the
baseline's fall within the range (72% against 69% on the day, 61% against 57% at 30 days).

| | Candidates | Below the 10th | Within | Above the 90th |
|---|--:|--:|--:|--:|
| **D1.** The day | 892 | 14% | 79% | 8% |
| 7 days | 1,054 | 25% | 63% | 12% |
| 30 days | 1,472 | 39% | 46% | 15% |
| **D2.** 7 days, had left by the vote | 155 | 93% | 7% | 1% |
| 7 days, still in | 899 | 13% | 73% | 14% |
| 30 days, had left by the vote | 558 | 85% | 12% | 3% |
| 30 days, still in | 914 | 11% | 67% | 22% |
| **D3.** Still in, top two: the day | 554 | 7% | 84% | 9% |
| 7 days | 548 | 7% | 78% | 15% |
| 30 days | 534 | 8% | 75% | 18% |
| Still in, the rest: the day | 338 | 24% | 69% | 7% |
| 7 days | 351 | 23% | 65% | 12% |
| 30 days | 380 | 15% | 57% | 28% |

- **D2: most of the shortfall is candidates who had left.** At 30 days, 558 of the 1,472 candidates forecast (38%)
  were out of the field by the morning of the vote, and 85% of them finished below their range: forecast at 8.4
  points on average, they got 2.3 (99 have no line in the result at all). At 7 days it is 155 of 1,054, at 10.6
  points forecast and 2.5 got. (Eight of the 558 are in contests with no national average on the day of the vote, so
  no field that morning: everyone forecast there counts as having left.) Among candidates still in, coverage is 67% at 30 days, 73% at 7 days and 79% on the
  day, and the misses at 30 days lean above the range (22% against 11%): those who stayed took up the support of
  those who left.
- **D3: the leaders' ranges are close to right.** For the top two still in, coverage is 84% on the day, 78% at 7 days
  and 75% at 30 days. The candidates behind them do worse: on the day and at 7 days about a quarter finish below
  their range (minor candidates fade), and at 30 days 28% finish above it.
- **D4: the field does not move together.** The other share in the result is within a point of the one the forecast
  used on average (mean difference 1.3 points on the day, 0.5 at 7 days, 0.7 at 30; medians within 0.3), and more
  than 5 points off in about a fifth of forecasts on the day and a tenth at 30 days.
- **D5: the chances at 30 days** (model; count, mean chance, won): 0 to 5%, 704, 0.6%, 1.3%; 5 to 15%, 191, 10%, 8%;
  15 to 30%, 157, 22%, 15%; 30 to 50%, 173, 39%, 42%; 50 to 70%, 135, 59%, 60%; 70 to 85%, 50, 77%, 84%; 85 to 95%,
  24, 91%, 92%; 95 to 100%, 38, 99%, 95%. Much as on all three dates; a wider spread at 30 days is not called for by
  the chances.

**Reading, against the outcomes written beforehand.** It is the first: candidates who had left, scored at or near
0, with those still in above the 90th. No spread value mends that; it is the future withdrawals the state model does
not simulate, which are PP-7's. What is left once they are set aside is smaller: 67% to 79% for candidates still in,
and 75% to 84% for the top two.

**The owner's decision (2026-11-25): no change to the model.** The round is closed with the diagnostic as its
result. There is no second run, so the first run is the only one and its verdict stands: the mark is met. Under
rules 4 and 5 that leaves PP-9 with the model's chances; the owner was not asked about PP-9 again.

- **An added measure, declared as suggested by this test:** coverage among candidates still in the field on the
  morning of the vote. 79% on the day, 73% at 7 days, 67% at 30 days (D2), against 79%, 63% and 46% for every
  candidate forecast.
- **Handed to PP-7:** the shortfall in the share ranges is future withdrawals, which PP-7 simulates. A smaller one is
  left among candidates behind the top two (57% to 69% within their range, D3), and is PP-7's to weigh when it reads
  viability thresholds from the draws.
- **Not taken up:** a wider spread by horizon (it would flatten chances that are close to what happened) and a wider
  range for trailing candidates. 2016 R, the top chance bin and the dates beyond 30 days were not looked into.

## 5. Delegates and nomination odds (PP-7)

### Scope (the owner's choices, 2026-12-02, made before any rule below was drafted)

Four questions were put as options. The options chosen, as worded then:

- **Withdrawals and the first version.** "Delegates only. State chances stay exactly as PP-6 scored them;
  withdrawals act only in the delegate layer." The state model (section 3) and its table are not changed.
- **Districts.** "Add district spread. Each district's share = statewide share plus a district deviation whose size
  is estimated from the 2016-2024 district tables."
- **Withdrawals.** "Small fitted rule. After each voting day, a candidate's chance of leaving depends on two or three
  things fixed in advance (e.g. delegate standing, wins so far, latest shares), fitted with each open contest left
  out."
- **Definitions.** "Pledged majority. Wins = a majority of pledged (bound) delegates by the end of the calendar, else
  'no majority'. Down to three = three or fewer announced candidates not yet withdrawn."

### What had been seen when this was written

- Everything listed as seen in sections 3 and 4, including PP-6's scores and the diagnostic on the share ranges
  (section 4, "The declared round").
- **The candidate timeline** (`primary_candidates.csv`), counted by contest: candidates in the field on the day of the
  first contest, and how many withdrew between the first and last contests. 2008 D 8 and 6, 2008 R 8 and 6, 2012 R 9
  and 6, 2016 D 3 and 1, 2016 R 12 and 11, 2020 D 11 and 10, 2024 R 8 and 6: 46 withdrawals in all. The date each
  nominee secured the nomination, from the same file.
- **What the delegate data holds.** District tables (`primary_delegate_units.csv`) with candidate votes by
  congressional district: 2016 D 41 places, 2016 R 22, 2020 D 37, 2020 R 15, 2024 D 40, 2024 R 19; none before 2016.
  Thresholds in `primary_delegate_rules.csv` for almost every Democratic place and for 15 to 22 of 56 Republican places
  a cycle; a majority trigger for 5 to 10. Of the Republican places in 2016, 6 of 14 proportional and 12 of 26
  winner-take-most have no threshold; in 2024, 4 of 9 and 12 of 27.
- **The hard totals** (`primary_delegates.csv`) summed by contest and candidate: 2008 D Obama 1,747.5, Clinton
  1,730.5, Edwards 32 and 908 uncommitted, against 3,566 pledged; 2016 D Clinton 2,205 and Sanders 1,846. Iowa D 2008:
  Obama 24, Clinton 14, Edwards 7 and 12 uncommitted, against caucus shares of 37.6, 29.4 and 29.7. The hard totals
  therefore reflect later tiers and, for Democrats in 2008, more than pledged delegates. The 2008 rows for Florida and
  Michigan (Clinton 73 and 84 uncommitted in Michigan).
- **Suspension dates one by one** for 2008 and 2016, and that 15 of the 46 withdrawals fall on a voting day itself
  (Biden and Dodd on the night of Iowa 2008, among them).
- **How the state model's draws are built** (`Race.draws()`): shares per draw, contest and candidate, contests in
  calendar order, from a fixed seed.
- **Not seen:** any district deviation, any fitted exit chance, any allocation of delegates from results or from
  draws, and any projection set against the delegates won.

### Rules (written 2026-12-02 before anything was built or run)

Rules 4, 9, 13 and 16 carry the owner's four choices. Everything else is a judgment, put to the owner as a whole
before the build and agreed on 2026-12-02, with one change at the owner's request: rule 8's polling input, n.

**What is simulated**

1. **Races.** The seven open contests of section 3 for anything fitted (rules 8 and 13), and 2028. The check
   (rule 19) is reported on the three extended contests PP-2 named, 2008 D, 2016 D and 2016 R, with no pass mark.
2. **Forecast dates.** Every voting day of the cycle, as of the morning (section 3, rule 3); for 2028, any date.
3. **The state model as it stands.** Each simulation starts from the state model's draws for that forecast date
   (`Race.draws()`, at the values S21 gives that race), as committed. Nothing in section 3 is refitted or changed.
4. **Withdrawals change only the delegate layer** (the owner's call). The state table, its chances and its ranges
   are as section 3 and PP-6 left them.

**Withdrawals inside a draw**

5. **Order.** Within each draw the contests still to come are run voting day by voting day, in calendar order as
   known on the forecast date. On each voting day the live candidates' shares are taken from the draw. Each candidate
   who has left by then is dropped, and their share is given to those still live in proportion (as section 3,
   rule 6). The other share stays as the draw has it.
6. **When a candidate can leave.** Only after a voting day's contests, on the simulated results of the voting days so
   far. A candidate who leaves is gone from the next voting day on. Withdrawals before the first contest are not
   simulated: a forecast made then keeps its field until the first voting day.
7. **The leader stays.** The candidate with the most pledged delegates after a voting day cannot leave on that day
   (ties: the higher summed share so far). Judgment: no nominee in the seven contests withdrew, and it keeps every
   draw's field from emptying.
8. **The exit rule.** After voting day d, a live candidate other than the leader leaves with probability p, where

       logit p = a + b1 × g + b2 × log(v) + b3 × w + b4 × log(n),

   - g: the candidate's pledged delegates won so far over the leader's, 0 to 1 (0 when the leader has none);
   - v: the candidate's mean share, in points, in the contests held on day d among the 50 states and DC (floored at
     1 point). If there were none that day, their mean on the last day there were;
   - w: 1 if the candidate has won any contest of the 50 states and DC so far (rule 11's winner), else 0;
   - n: the candidate's national polling average on the result scale (section 3, rule 6), floored at 1 point, as of
     the morning after day d. In a draw it is the forecast date's national share times the draw's national shock for
     that horizon (section 3, rule 13 and S16), rescaled over the candidates still live. Added at the owner's request
     (2026-12-02), before anything was fitted.

   Five values, fitted by maximum likelihood (judgment on the inputs; the owner chose a small fitted rule and asked for
   the polling input). Nothing else is fitted for the exit rule.
9. **Fitting it** (the owner's call: with each open contest left out). One row per candidate live on the morning of a
   voting day, other than that day's leader (rule 7), on each voting day from the first contest to the last, in the
   seven open contests. The event: the candidate's suspension date in `primary_candidates.csv` falls on that voting
   day or after it and before the next one (up to the last contest, for the last). A withdrawal on the night of a
   vote therefore follows that vote's results. g, v and w come from the real results and n from section 1's national averages; delegates won so far are the
   real results run through rules 11 to 15 with δ = 0, summed over the places voted by that day, so the fit and the
   simulation measure g the same way. The hard totals are not used here: they reflect later tiers (see what had been
   seen). The values are fitted with each open contest left out in turn, and once on all seven for 2028. All are
   reported, with the counts of rows and events.
   - **If the fit fails** (no convergence, or a slope beyond ±10 on standardized inputs, as when one input separates
     the exits), it is refitted with a ridge penalty of 1 on the four slopes, inputs standardized, and the failure
     is reported (judgment, written before any fit).
10. **The incumbent party's contests.** No exits are simulated. A sitting president's contest runs on the field as
    known.

**Shares by district**

11. **A contest's winner** is the top live candidate in it by the draw's share (ties split, as S18).
12. **District shares.** In each draw, each live candidate's share in a district is the state share times exp(δ),
    δ ~ N(0, σ_d²), independent across candidates, districts and draws. The live candidates' district shares are
    then rescaled to sum to the state's 100 less the other share. One σ_d for each party.
13. **σ_d** (the owner's call: estimated from the district tables). The standard deviation of log(district share /
    state share) over every candidate line in the 2016 to 2024 district tables for that party where the candidate has
    at least 5 points statewide (judgment: small shares are noisy on the log scale), shares floored at 1 point. Only
    congressional districts count (`unit` CD1, CD2 and so on). When a contest is checked (rule 19), σ_d is computed
    with that contest's own tables left out. Each σ_d is reported with its count of lines.
    - **Amended 2026-12-02, after the review and the second run** (the owner's call): the open contests' tables only,
      as rule 1 says for anything fitted. The incumbent party's contests (2020 R, 2024 D) are left out: a sitting
      president's share near 80% cannot vary much by district, which held σ_d down by about 11%.
14. **Districts and their delegates.** Where the district tables give each district's delegates for that cycle and
    party, those are used. Otherwise a state's district delegates (from the rules) are split evenly across its
    congressional districts, with remainders to the lowest-numbered (judgment). Places with no districts
    (territories, Democrats Abroad, states with one seat) have none.

**Allocating delegates**

15. **By the allocation class of section 2, rule 8**, as known on the forecast date, on the shares of rules 11 to 14.
    Rounding is by largest remainder within each pool of delegates (judgment: the parties' own rounding rules differ
    in detail).
    - **Proportional, Democrats.** District delegates by each district's shares, at-large and pledged party leaders by
      the statewide shares, among candidates at 15 points or more in that unit. If no one reaches 15, the threshold
      is the leader's share less 10 points (the DNC's rule).
    - **Proportional, Republicans.** All pledged delegates by the statewide shares, among candidates at or above the
      rules file's threshold (none if it gives none). A candidate over the majority trigger, where the rules file
      gives one, takes all of them.
    - **Winner-take-all.** All pledged delegates to the statewide winner.
    - **Winner-take-most or mixed.** By a rule entered by hand for each place in
      `data/supplement/primary_r_allocation_detail.csv`: for the district delegates and for the at-large delegates
      separately, one of winner-take-all, two-to-one (the winner two and the runner-up one, unless the winner passes
      the trigger), or proportional, with the threshold and the trigger. A place in this class with no entry is
      allocated as proportional above, and counted.
    - **The hand-entered file** covers every Republican place in the proportional and winner-take-most classes in
      2016 and 2024 (2016 for the check; 2024 is 2028's stand-in under section 2, rule 11), each with its Green Papers
      page and a note, since the rules file leaves many thresholds blank. Where it has an entry, the entry is used in
      place of the rules file's threshold and trigger.
    - **Unbound.** Its pledged delegates count towards the total but go to no candidate.
    - **No contest** (cancelled). As unbound (judgment).
16. **A pledged majority** (the owner's call). Pledged delegates are the total less the unpledged, as
    `primary_calendar.py` gives them. A candidate wins in a draw with more than half of the pledged delegates of all
    the cycle's places, unbound and cancelled ones included. A draw with no such candidate after the last contest is
    "no majority". Unpledged delegates (superdelegates, automatic delegates, unbound party members) are not modelled.
    - **Amended 2026-12-02, after the second run (the owner's call): seating as known.** A delegation a national party
      has sanctioned counts as the party had seated it on the forecast date, in its delegates and in the bar alike:
      not at all while stripped, at the weight and split the party set once it decided (a split it set replaces the
      allocation). The decisions are entered in `data/supplement/primary_seating.csv`, each with its source. The
      majority is read against the bar as known on the forecast date; the event a forecast is scored against is
      the majority on the last contest's date, under the seating known then. A forecast does not foresee a later
      seating decision. Written as a live round would need it (2027 on), not because it is expected to forecast
      better. For 2008 D (from the stored Green Papers pages): Florida stripped as of 5 October 2007 and Michigan on
      1 December 2007, both before the window opened; on 31 May 2008 both seated at half a vote, with pledged votes
      of Clinton 52.5, Obama 33.5 and Edwards 6.5 (Florida) and Clinton 34.5 and Obama 29.5 (Michigan). The full
      votes restored on 24 August came after the calendar. The Republican penalties of 2008 and 2012 are already in
      the rules file's totals, set by rule before each window, so the file needs no row for them.
17. **Delegates already won.** On a forecast date, each place that has voted carries the real results run through
    rules 11 to 15 with δ = 0 (as rule 9). For 2028, the published totals are shown beside them.

**Output**

18. **For each forecast date:** each candidate's expected pledged delegates at the end, the 10th and 90th
    percentiles, the chance of a pledged majority and the chance of "no majority"; each candidate's chance of still
    being in on each later voting day; and whether the field is down to three, the field being section 3's (S9:
    announced, not withdrawn, and with a national average that day). Minor candidates with no national average (Keyes
    in 2008, Binkley in 2024) do not count. **Nomination odds are published only when it is**, as PP-2 decided. 10,000 draws, as
    in section 3.

**The check (reported, no pass mark)**

19. **What is reported**, on 2008 D, 2016 D and 2016 R, with that contest left out of rules 9 and 13:
    - **The target.** Pledged delegates by place and candidate as first allocated, from the Green Papers' delegate
      tables (`primary_delegate_units.csv`, 2016 to 2024). 2008 has no such table in the repo, so 2008 D is read
      against the hard totals, which reflect later tiers and on which no candidate has a pledged majority (Obama
      1,747.5 of 3,566). Declared: 2008 D's C2 and C3 are read against that, and it has no C1.
    - **C1, the allocator alone.** Real results through rules 11 to 15 with no draws and δ = 0, against the target by
      place and candidate: the absolute miss in delegates per place, summed by contest. A build check: it reads no
      forecast. Run on 2020 D and 2024 R too, as a description.
    - **C2, the final delegates.** On each forecast date, where each candidate's final pledged delegates fall in the
      projection: below the 10th percentile, within, or above the 90th. The count of forecast dates on which the
      field was down to three.
    - **C3, the nominee's chance.** The chance of a pledged majority given to the eventual nominee on each forecast
      date, and to everyone else; the chance of "no majority" beside them. In 2008 D the event that happened, on its
      target, is "no majority".
    - **C4, the exit rule.** For the left-out contest, the expected and real number of withdrawals after each voting
      day. For all seven contests, the left-out log loss of the exit rule against an intercept-only rule.
    - **C5, the state ranges with withdrawals.** PP-6's coverage measure (section 4, D1 and D2), recomputed on the
      shares after rule 5. Reported only: rule 4 holds whatever it shows.
    - **C6, section 3's S16 and rule 14.** C2 and C3 rerun with the national shock as a path over time (independent
      increments between voting days, with the same total variance at each horizon) in place of one draw scaled by
      horizon. Reported beside the main run; the main run is the one built for 2028. Rule 14 is otherwise kept:
      results move later contests within a draw only through withdrawals.
20. **No round.** The check has no pass mark, so nothing in it adopts or rejects a change. Any change it suggests is
    put to the owner and declared as suggested by the check.

**2028**

21. Republican rules are 2024's until the RNC publishes 2028's (section 2, rule 11). Every 2028 forecast states how
    many pledged delegates sit in places with assumed rules, beside section 2, rule 12's counts.

**Known gaps**

- **2008 D's Florida and Michigan.** The rules file holds the totals the Green Papers give; the half-vote seating
  decided on 31 May 2008 is not modelled for earlier dates. (Closed by rule 16's amendment of 2026-12-02.)
- **Democratic district delegates in 2008 and 2012** are split evenly across districts (rule 14); the DNC's formula
  weights them by past Democratic vote.
- **Ballot access, votes cast before a withdrawal and momentum** are not modelled, as in section 3.
- **Superdelegates** are outside the count (rule 16), though in 2008 they decided the nomination.
- **Money.** Whether a candidate leaves surely depends on fundraising and on whether they fund themselves (the owner,
  2026-12-02). Neither is in the repo. The FEC's filings (monthly for presidential candidates in an election year)
  would be the source; adding them would be a data card, and a sixth input to rule 8 a change put to the owner.
- **Home states** (the owner's comment on the check, 2026-12-02). Kasich's miss in 2016 R is mostly Ohio's 66
  winner-take-all delegates, won at home. Section 3 has no home-state term (its known gaps: a home state is usually
  polled, so rule 11 covers it). Whether the data would find one is open: Kasich may be an outlier among recent
  home-state candidates, and 2016 R an outlier among contests. Not modelled; noted.
- **Unbound delegates in the bar** (found 2026-12-02, after the fourth run, in a description below). Rule 16 counts
  unbound places' pledged delegates towards the majority bar but gives them to no one. In 2008 R and 2012 R they are
  20% and 23% of pledged delegates: on the real results through the allocator Romney has 1,122 bound delegates against
  a bar of 1,143, so no draw can give him a majority, though he won with the unbound delegates' support. Since 2016
  the RNC has required binding (unbound places 4% of pledged delegates in 2016), so the owner chose not to amend or
  rerun (2026-12-02). Diagnostics may be added once the 2028 rules are known, for anything in them not seen or
  modelled before.

### What was built (PP-7, 2026-12-02), before the check was run

`src/model/primary_delegates.py` (the allocator, rules 11 to 17, and σ_d), `src/model/primary_nomination.py` (the exit
rule and the simulation, rules 5 to 10 and 18) and `src/model/primary_nomination_check.py` (rule 19).
`data/supplement/primary_r_allocation_detail.csv` holds the hand-entered Republican rules: 125 pools in 76 places
(2016 and 2024), read from the stored Green Papers pages, each with its page and a note quoting the rule.

**Readings made while building** (not put as questions):

- E1. A voting day, for rule 9, is a day on which any place held its main contest. A candidate is live on its morning
  if they are in the state model's field that morning (section 3, S9). So the exit rule is fitted only on candidates
  with a national average, as the simulation uses them: 39 withdrawals in 291 candidate-days, not the 46 counted when
  the rules were written (Dodd, Kucinich and Gravel in 2008 D, among others, had no national average).
- E2. Delegates so far (g) are the allocator's on the real results, every place with a result, territories included.
- E3. n is each field candidate's national average the morning after day d (or on d where their line has ended that
  night), scaled together to 100 less that morning's other share.
- E4. On the last voting day only a withdrawal that night is an event (Sanders' in July 2016 is not): after the last
  contest an exit changes nothing.
- E5. An uncommitted line in a result takes its delegates to no one (Michigan D 2008, 40%: Clinton gets 71, not all
  128).
- E6. Rules the five methods do not express are named in the file's `variant` column: two-to-one with one each to
  the top three when no one reaches the threshold (Tennessee, Texas, North Carolina 2024, Virginia 2024 districts);
  one delegate each at 15% with a majority taking the rest (Arkansas); shares of the total vote with the leftovers to
  the winner (New Hampshire; Michigan 2024, rounded down); a threshold that applies only when two or three reach it
  (Kansas 2016, Utah); a lone qualifier sharing with the runner-up (Texas statewide); Minnesota 2024's tiers by
  district. Judgments: delegates elected by name with a preference (Illinois, West Virginia 2016) go to the unit's
  winner; Minnesota 2024's leftover district delegate goes to the winner; a blank "none qualify" means proportional
  to all; a statewide trigger that takes every pool (Missouri and Minnesota 2016) is read on the statewide share.
- E7. A Republican place with no hand entry (2008 and 2012 only: 18 and 20 places) is proportional at the rules
  file's threshold with its majority trigger ("majority" read as 50). Virginia 2024's three leaders, entered with no
  method, are unbound.
- E8. σ_d divides a candidate's district vote by the district's whole vote (`unit_votes`): from 2020 the tables list
  only candidates who won delegates, so the listed votes come to 89% to 98% of the vote. Lines of candidates not
  listed are missing, which leaves σ_d short for trailing candidates (a gap).
- E9. Rule 19's target for 2016 is summed over the places whose table accounts for all their pledged delegates, and
  the projection in C2 over the same places. C6's path is built into the contest shares as well as into n: each
  contest takes the walk at its own horizon in place of the draws' √h × z, with the districts' and exits' random
  numbers the same in both runs.

**What had been seen before the check** (none of it a projection set against the delegates won):

- C1 as it went, with the allocator corrected between runs. As it stands (real results, statewide shares in every
  district; places whose table is complete): 2016 D 144 of 3,987 delegates allocated differently (3.6%), 2016 R 136 of
  1,715 (7.9%), 2020 D 264 of 3,845 (6.9%), 2024 R 26 of 1,343 (1.9%). The misses are where districts differ from the
  state (Missouri, Georgia, Wisconsin, Texas and New York Republicans 2016; California and Texas Democrats).
- σ_d: Democrats 0.152 over 2,094 district lines (2016 alone 0.136, without 2016 0.161); Republicans 0.214 over 1,470
  (2016 alone 0.217, without 2016 0.209). Mean deviation about −0.01 for both.
- The exit rule's values in every fold (below), and a first fit's.
- One smoke-test projection, 2016 D on 15 March, with no exits, while building (its numbers were printed).

**The exit rule fitted twice; for the owner.** The first fit used a general-purpose optimizer that reported no
convergence in six of the eight fits, though no input separates the exits (standardized slopes all under 1.1), so
rule 9's fallback fired and gave ridge values. It also counted, on the last voting day, any later withdrawal as an
event (E4). Both were changed after those values had been seen: the fit is now Newton's method, which converges in
every fold, and E4 was written. Neither run's values have been set against any withdrawal. The owner chose the Newton
fit for the check (2026-12-02). The values in use:

| Left out | a | g | log v | w | log n | Rows | Events |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2008 D | −0.011 | −0.596 | 0.086 | 0.429 | −0.884 | 261 | 36 |
| 2008 R | 0.163 | −1.418 | 0.107 | 0.102 | −0.808 | 237 | 35 |
| 2012 R | −0.131 | −2.206 | 0.274 | 0.530 | −0.821 | 231 | 34 |
| 2016 D | −0.017 | −0.790 | 0.174 | 0.383 | −0.923 | 266 | 38 |
| 2016 R | −0.214 | −0.465 | 0.079 | −0.015 | −0.761 | 231 | 28 |
| 2020 D | 0.774 | −1.324 | 0.195 | 0.816 | −1.327 | 246 | 29 |
| 2024 R | 0.243 | −0.942 | 0.020 | 0.496 | −0.923 | 274 | 34 |
| none (for 2028) | 0.085 | −1.051 | 0.129 | 0.377 | −0.908 | 291 | 39 |

The national average carries most of it: a candidate at 5 points nationally against one at 20 is about 3.5 times as
likely to leave on the odds scale (exp(0.908 × log 4)), other things equal. w comes out positive (winning a state
raises the chance of leaving), which is not plausible on its own; it is the most collinear input (with g and n), and
the fit is reported as it is.

### The check, run once (2026-12-02)

`python src/model/primary_nomination_check.py`, run once after the build report above. Outputs in `data/processed/`:
`primary_exit_values.csv` and `primary_nomination_check_*.csv` (described in `DATA.md`). No pass mark (rule 20).

**The exit values the run used** differ a little from the build report's table: the allocator's corrections before
the run (E5 and the statewide triggers) changed g. The largest move is 2012 R's g slope, −2.21 to −2.41. The run's
values, which the committed file holds:

| Left out | a | g | log v | w | log n | Rows | Events |
|---|--:|--:|--:|--:|--:|--:|--:|
| 2008 D | −0.014 | −0.629 | 0.089 | 0.436 | −0.883 | 261 | 36 |
| 2008 R | 0.159 | −1.402 | 0.103 | 0.099 | −0.802 | 237 | 35 |
| 2012 R | −0.146 | −2.414 | 0.284 | 0.582 | −0.809 | 231 | 34 |
| 2016 D | −0.025 | −0.876 | 0.180 | 0.397 | −0.918 | 266 | 38 |
| 2016 R | −0.224 | −0.556 | 0.085 | 0.003 | −0.755 | 231 | 28 |
| 2020 D | 0.764 | −1.391 | 0.198 | 0.824 | −1.319 | 246 | 29 |
| 2024 R | 0.234 | −1.018 | 0.025 | 0.509 | −0.916 | 274 | 34 |
| none (for 2028) | 0.077 | −1.126 | 0.133 | 0.390 | −0.902 | 291 | 39 |

σ_d with the checked contest left out: 2008 D 0.152 (no 2008 tables to leave out), 2016 D 0.161, 2016 R 0.209.

**C1, the allocator alone** (real results, statewide shares in every district; places whose table is complete):
2016 D 144 of 3,987 delegates allocated differently (3.6%), 2016 R 136 of 1,715 (7.9%); as a description, 2020 D 264
of 3,845 (6.9%) and 2024 R 26 of 1,343 (1.9%). Places whose table is incomplete are listed apart in the file. As in the
build report: the misses are where a district's result differs from the state's, which C1 by its rule cannot see.

**C2, the final delegates against the projection** (the share of candidate-dates where the final pledged delegates
fell below the 10th percentile, within, or above the 90th). The 2016 R target covers the 35 of 56 places whose table
is complete (1,653 of 2,363 pledged delegates), and the projection is summed over the same places (E9).

| | Candidate-dates | Below | Within | Above | Dates | Down to three |
|---|--:|--:|--:|--:|--:|--:|
| 2008 D (hard totals) | 51 | 2% | 94% | 4% | 21 | 19 |
| 2016 D | 49 | 0% | 96% | 4% | 24 | 24 |
| 2016 R | 80 | 6% | 88% | 6% | 20 | 9 |

- **Wider than nominal.** 88% to 96% within a nominal 80%. The rows are few and far from independent (the same
  candidates on successive dates), so this says the ranges are not too narrow, not that they are too wide.
- **The misses** (corrected after the review of 2026-12-02, which found the directions reversed and two misses left
  out). Kasich in 2016 R finished above his 90th percentile on 5 of the 6 dates to 5 March (within on 23 February):
  his expected delegates in the complete places ran from 6 to 58, and he won 88, most of them Ohio's 66 on 15 March
  (winner-take-all at home). Carson on 1 March finished below his 10th percentile (8 against 9), and Edwards in 2008 D
  on 29 January below his (32 against 34). Then the dates after a race was settled, when one candidate is left and
  the projection is a single number: Trump at 972 or 963 against the target's 940 from 10 May, Obama at 1,718 to
  1,735 against the hard totals' 1,748 on the last two dates; and in 2016 D on 14 June both Clinton and Sanders above
  their ranges, because six places with no usable result had dropped their 64 delegates (the review's first finding,
  E10). The settled-race misses are the allocator's own difference from the target on the real results (C1, and for
  2008 the later tiers in the hard totals), not forecast misses.

**C3, the nominee's chance of a pledged majority, and the chance of no majority**, on each forecast date (main run):

- **2016 D.** Clinton 0.69 on 1 February, 0.79 to 0.88 through March, 0.78 to 0.85 in April, 0.92 from 3 May, 0.99
  from 4 June. No majority at most 0.05. The field was two (down to three) on every date.
- **2016 R.** Trump 0.67 on 1 February, between 0.59 and 0.75 through 26 April, 0.86 on 3 May, 1.00 from 10 May (his
  rivals gone in every draw). No majority rose from 0.06 to 0.41 on 5 April (Wisconsin) and fell to 0.14 on 3 May.
  Cruz 0.21 on 1 February, 0.05 by 15 March. Odds would have been published from 22 March, when the field was down
  to three: Trump between 0.59 and 0.73 until 26 April.
- **2008 D, read against "no majority"** (its target: on the hard totals no one has a pledged majority). No majority
  0.10 on 3 January, 0.06 on 5 February, 0.24 on 4 March, 0.48 on 22 April, 0.70 on 3 May, 0.95 on 13 May, 0.99 on 20
  May and 1.00 from 1 June. Obama's chance of a pledged majority peaked at 0.56 on 4 March, was 0.005 on 20 May and 0 from 1 June.

**C4, the exit rule.** Left-out log loss against an intercept-only rule fitted on the same six contests:

| Left out | Rows | Withdrawals | Exit rule | Intercept only |
|---|--:|--:|--:|--:|
| 2008 D | 30 | 3 | 0.217 | 0.332 |
| 2008 R | 54 | 4 | 0.314 | 0.290 |
| 2012 R | 60 | 5 | 0.304 | 0.306 |
| 2016 D | 25 | 1 | 0.097 | 0.226 |
| 2016 R | 60 | 11 | 0.404 | 0.492 |
| 2020 D | 45 | 10 | 0.626 | 0.573 |
| 2024 R | 17 | 5 | 0.661 | 0.707 |

Better than the intercept in five of seven, worse in 2008 R and 2020 D (Super Tuesday 2020, when the field
collapsed around one candidate within days). Expected against real withdrawals over the checked contests: 2008 D 2.2
against 3, 2016 D 1.3 against 1, 2016 R 8.5 against 11. The rule leaves too few in 2016 R, most of the shortfall on
the first three voting days (5.1 expected, 7 real).

**C5, the state ranges with withdrawals** (reported only; rule 4 holds). The share of results within the 10th to
90th percentile, the 50 states and DC, against the state model's own ranges on the same rows (`primary_state_forecasts.csv`):

| | The day | 7 days | 30 days |
|---|--:|--:|--:|
| 2008 D, with withdrawals | 83% | 83% | 89% |
| 2008 D, state model | 83% | 61% | 45% |
| 2016 D, with withdrawals | 83% | 78% | 92% |
| 2016 D, state model | 83% | 80% | 76% |
| 2016 R, with withdrawals | 79% | 83% | 85% |
| 2016 R, state model | 79% | 71% | 36% |

The day is the same by construction (no exit can fall before it). At 30 days the shortfall PP-6 found is gone in
these three contests. Candidates still in at the vote: 83%, 91% and 79% within at 30 days.

**C6, a national shock as a path over time.** Almost no difference. C2's counts are the same but for one 2016 R row;
any candidate's chance moves by at most 0.034 on any date (2016 D 0.69 against 0.71 on 1 February; 2016 R 0.67 against
0.69), and no majority by at most 0.03. On these contests, S16 and rule 14 as built make no material difference.

**Reading.** No mark, so no verdict. The delegate ranges are not too narrow, and on the extended contests the
nominee's chance and the chance of no majority moved the way the races did: 2008 D towards no pledged majority from
March, 2016 R's contested-convention risk peaking in early April. Simulated withdrawals mend the state ranges at 30
days, which was PP-6's finding. The exit rule beats a flat rate in five of seven contests but leaves too few early
exits in a crowded field (2016 R) and misses a sudden consolidation (2020 D). No change is proposed; any would be put
to the owner as suggested by this check.

### The review, and a second run (2026-12-02)

A Neon agent (Gemini 4) reviewed PP-7 before #163 was merged; the review is on the pull request. The owner accepted
the bug fixes and deferred the exit rule's rework. Everything below was changed after the first run had been seen,
so the second run is declared as such and reported beside the first, which stays as it was (its files, and the
tables above). Rule 20 holds: no change here adopts anything on a pass mark.

**Fixed (bugs: the code did not do what the rules say):**

- **E10. A place that has voted but has no usable result keeps its delegates** (the review's first finding): from
  the Green Papers' first allocation where a table has the place, otherwise allocated on the national average on the
  result scale that day. Before, such places (territories, Maine D 2016, DC and the Northern Marianas R 2016, Wyoming
  R 2024) dropped to no one once their date had passed, while still counting in the majority bar: that alone gave
  2016 D, a two-candidate race, up to 0.05 of "no majority". It also changes g, so the exit rule was refitted (its
  values move in the third decimal).
- **The top-three district rule** (Oklahoma and Washington) now leaves the district to a winner over the trigger, and
  takes `sole_qualifier_takes_all` from the file instead of forcing it; Washington's districts have the page's
  top-three fallback when no one qualifies (it had been left blank).
- **Two-to-one with one live candidate left** gives that candidate the district.
- **Rule 8's v before the first simulated day** comes from the last voting day with a usable result.
- **Rule 7's tiebreak** sums shares over the 50 states and DC only; **rule 18's** chance of still being in on each later
  voting day is in the summary.

**Not changed, and why:**

- **σ_d** still includes the incumbent-party tables (2020 R, 2024 D), as rule 13 says ("every candidate line in the
  2016 to 2024 district tables"). Rule 1 says the open contests for anything fitted. Leaving the incumbents out would
  raise σ_d by about 11% (2016 D left out: 0.161 to 0.182; 2016 R left out: 0.209 to 0.236). Open, for the owner, with
  the exit rule's rework.
- **The exit rule** (deferred to the round with DA-14's money data, the owner's call). The review's points, recorded
  here: five values on 39 withdrawals, with only the national average clearly apart from noise (the others' z under
  1.1); log v positive in every fold as well as w; and a chance of leaving applied after every voting day, however few
  delegates it decides. Over 2016 D's 23 voting days a runner-up at Sanders' standing leaves in about 60% of draws,
  where he never left: the 1.26 withdrawals expected in 2016 D are mostly his. **So C5's gain at 30 days is partly this
  false attrition, not better ranges**: 2016 D's coverage rose from 76% to 92% though no one left after 1 February,
  because many draws hold a Sanders who has gone. 2008 D's and 2016 R's gains rest more on real exits (6 and 11 of
  them), but the same mechanism is in them too. The reading under C5 above is to be read with this.
- Rule 11's ties (argmax, not split) touch only exact ties, which do not occur in the draws or the results; rule
  21's count of delegates under assumed rules is for the 2028 forecast, not built yet.

**The second run** (`python src/model/primary_nomination_check.py run2`; files ending `_run2`):

| | Run 1: below / within / above | Run 2 |
|---|--:|--:|
| C2, 2008 D | 2% / 94% / 4% | 6% / 90% / 4% |
| C2, 2016 D | 0% / 96% / 4% | 2% / 96% / 2% |
| C2, 2016 R | 6% / 88% / 6% | 8% / 86% / 6% |

- **C2.** The new misses are all on settled or nearly settled dates, where the projection is nearly a single number
  and the allocator's own difference from the target decides it: Clinton and Obama in 2008 D on 1 and 3 June (the
  places now kept moved them a few delegates off the hard totals), Rubio in 2016 R on 15 March (157 to 328 against
  153), and 2016 D on 14 June (Sanders 1,842 against 1,829 to 1,836).
- **C3.** 2016 D: no majority 0.00 on every date (it was up to 0.05); Clinton 0.69 on 1 February, as before, and 0.94
  to 0.97 in May. 2008 D: no majority rises more slowly (0.19 on 4 March, 0.39 on 22 April, 0.60 on 3 May, 0.96 on
  20 May, 1.00 from 1 June); Obama's chance of a pledged majority peaks at 0.58 on 4 March. 2016 R within 0.01 of the
  first run on every date.
- **C4, C5 and C1** are unchanged to the figures reported (C1 reads only places with a result; C5's shares move only
  through the exit rule's third-decimal change). **C6** still makes no material difference (at most 0.034).

### Third and fourth runs (2026-12-02): two amendments by the owner

Both were decided by the owner after the second run had been seen, and both are declared as such. Each run's files
carry its label (`_run3`, `_run4`); the earlier runs stay as they were.

**Run 3: σ_d from the open contests only** (rule 13 as amended). σ_d with the checked contest left out: 2008 D 0.162
(was 0.152), 2016 D 0.182 (0.161), 2016 R 0.236 (0.209). Nothing moved materially: C2's counts are the same in all
three contests, no candidate's chance of a majority moves by more than 0.004, and C4 and C5 are unchanged. Statewide
uncertainty dominates whole-race delegate totals; the district spread barely reaches them.

**Run 4: delegations seated as known** (rule 16 as amended). Only 2008 D has seating decisions, so 2016 D and 2016 R
move by at most 0.004 (through the refitted exit rule). In 2008 D the bar is 1,626.5 until 31 May (Florida and
Michigan stripped) and 1,704.75 from then (both seated at half, as split). On the hard totals as seated on 3 June,
Obama has 1,743.5: **the event is now a pledged majority for Obama**, not "no majority".

The chance of a pledged majority, 2008 D, run 4 (run 3's figure for Obama in brackets):

| Date | Obama | Clinton | No majority |
|---|--:|--:|--:|
| 3 January (Iowa morning) | 0.21 (0.18) | 0.67 | 0.10 |
| 5 February (Super Tuesday morning) | 0.42 (0.33) | 0.56 | 0.02 |
| 9 February | 0.57 (0.36) | 0.39 | 0.04 |
| 19 February | 0.71 (0.51) | 0.24 | 0.04 |
| 4 March | 0.80 (0.58) | 0.15 | 0.05 |
| 22 April | 0.88 (0.47) | 0.05 | 0.07 |
| 13 May | 0.98 (0.08) | 0.00 | 0.02 |
| 1 June on | 1.00 (0.00) | 0.00 | 0.00 |

- **When the model saw it.** Clinton was the favourite until the morning of Super Tuesday (0.56). Obama was the
  favourite from 9 February (0.57), the first forecast with Super Tuesday's results in, above 0.8 from 4 March and
  above 0.95 from 13 May. Under the first counting (Florida and Michigan in full, Michigan's uncommitted delegates to
  no one) the same draws had given him at most 0.58 and then 0 from 1 June. The difference is the counting rule, not
  the forecast: most of it is that a stripped delegation no longer counts towards the bar.
- **C2 is worse for 2008 D** (below / within / above: 6% / 76% / 18%, against 6% / 90% / 4%). Before 31 May the
  projection, as rule 16 requires, counts Florida and Michigan for nothing, while the target counts them as seated on
  3 June: 87 votes for Clinton and 63 for Obama that no forecast made before 31 May could include. So Clinton is
  above her range from 22 April and both are from 13 May. This is the cost of reading forecasts as known against an
  outcome set by a later decision, and it is the point of the rule: a live forecast in 2027 would be in the same
  position.
- **C4 and C5.** The exit rule was refitted, since g changes in 2008 D's rows (Clinton's Florida delegates no longer
  count before 31 May); the g slope moves by up to 0.36 (2020 D left out; 0.18 to 0.32 in five other folds) and the national input's by 0.02 or less.
  C4's comparison with a flat rate is unchanged (five of seven). C5 for 2008 D moves (83%, 70% and 95% within on the
  day, at 7 and at 30 days, against 83%, 83% and 89%), through the exit rule; 2016 D and 2016 R are unchanged.

### A description outside the check: the favourite in all seven contests (2026-12-02)

Asked by the owner after the fourth run, and run with its settings (each contest on values fitted without it) on every
voting day of all seven open contests. In-sample in the sense that matters (the rules were written knowing how these
races ended), and outside rule 19's three contests, so a description, not a check. "Wrong" here: on a forecast date
the favourite for a pledged majority is not the eventual nominee, or "no majority" is rated above every candidate.

- **2008 D.** Clinton favourite until the morning of Super Tuesday; Obama from 9 February (as in run 4).
- **2008 R.** McCain at 0.04 before Iowa and New Hampshire (Huckabee about 0.2, "no majority" above both). McCain
  first among candidates from 15 January, but below "no majority" until 9 February, after Super Tuesday and Romney's
  withdrawal (0.75); 0.47 again on the morning of 4 March, the day he clinched, then 1.00 once Huckabee left. So the
  comeback hindsight sees shows up about a month late. Part of the March dip is the unbound delegates in the bar.
- **2012 R.** Gingrich favourite on the morning of Iowa (0.54, from his December national lead); Romney favourite
  from 10 January to 7 February; then "no majority" from 28 February to 24 April and again at the end (Romney 0.10 in
  early April, 0.08 after the last contest). Mostly the unbound delegates in the bar (known gaps, above).
- **2016 D, 2016 R, 2024 R.** The eventual nominee favourite on every date (Trump in 2024 at 0.99 from the first).
- **2020 D.** Biden 0.41 on the morning of Iowa, then 0.10, 0.06 and 0.10 on the mornings of New Hampshire, Nevada and
  South Carolina; Sanders favourite from 22 February to the morning of Super Tuesday (0.29 to 0.38), with "no majority"
  above both. Biden 0.70 after Super Tuesday, 1.00 once Sanders left. The consolidation around Biden after South
  Carolina was not foreseen, and 2020 D is where the exit rule did worst (C4).

## 6. Ageing polls out smoothly (PP-14)

### Scope (the owner's choices, 2026-12-02, made before anything below was built or run)

The owner treats this as calibration, not fitting. A forecast that jumps because a poll has left the sample is
something the model should not do in practice. Some removal of the cliff is adopted provided it does not materially
worsen fit. Ideally it touches the forecast only on the days around a poll's exit, so every other day is roughly
unchanged. Four questions were put as options. The options chosen:

- **The candidate.** An edge taper, with all six fitted values held. The card's candidate (`n_eff` = the sum of the
  polls' recency weights, λ refitted) is run beside it as a description, with no adoption from it. It changes w on
  every day, not just near an exit.
- **The scope.** All three ways a poll leaves (below) and every effect of its leaving except the national average. The
  baseline is tapered too, so PP-6's comparison stays like-for-like.
- **The fade length.** F = 14 days.
- **The adoption rule.** A pooled tolerance on PP-6's headline (rule 9 below). The race count is reported, not required.

### What had been seen when this was written

- **PP-7's finding** (section 5 and the card). On 5 April 2016 New Jersey lost its last Republican poll (corrected
  after the run: it left on 29 March; 5 April was the first forecast date without it). Trump's
  forecast there fell from 59 to 40, and his chance of its 51 winner-take-all delegates from 0.78 to 0.46.
- **The card's count.** 204 changes from polled to unpolled between forecast dates of the committed table, with mean
  moves of 5 to 8 points. Confounded with everything else that changed between those dates.
- **A count of exits by cause** (a scratch script, not committed). It is an approximation: it uses poll end dates only,
  with no thinning and no candidate lines, on every day from 30 days before the first contest to each state's vote. It
  found days on which a state lost its last poll. 66 came through the 42-day window after the first contest and 36
  through the 60-day rule before it. 23 came on the first contest's own morning, when the window shrinks from 180 days
  to 42; 2024 R had 10 of them. There were also 412 days on which a state lost some but not all of its polls.
- **Everything PP-6 and PP-7 reported** (sections 4 and 5). No forecast under any taper had been computed.

### The three exits and the four effects

A poll leaves a state's average in one of three ways, all from section 1:

- **The window** (rule 9). From the first contest, 42 days.
- **The 60-day rule** (rule 12). Before the first contest a state's average needs a poll from the past 60 days,
  although the window is 180 days.
- **The switch** (rules 8 and 9). On the first contest's morning the window shrinks from 180 days to 42, and every
  poll 43 to 180 days old leaves at once.

A poll's exit has four effects in the state model (section 3), each a step today:

- **w** (rule 11): the weight on the state's own average.
- **The state shock** (rule 13): its SD switches from σ_p to σ_u when the last poll leaves.
- **Evidence** (rule 9): the state stops being a half-weight observation in every other state's prior. With κ = 0
  fitted, that passes straight into the pattern.
- **The average itself** (section 1, rule 7): when the polls left behind are old too, their weights are close and the
  average moves.

### The review (Neon, 2026-12-02), before anything was built or run

The draft below was reviewed by the Neon agent through Antigravity (agy conversation
72eceb8a-abb1-4111-9184-451c0535e683). It confirmed the exit dates and every plugged-in figure, and found five gaps:

- **The pollster count.** k (section 1, rule 7) stayed an integer, so a surviving poll's weight jumped by √(k/(k − 1)).
- **Spillover.** With κ = 0 in every fold, a fading state moves every other state's prior through evidence. The draft's
  claim that other days are unchanged was wrong: some state is fading on most days.
- **The fade was per state, not per candidate.** A candidate's last poll can leave while a newer poll that omits them
  keeps the state's fade at 1. At λ = 0 the taper then did nothing.
- **The fit tolerance was diluted.** It was pooled over forecasts the taper does not touch, and there was no comparison
  with the tapered baseline.
- **The stability bar** asked for any improvement at all, and left out the chance of winning.

It also listed clarifications to the definitions. The owner agreed every fix the same day, kept the fade in the
evidence (spillover measured, not removed), and kept the tolerances, anchored to the exact figures and with the
tapered-baseline condition added. The rules below are the revised text. Nothing had been built or run.

### Rules (written 2026-12-02 before anything was built or run; revised after the review the same day)

**The taper (candidate T)**

1. **When a poll leaves.** On a forecast date d, poll i (end date e_i, in a place's thinned window) leaves on the first
   day it would be outside the window if nothing else changed. With fc the first contest (as held, the date rule 8
   already uses):

   $$D_i = \min\big(\max(fc,\ e_i + 43),\ e_i + 181\big)$$

   This covers the window both before the first contest and after it, and the switch. A 50-day-old poll seen 10 days
   before fc leaves on fc (`max(fc, e+43) = fc`). A poll ending 5 days before fc leaves at e + 43.
   - **The average ends** on the first day it would be empty, which adds the 60-day rule:

     $$D_{place} = \min\big(e_{newest} + 61,\ \max_i D_i\big)$$

   - **A candidate's line in the place ends** when the last poll naming them leaves, or when the average ends, if
     that is earlier: $D_c = \min\big(D_{place},\ \max_{i \ni c} D_i\big)$. Where every poll names c, D_c = D_place.
   - **The cause of an exit**, for reporting, is taken in this order:
     - the 60-day rule, where D_place = e_newest + 61 < max_i D_i;
     - otherwise the switch, where D = fc;
     - otherwise the window.
2. **The fade.** With F = 14 days:

   $$c_i = \min\big(1,\ (D_i - d)/F\big), \qquad g_c = \min\big(1,\ (D_c - d)/F\big), \qquad g = \min\big(1,\ (D_{place} - d)/F\big)$$

   - c_i is a poll's count, g_c a candidate's and g the place's.
   - Each is 1 until 14 days before the exit, then falls by 1/14 a day, and reaches 1/14 on the last day the poll, line
     or average is in.
   - **In a fade zone** means D − d < 14.
3. **w.** For each candidate c, with n_eff the sum of c_i over the polls naming c in the place's window:

   $$w_T = g_c \cdot \frac{n_{eff}}{n_{eff} + \lambda}$$

   λ = ∞ still gives 0. λ = 0 (the 2016 D fold and the baseline) gives w_T = g_c, so the taper works there too. A taper
   on the count alone would leave w = 1 until the last day.
   - **Plugged in**, one poll after the first contest, λ = 0.5. Up to 29 days old, w = 0.667, as today. At 35 days,
     c = g_c = 8/14 and w = 0.571 × 0.571 / 1.071 = 0.305. At 41 days, c = 2/14 and w = 0.032. At 42 days, w = 0.009.
     At 43 days, 0, as today. At λ = 0 the same days give 1, 0.571, 0.143, 0.071, 0.
   - **Two polls, one fading** (ages 30 and 5, both naming c, λ = 0.5): n_eff = 13/14 + 1 = 1.929, w = 0.794. Today w
     is 0.800 and falls to 0.667 when the old poll leaves.
   - **A candidate dropped from a newer poll** (an old poll names c, a fresh one does not, λ = 0): today w = 1 until the
     old poll leaves, then 0. Under T, w = g_c, which falls over the poll's last 14 days.
4. **The state shock.** In place of rule 13's switch, the variance is blended by the place's g:

   $$\sigma_s^2 = g\,\sigma_p^2 + (1 - g)\,\sigma_u^2$$

   - The caucus multiplier is applied after the blend.
   - A place with no own average, current or frozen (rule 7), has g = 0 (σ_u).
   - At the fitted σ_p = 0.3 and σ_u = 0.4: g = 1 gives 0.30, g = 0.5 gives 0.354, and g = 1/14 gives 0.394.
5. **Evidence.** For candidate c, a state with a current average that has not voted enters rule 9 at weight ½ × g_c. A
   voted state is unchanged (weight 1).
6. **The average.** In a place's own average, which feeds both w and evidence, each poll's section 1 rule 7 weight is
   multiplied by c_i. The pollster count k in that weight becomes the sum of c_j over the pollster's polls in the
   window. With k = 2 and counts (1/14, 1), that is √(15/14) = 1.035 in place of √2 on the exit day.
   - The national average and the averages section 1 publishes are not changed.
7. **What is unchanged, and what is not covered.**
   - **Unchanged:** all six fitted values, for every fold. Nothing is refitted (the owner's call).
   - **The baseline** is tapered by rules 2 to 6 at its λ = 0.
   - **Places:** rules 1 to 6 apply to any place with polls of its own, territories included.
   - **A frozen average.** Before a main contest that follows a non-binding vote (rule 11, S7), the average keeps the
     counts, fades and weights computed on the first vote, frozen with it.
   - **Exactly today's numbers** come out on a forecast date only where no place in the race is in a fade zone. Through
     evidence (rule 5), a fading state moves every other state's prior: κ = 0 in every fold, so the pattern is used in
     full. The owner kept this; rule 10 measures it.
   - **Not covered**, declared residuals:
     - the half-life switch on the first contest's morning, which reweights every average at once;
     - the national average's own exits;
     - a candidate's raw share leaving the total when their last poll in a place leaves: the step in rule 6 of section
       3 that scales the live candidates up to the result scale;
     - a new poll arriving mid-fade, which sets the fades back to 1 (and before fc can bring older polls back in);
     - thinning when a newer release replaces an older one.

     The last two happen only on days with a new poll, which are not quiet days (rule 10).
   - **One reading.** The taper reads the first contest's date as held, as rule 8 does for the half-life. The calendar
     file records three moves of Iowa (2008 D, 2008 R, 2012 R), all announced in October, long before fc − 30, the
     earliest date used here. So reading fc as held changes nothing in PP-6 or PP-14. In 2028 fc is read from the
     calendar as known on the day.

**The card's candidate (R), a description**

8. **How R works.** It follows the card, with the readings below declared.
   - **w.** For each candidate, $n_{R,c} = \sum_{i \ni c} 0.5^{age_i / hl}$ over the polls naming c in the window, using
     section 1's recency weights. Then w = n_{R,c} / (n_{R,c} + λ).
   - **The shock** is blended as rule 4, with g replaced by min(1, n_R), where n_R is the same sum over all the place's
     polls.
     - The card says "the same w". Read literally, that would put fresh polled states partly on σ_u, since w < 1 (one
       fresh poll at λ = 0.5: σ = 0.337 in place of 0.300). That reading is declared.
   - **What R does not change.** Rules 5 and 6 do not apply. A frozen average keeps n_R as computed on the first vote.
   - **λ** alone is refitted, by rule 16's squared error, in every fold; the other five values are held. Since n_R is
     well below n, λ's grid gains 0.05, 0.1 and 0.25 for R only. A refitted λ of 0 gives w = 1 and no taper on w; if it
     happens, it is reported.
   - **Scope.** R is model-only, with no baseline of its own; it is compared with the committed baseline. It is scored
     and measured as T is, at its own refitted λ, and reported beside T. It cannot be adopted from this run.

**Scoring and adoption**

9. **Fit.** The committed forecasts (all nine cycles, as committed) are rebuilt under T at the committed values (S21),
   model and baseline. PP-6's first reading (section 4, rules 1 to 13) is run on them unchanged.
   - **The status of the rescore.** It is a description: PP-6's mark was read on its first run and its one declared
     round is spent.
   - **`polled`** in the output stays "has an own average", so PP-6's split by polled means what it did.
   - **The exact figures.** Today's headline figures are taken unrounded from `primary_backtest.csv`: model log loss
     0.61343, squared error 144.256; baseline 0.62489 and 148.949. **The fit is not materially worse** under T if all
     three hold:
     - **(a)** the model's pooled headline log loss is at most 0.005 above 0.61343, about 44% of its margin over the
       baseline;
     - **(b)** its pooled squared error is at most 1.5 above 144.256, about 1%;
     - **(c)** its pooled headline log loss is below the tapered baseline's.
   - **The touched forecasts.** Also reported, without a mark: the same measures, today against T, on the headline
     forecasts the taper touches, those where any field candidate has g_c < 1, any own poll has c_i < 1, or the frozen
     average is fading. This guards against a local blow-up hidden in the pooled figure.
   - **The race count** (model ahead of the tapered baseline) is reported, and flagged to the owner if it falls below
     5 of 7. It does not block adoption.
10. **Stability.** Every day from 30 days before each open contest's first contest to its last vote, under today's
    rule, T and R. Today's rule and T use each race's left-out values (S21); R uses its own refitted λ. For each of the
    50 states and DC with a contest still to come and a field of two or more, on each day d with a forecast on d − 1
    for the same state:
    - **The move.** m_d is the largest change, over the candidates in both fields, in expected share (points). v_d is
      the same for the chance of winning.
      - The draws are seeded by date as now. Independent draws on successive days alone give v_d a floor of about
        0.006 at a chance of 0.5 (√(2 × 0.25 / 10,000) ≈ 0.007 per candidate), the same under every rule.
    - **Quiet days.** The state-days on which all of these hold:
      - the voted states (section 3, S6) are the same on d and d − 1;
      - the field (section 3, rule 5) is the same on d and d − 1, which excludes a withdrawal dated d − 1 (a line ends
        after its withdrawal date) and any line ending in the national average;
      - no poll of that state ended on d;
      - the state's contest date as known is the same on d and d − 1.

      On a quiet day a state's forecast moves only through ageing, the national average and other states' polls.
    - **Reported**, per rule, pooled and by race, on quiet state-days:
      - the mean, 95th and 99th percentiles and maximum of m_d and v_d;
      - the counts with m_d above 5 and 10 points, and with v_d above 0.10 and 0.20.
    - **Split three ways** by the state-day's position:
      - **(a)** its own state is in a fade zone (any field candidate's g_c, g, any own c_i, or a frozen fade);
      - **(b)** its own state is not, but another not-yet-voted state is;
      - **(c)** no state of the race is.

      Group (b) measures the spillover. In group (c), T's forecasts must equal today's exactly. Any difference there is
      a build error, fixed before anything is reported.
    - **By exit.** Under today's rule, every state-day on which a poll leaves the state's average, worked out on the
      real thinned averages, with its cause as rule 1. For each, the largest m_d and v_d over the exit day and the 13
      days before it (the fade zone, [D − 13, D]), on quiet days, under each rule. The same is reported over all days,
      quiet or not.
    - **Unchanged elsewhere.** Before anything is scored, the code with the taper off must reproduce today's committed
      table exactly.
11. **The rule.** T is recommended for adoption if both of these hold:
    - the fit is not materially worse (rule 9, (a) to (c));
    - on quiet state-days, T cuts the count of m_d above 5 points and the count of v_d above 0.10 each by at least 20%
      from today, and lowers the 99th percentiles of both m_d and v_d.

    The mean quiet-day m_d in group (b) is reported, so that any noise added by spillover shows. Adoption is the owner's
    call, written here.
12. **PP-7's check** (section 5, rule 19) is rerun once under T, beside run 4 and with run 4's settings. The exit
    rule's values and σ_d are held as committed; neither is fitted on state polls. It is a description with no mark.
13. **Outputs.** Every file is written beside the committed ones, never over them, with names ending `_pp14`.
    - **The cache.** Averages under the taper are kept in a cache folder of their own, so no stale average is read.
    - **The switch.** The taper is turned on by a setting in `primary_state.py` that is off by default until it is
      adopted.
    - **The daily runs** cover the seven open contests.

### What was run (PP-14, 2026-12-02)

`src/model/primary_taper.py` drives the run. `primary_avg.average()` gained the taper (`fade`) and the exit dates, and
`primary_state.py` gained the setting `PRIMARY_TAPER` (off by default). `primary_backtest.py` reads and writes
suffixed files when asked. Each scored step ran once, in the order of the script's docstring. Outputs, all ending
`_pp14`, are described in `DATA.md`. T is a candidate suggested by PP-7's finding (the card), and is declared as such
with every result below.

- **Before the runs, a build check.** New Jersey 2016 R was traced day by day under today's rule and T, to see that
  the fade worked: Trump's share fell from 61 to 41 over 16 to 28 March under T, where today it holds at 58 and drops
  to 41 on 29 March. Nothing was scored.
- **After the runs, a check on the formulas** (`primary_taper.py selftest`, synthetic inputs). It reproduces every
  plugged-in value in rules 1 to 4 and 6: w = 0.305, 0.032, 0.009 and 0.794 at λ = 0.5; w = g_c at λ = 0; the shock
  SD 0.354 and 0.394; the exit dates; k_eff and c_i in the average. The reproduction and group (c) test T only where
  it reduces to today's rule; this tests it where it is active.
- **Taper off, today's table reproduced.** The table was rebuilt at the committed values, with the taper switched off,
  before anything was scored. It matches `primary_state_forecasts.csv` byte for byte: 42,232 rows.
- **One build fix before that run.** A frozen average whose first-vote date has no average now gives no own average,
  as before. The first attempt stopped on it. Nothing had been scored. The report step also failed once on a merge
  bug in its own code (a column name clash), with no data changed, and was rerun.
- **R's λ** (rule 8) refitted to 0.05 in five folds and on all seven, 0.1 with 2024 R left out, and 0 with 2016 D
  left out, as before (the grid's end). At λ = 0.05, w = n_R / (n_R + 0.05) stays near 1 for most of a poll's life,
  and a poll still leaves on the same day, so R keeps the cliff.
  - **Window exits:** it makes them smaller (1.10 against 1.51, below).
  - **60-day and switch exits:** it makes them larger. A lone poll 60 days old before the first contest has
    n_R = 0.25, so w = 0.25 / 0.30 = 0.83 against today's 0.67, and more is lost on the exit day.
- **A correction to the card.** New Jersey's last 2016 Republican poll left its average on 29 March, between the
  voting days of 22 March and 5 April. The card dates it 5 April, the first forecast date without it.

**Fit (rule 9).** Headline as in section 4: 303 contests, 864 forecasts, each race on its left-out values.

| | Model log loss | Model squared error | Baseline log loss | Baseline squared error | Model ahead in |
|---|--:|--:|--:|--:|--:|
| Today | 0.61343 | 144.256 | 0.62489 | 148.949 | 5 of 7 |
| T | 0.61023 | 142.951 | 0.62207 (tapered) | 148.074 (tapered) | 5 of 7 |
| R (description) | 0.60772 | 144.287 | 0.62489 (committed) | 148.949 | 6 of 7 |

- **Every part of rule 9 holds for T.**
  - (a) Log loss falls by 0.0032; the tolerance allowed a rise of 0.005.
  - (b) Squared error falls by 1.31; the tolerance allowed a rise of 1.5.
  - (c) The model is below the tapered baseline, 0.61023 against 0.62207.
- **The seven differences under T** (model less tapered baseline): −0.003, −0.033, −0.022, −0.024, +0.036, −0.052,
  +0.010. They favour the same five races as in section 4.
- **The forecasts T touches** (own state fading on the forecast date): 213 headline forecasts in 112 contests.

  | | Model log loss | Model squared error | Baseline log loss | Baseline squared error |
  |---|--:|--:|--:|--:|
  | Today | 0.5465 | 79.75 | 0.5517 | 80.43 |
  | T | 0.5394 | 76.94 | 0.5304 | 76.49 |

- **The other 651 forecasts** move only through spillover. For the model, log loss goes from 0.6233 to 0.6215 and
  squared error from 155.64 to 155.01. The baseline's are unchanged, since it uses no evidence. There is no local
  blow-up: both groups improve.
- **R's 6 of 7** is beside a baseline that is not tapered, and comes with a refitted λ. It is a description only.

**Stability (rule 10).** 30,348 state-days with a move, 25,185 of them quiet. On quiet state-days, pooled:

| | Mean m | 99th pct m | Max m | m > 5 | m > 10 | Mean v | 99th pct v | Max v | v > 0.10 | v > 0.20 |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Today | 0.334 | 3.48 | 39.0 | 110 | 31 | 0.010 | 0.060 | 0.88 | 130 | 40 |
| T | 0.330 | 2.35 | 5.7 | 3 | 0 | 0.009 | 0.052 | 0.19 | 35 | 0 |
| R | 0.337 | 3.44 | 49.6 | 99 | 21 | 0.010 | 0.060 | 0.90 | 120 | 28 |

- **Rule 11's stability condition is met.**
  - Moves above 5 points fall by 97% (110 to 3) and win-chance moves above 0.10 by 73% (130 to 35).
  - Both 99th percentiles fall.
  - T has no quiet-day move above 10 points or 0.20, against 31 and 40 today.
- **Where T's large moves are left.** 31 of T's 35 win-chance moves above 0.10 are in 2008 R. Why was not looked
  into.
- **The three groups** (quiet state-days; mean m, today then T):
  - **(a) own state fading:** 4,454 state-days, 0.091 then 0.319. The move is spread over the fade, where today it
    comes all at once on the exit day, which falls in group (b) or (c).
  - **(b) only another state fading:** 19,802, 0.390 then 0.334. Today's own-exit cliffs fall in this group (100 of
    the 110 moves above 5 points), so most of that fall is the cliff removed.
    - **Without those 260 own exit days:** 19,542 state-days, mean m 0.341 today and 0.331 under T, the 99th
      percentile 3.01 and 2.44, moves above 5 points 25 and 3. The chance of winning: mean v 0.0097 and 0.0094, 99th
      percentile 0.053 and 0.050, moves above 0.10 53 and 29.
    - **So the spillover adds no measurable noise.** The other states' fading evidence smooths their cliffs as they
      pass into this state's prior.
  - **(c) none fading:** 929, 0.315 then 0.295. On every one of group (c)'s 4,069 rows, quiet or not, T's shares and
    chances equal today's exactly, as rule 10 requires.
- **How far T moves the forecast's level** (every state-day, against today):
  - **Group (b):** a mean of 0.15 points and at most 4.5 in share; at most 0.13 in the chance of winning.
  - **Group (a):** a mean of 0.64 points, and at most 36.7. That is the cliff itself, now spread over its 14 days.
- **By exit** (today's exits; the largest one-day move over the exit day and the 13 days before it, on quiet days;
  mean of the largest move, then the largest of all):

  | Cause | Exits | Today, m | T, m | Today, v | T, v |
  |---|--:|--:|--:|--:|--:|
  | 60-day rule | 35 | 8.26 (39.0) | 1.01 (2.95) | 0.165 (0.88) | 0.023 (0.05) |
  | Switch | 129 | 3.90 (20.5) | 1.23 (3.97) | 0.070 (0.51) | 0.026 (0.13) |
  | Window | 421 | 1.51 (21.0) | 0.60 (4.05) | 0.037 (0.68) | 0.018 (0.13) |

  Over all days, quiet or not, the largest moves near an exit are on days that are not quiet (results, withdrawals,
  new polls). They are about the same under both rules (29.5 points for the window).

**PP-7's check under T (rule 12).** Run with run 4's settings. The exit rule's values are byte-identical to run 4's.

- **C2** (final delegates against the projection) is unchanged in all three contests.
- **C5** (state ranges with withdrawals, candidates still in; on the day, at 7 and at 30 days):
  - 2008 D: unchanged.
  - 2016 D: 83%, 78%, 91% become 85%, 78%, 93%.
  - 2016 R: 79%, 83%, 79% become 79%, 83%, 80%.
- **C3, the nominee's chance of a pledged majority,** moves by at most 0.018 on any date.
- **2016 R.** Trump's chance is 0.681 on 22 March and 0.597 on 5 April under today's rule, and 0.663 and 0.589 under
  T. On voting days the drop between the two dates is 0.084 today and 0.074 under T. New Jersey's fade runs from 16
  to 28 March, so by 22 March part of the drop has already happened. What is left of the fall on 5 April comes from
  everything else that changed between the two dates. The voting-day check cannot see the daily smoothing.

**The recommendation (rule 11).** T is recommended for adoption, since both conditions hold. The fit is better, not
just within tolerance. Large one-day moves on quiet days nearly disappear. Days with nothing fading are unchanged
exactly. Adoption is the owner's call and is written here when made. If adopted, the setting's default becomes T, and
the committed table and PP-6's file are rebuilt from it in a change of their own.

- **The rebuild is at held values,** through `primary_taper.py`, not `primary_state.build()`. `fit()` would refit all
  six values, and its spread fit (`win_chances()`) still uses the binary σ_p/σ_u switch, not rule 4's blend. So
  `fit()` now refuses to run under a taper.
- **A refit under T** for 2028 would need `win_chances()` to blend the shock first, and is not part of this card.
- **The averages' cache files** carry `_v2` in their names, since their contents changed. Old files are not read.

### The decision (the owner, 2026-12-02)

**T is adopted.** The owner's call, after the report above, made on rule 11's recommendation. What changed:

- **The default.** `PRIMARY_TAPER` now defaults to T in `primary_state.py`; `PRIMARY_TAPER=off` gives section 3's rule
  as built. `primary_state.build()` under the taper rebuilds the table at the committed values and does not refit.
- **The committed table.** `primary_state_forecasts.csv` is now T's table (the file `primary_state_forecasts_T_pp14.csv`
  holds the same rows).
- **PP-6's file.** In `primary_backtest.csv` the first reading's rows ("race left out") are now T's. The second
  reading's rows ("year left out") are kept from before the taper, since that reading refits values and `fit()` does
  not run under a taper. They are labelled as such in `DATA.md`.
- **Sections 3 to 5** keep their reports as run, on the rule as it then was.
- **PP-7's check.** Its files from run 4 stay; `_pp14` is the check under T.
- **The daily runs** behind rule 10 are committed, at the owner's request.
- **Values.** The six fitted values are unchanged. A refit under T (for 2028) would first need `win_chances()` to blend
  the shock as rule 4 does.


## 7. Endorsements: what exists (PP-13)

### Scope

The card asks first whether endorsement data exists that a forecast could use: its sources, coverage, dating and
terms. No endorsement is loaded and nothing is compared with a result. What counts as an endorsement, and whether it is
weighted, is decided before any endorsement data is read. The check began on December 16, 2026, with the four
FiveThirtyEight leads the owner brought to it. The other leads on the card (Wikipedia's endorsement lists and academic
collections) have not been checked yet.

A source is useful here only if it covers the seven open contests that PP-6 and PP-7 score (2008 D, 2008 R, 2012 R,
2016 D, 2016 R, 2020 D and 2024 R) and dates each endorsement, so that a forecast made on a given day sees only the
endorsements made by then.

### What was read, and what was not

The check read READMEs, column headers, field names and archive capture lists. It also read the archived pages that
describe FiveThirtyEight's tracker in 2020 and 2024. Four reads went further than headers. The whole
`endorsements-june-30.csv` was downloaded and its rows counted by year and party, without opening the value columns.
The last capture of each 2024 file was downloaded whole, and the rows of `endorsements.json` were counted. For the 2016
tracker, the layout of its data was read with every name and number masked, and its entries counted by election.
Finally, the text of the 2016 page was read for its description of the data. That text includes the page's tally of
2016 points by candidate and its list of 2016 endorsements, so some 2016 endorsements and tallies were seen. No other
endorser, candidate, tally or result was looked at, and every downloaded copy has since been deleted. The Internet
Archive was offline for part of the check, so some lookups below were made once only.

### The sources

There are five FiveThirtyEight sources, one more than the leads listed. Three of them sit outside the GitHub
repository, on FiveThirtyEight's projects site, and are now reachable only through the Internet Archive: the live
addresses redirect to ABC News.

1. **Endorsements through June 30** (`endorsements-june-30/` in the GitHub repository). Its 109 rows cover 12
   party-years from 1980 to 2012, not to 2016 as the lead said. Each row is one candidate's weighted "endorsement
   points" as of June 30 of the year before the election (10 for a governor, 5 for a senator, 1 for a House member),
   beside money raised and the primary result. It is one undated snapshot per cycle, so it fails the dating test. It
   also fixes a weighting the owner has not chosen.
2. **The 2016 Endorsement Primary** (`projects.fivethirtyeight.com/2016-endorsement-primary/`). The page holds its data
   inside its script (`js/bundle.js`), which the archive captured often from August 2015. Only part of the capture
   list was read. The one capture read (November 21, 2016, with data stamped June 7, 2016) has two parts, laid out
   differently. In the current part, for 2016 D and 2016 R, each candidate's entries are dated, with counts by office
   (governor, senator, House member) on each date. The page itself also lists each 2016 endorsement with its date,
   endorser, office and points. In the historical part, for the same 12 party-years as the June 30 file, each entry is
   a date with weighted points only, and the split by office is given once per candidate rather than by date. Whether
   the offices can be recovered by date for 2008 and 2012, from the point values for example, has not been checked.
   A second number in each entry appears to count days from the Iowa caucuses, but that is read from the page's code
   and is not documented. Only sitting governors and members of Congress were tracked, on the 10, 5 and 1 scale. The
   page cites the study of 1980 to 2004 in *The Party Decides* (Cohen, Karol, Noel and Zaller, 2008) but does not say
   where its own series, which runs to 2012, came from.
3. **The 2020 Endorsement Primary** (Democrats only). The GitHub `endorsements/` README links to
   `projects.fivethirtyeight.com/endorsements-2020-data/endorsements-2020.csv`, which the repository does not hold. The
   archive has six distinct captures, from March 21, 2019 to December 9, 2020. Its columns are `date`, `position`,
   `city`, `state`, `endorser`, `endorsee`, `endorser party`, `source`, `order`, `category`, `body`, `district` and
   `points`, so each row is one dated endorsement.
4. **The 2024 Republican tracker** (`projects.fivethirtyeight.com/2024-election-endorsements/`). This one was not among
   the leads. The methodology page links to it. It has two files. `endorsements.json` has ten distinct captures, from
   April 19, 2023 to March 6, 2025, and 625 rows in the last; its fields are `Date`, `State`, `District`, `Position`,
   `Endorser`, `Endorser Last Name`, `Endorsee`, `Source`, `party`, `points` and `category`.
   `endorsements-2024-data/endorsements-2024.csv` has four captures over the same span, with much the same columns.
5. **The 2018 and 2022 primary projects** (`primary-candidates-2018/`, `primary-project-2022/`). These cover House,
   Senate and governor primaries, with endorsements by groups and figures as yes-or-no columns. Only one column is
   dated (`Trump Date`, 2022 Republicans). They are not presidential, so they are out of scope.

The FiftyPlusOne page in the leads was not opened. By the lead's own description it tracks the 2026 midterm
primaries, so it is likely out of scope for the same reason, but that has not been confirmed.

### Coverage of the seven contests

| Contest | Source | Dated | Endorser by name | Offices tracked |
|---|---|---|---|---|
| 2008 D, 2008 R, 2012 R | 2016 tracker, historical part | yes | no | governors, senators, House members, as weighted points by date; offices by date not yet known |
| 2016 D, 2016 R | 2016 tracker, current part and page | yes | on the page | governors, senators, House members, counted by office |
| 2020 D | 2020 file | yes | yes | the 2020 scale (below) |
| 2024 R | 2024 files | yes | yes | the 2020 scale, with cabinet members |

Every one of the seven appears to have a dated source from FiveThirtyEight. The methodology pages for 2020 (last
edited April 18, 2023) and 2024 (version 1.2, last edited June 16, 2023) give the same definition of an endorsement,
and the 2020 page says the 2016 tracker used the same rules. An endorsement is a public statement or act that shows
the candidate is the endorser's current first choice; an endorser may switch at any time but cannot back two
candidates at once. The rules behind the historical series are not stated. In 2020 FiveThirtyEight widened the
endorsers it tracked and changed the scale: 10 points for current and former presidents and vice presidents and the
party leaders, 8 for governors, 6 for senators, 5 for past nominees, former party leaders and debate-stage candidates
who dropped out, 3 for House members and mayors of cities of 300,000 or more, 2 for other statewide officials and state
legislative leaders, and 1 for DNC members in Democratic primaries. The 2024 tracker added members of the sitting
president's cabinet at 5 points. The offices common to all seven contests are governors, senators and House members.
The 2020 and 2024 files record each endorser's office, which should allow them to be cut to that common set. For 2008
and 2012 that cut depends on whether the offices can be recovered by date.

### Questions about dating

The table says the sources are dated, but four things about the dates are not yet settled, and each matters for a
forecast made on a given day.

1. **What the date is.** The methodology pages do not say whether it is the day an endorsement was made or the day
   FiveThirtyEight recorded it.
2. **Switches.** The 2020 and 2024 files are the tracker as it stood on the day of capture. An endorser who backed a
   candidate who later dropped out, then backed another, may appear only with the second endorsement. The earlier
   captures may recover some of the first. The 2016 data has a `dropout` field, whose meaning is not yet known.
3. **Leaving office.** Points belong to whoever holds the office now, so an endorser who resigned stops counting. A
   file read at the end of a cycle may therefore lack endorsements that counted on an earlier forecast date.
4. **How complete the dates are.** Whether every row has a date can only be told by reading the date column. Counting
   blank dates, without reading names or values, is a question for the owner (below).

### Terms

FiveThirtyEight's GitHub repository is under CC BY 4.0. That covers the June 30 file and the 2018 and 2022 folders. The
2016, 2020 and 2024 sources were published on the projects site and are read through the Internet Archive. No licence
appears on the methodology pages. They would stand on the same footing as the FiveThirtyEight poll files already in
`DATA.md` ("FiveThirtyEight (ABC News), via the Internet Archive"), which are committed raw under
`data/raw/538_wayback/`. Whether that footing suits a table of named endorsers is the owner's call. Each source goes
through DA-8 before anything from it is committed.

### Not yet checked

- Wikipedia's endorsement lists for each candidate, which are not always dated.
- Academic collections for older cycles. The methodology pages and the 2016 page cite *The Party Decides*. Whether the
  historical part of the 2016 tracker came from its data, at least for 1980 to 2004, is not known.
- The full list of captures of the 2016 page's script, which was read only in part.
- Whether the offices in the historical part can be recovered by date.

The owner dropped the first two leads on December 18, 2026. They were worth checking only if FiveThirtyEight's data
were too thin to fit the past contests, or if a new source were needed for later ones. Neither holds: the trackers
cover all seven open contests, and PP-15 adopted no endorsement term that a 2028 source would have to feed.

### For the owner

These questions are open. The first two have to be settled before any endorsement data is read.

1. **Whose endorsement counts.** The offices common to all seven contests (governors, senators, House members), or
   the wider 2020 set for 2020 and 2024 only.
2. **Weights.** FiveThirtyEight's 2016 scale (10, 5, 1), its 2020 scale cut to the common offices (8, 6, 3), or counts
   by office with no weights. Only the 2016 scale is known to be available by date for 2008 and 2012. The other two
   need the offices by date, which may or may not be recoverable.
3. **Reading the dates.** Whether counting blank dates in the 2020 and 2024 files, without reading names or values,
   falls inside this availability check.
4. **Checklist item b.** Collect, or stop. FiveThirtyEight's data appears to cover all seven contests with dates, though
   2008 and 2012 only as weighted points. That would support collecting, subject to the dating questions above.

### The owner's decision (December 17, 2026)

The owner chose to take everything: every endorser FiveThirtyEight tracked, in every cycle it covers, is collected,
and a way is to be found to use as much of it as exists. That answers question 1 (the wider set where it exists) and
item b (collect); the tick on item b is the owner's. Question 3 no longer arises, since the data will now be read.

Question 2 is not settled by this. The collection keeps FiveThirtyEight's category and points on every row, so any
of the three scales can be computed from it later. That moves the choice of weights from before any data is read, as
the card had it, to before any fit. The owner confirmed the move the same day: the data cannot be unknown once it is
collected, and pretending otherwise would be a thin pretense. The raw captures are committed to git, as the
FiveThirtyEight poll files are (rule 10).

### Collection rules (agreed with the owner, December 17, 2026, before the table was built)

1. **Raw copies.** Every distinct archive capture of each tracker's data files, script and page is saved, not only the
   last (`src/collect/endorsements_538.py`). The fetch parses nothing.
2. **Cycles.** Everything FiveThirtyEight covers: the 12 party-years from 1980 to 2012 in the historical part of the
   2016 tracker, 2016 D and R, 2020 D and 2024 R. The seven open contests are marked. The other cycles are kept for
   description and are not fitted.
3. **One row per endorsement** in `data/interim/primary_endorsements.csv`. Each row has the cycle, party, endorsee,
   endorser (blank where the source has no names), FiveThirtyEight's office or category as published, a common office
   (governor, senator, House member or other), FiveThirtyEight's points as published, its date, the first and last
   capture in which the row appears, and the source.
4. **Who was tracked.** A table by contest of the categories FiveThirtyEight tracked, so that a missing endorsement is
   never read as none. Governors and members of Congress only, to 2016; the 2020 set in 2020; the same with cabinet
   members in 2024; DNC members in Democratic contests only.
5. **The historical part.** Kept as dated weighted points with no endorser, as published. Whether each event's points
   split into offices in only one way is checked and reported. No split is imposed.
6. **Switches and leaving office.** A row is kept if it appears in any capture. An endorsement in an earlier capture
   and absent from a later one keeps its last capture. A later endorsement by the same endorser is a separate row.
7. **Endorsees.** Matched to `data/interim/primary_candidates.csv` by name, with every match listed. Endorsees missing
   from that file are kept.
8. **Dates as known.** A forecast on day d sees the rows whose FiveThirtyEight date is on or before d. The first
   capture is kept beside the date, so the gap between the two can be reported. Which of the two a fit uses is decided
   with the weights.
9. **Nothing is compared with a result.** The June 30 file's money and result columns are not used. Its endorsement
   points serve only as a check on how the historical part is read from the 2016 tracker's script. For each candidate,
   the points of every event dated on or before June 30 of the year before the election are summed and set beside
   that candidate's `endorsement_points` in the June 30 file. A match is evidence that dates, candidates and points
   were read correctly. A mismatch may come from the reading or from a revision of the series between the two
   publications; every mismatch is reported, and none is corrected to fit.
10. **Terms (DA-8).** Entries in `DATA.md` and `LICENSE-DATA.md` come before anything is committed. Whether the raw
    captures are committed, as the FiveThirtyEight poll files are, or kept out of git with a committed manifest, as
    the linked stores are, is the owner's call.

The Wikipedia lists and academic collections are the next availability check, after this collection. They may supply
endorser names for 2008 and 2012.

### Amendments after the raw data was first read (December 17, 2026)

These changes to the rules above were made after the raw captures had been read for their layout, and are declared
as such. They are made before the table is built, but they are suggested by the data, so the owner is asked to
confirm them. The owner confirmed them on December 18, 2026, after the build. No row has been compared with a result.

The reading showed four things the rules did not foresee. First, the historical part of the 2016 tracker is not a
list of endorsements. Each candidate's series is a list of entries, each with a date, a day counted from the Iowa
caucuses, a running total of points and the points of that day. The day's points are net, so they can be negative
(an endorser who switched or left), and a series that began more than a year before Iowa opens with a balance, dated
at the start of that year and given twice. Most series of candidates who left the race end with an entry of zero
points at which the running total falls. Second, the 2020 and 2024 files list every potential endorser, with the
endorsee and date blank for those who had endorsed no one. Third, the 2020 tracker overwrites an endorsement when
the endorser switches, and its script (151 of 167 captures) holds the same data as its files, at many more dates.
Fourth, the 2016 page gives each candidate's endorsers by name, with a year on the candidate's first row only.

The amendments:

- **Rule 3, two kinds of row.** A row of kind `endorsement` is one named endorsement (2016, 2020 and 2024). A row of
  kind `points` is one published entry of the historical part, with its date, the running total, the day's points as
  published and the change in the running total from the entry before. The opening balance and the closing entry are
  kept and marked. The repeated opening entry is kept once. These rows are not called endorsements anywhere.
- **Rule 4, the pool.** The potential endorsers in the 2020 and 2024 files, with or without an endorsement, go to a
  separate file, `data/interim/primary_endorser_pool.csv`, one row per person and capture span. The table of
  categories tracked is built from it for those two cycles.
- **Rule 5, the historical part.** No split into offices is attempted. The tracker gives a total by office for each
  candidate, but its unit does not match the running totals (one candidate shows 30 House members against a highest
  total of 14 points), so it is not used until that is understood. Whether each closing entry falls on the
  candidate's `suspended` date in `primary_candidates.csv` (2008 and 2012) is reported, without interpretation.
- **Rule 6, the key.** A named endorsement is identified by endorser, state, endorsee and date, not by office, so an
  endorser whose office changed is not split in two. For 2020, the rows of the CSV, the JSON and the script are
  pooled across all captures, and the number found only in the script is reported. For 2024, every endorsement in an
  earlier capture is checked against the last file.
- **The 2016 names.** The named 2016 rows come from the page's table. The year of each row is inferred from the
  candidate's first row and the order of the dates, and the rows are then checked against the script: the count by
  office on each date should match.
- **Rule 8, the 2020 timestamp.** The 2020 JSON and script carry a `timestamp` for each row, which is kept. It may
  say when a row was entered, which bears on the open question of what the date is.
- **Rule 9, the check.** The published running total at the last entry on or before June 30 of the year before the
  election is compared with the June 30 file's `endorsement_points`, candidates matched within cycle and party by
  surname. Summing the day's points would miss the opening balances.
- **Reconciliation.** For each capture, the built rows must reproduce that source's own count of endorsements, and
  for 2016 the script's totals.

### The build (December 18, 2026)

The table was built under the rules as amended (`src/collect/primary_endorsements.py`), which the owner
confirmed after the build. It has 1,398 rows of kind `points` for the 12 party-years from 1980 to 2012, in 88 candidate series, and
1,307 named endorsements: 454 for 2016 (245 Democratic, 209 Republican), 516 for 2020 and 337 for 2024. The pool of
potential endorsers for 2020 and 2024 is in `primary_endorser_pool.csv`, the categories tracked in each contest in
`primary_endorsers_tracked.csv`, and the checks in `data/interim/primary_endorsement_checks/`. No row was compared
with a result.

There were five runs, all on December 18, and each changed only how captures were dated or how the checks were made.
The first used the capture dates in the file names. The second used the dates recorded by the served pass (below). The
third also treated identical files as one capture, which took the 2016 page from 105 captures to 102. The fourth and
fifth added the checks after the drop-out finding (below), decoded HTML entities in the 2016 page, and narrowed the
search for duplicates. The row counts above were the same in every run.

- **A fault in the raw captures.** The Internet Archive answers a request for a capture it cannot serve with the
  nearest one, and the fetch followed the redirect without recording it. A file named for March 8, 2020 held the data
  of March 12, for example, so that about 40 rows of 2020 appeared to have been seen before the date 538 gave them. A
  second pass (`endorsements_538.py --served`) recorded the capture each file came from: 9 of the 683 were served from
  another capture. That pass is not reliable on its own, since the archive redirected the March 8 file on some
  requests and not on others. The build therefore also treats any two saved files of a group with identical bytes as
  one, dated at the later of the two, so that a row can be first seen late but never early. After both corrections,
  no 2020 row carries a timestamp later than the capture that holds it. One row remains dated after the capture that
  first shows it: a 2020 endorsement dated September 18, 2020 in a script captured on February 21, 2020. It is likely
  a typo in 538's data and is kept as published.
- **Reconciliation.** The last capture of each tracker is reproduced exactly: 408 endorsements for 2020 (December 9,
  2020) and 330 for 2024 (March 6, 2025). No capture has two rows with the same key. For earlier captures the table
  is dated by day, while several captures can fall on one day, so the rows the table shows as seen on a day can exceed
  one capture's count: they do in 33 of the 162 captures of 2020 and in none of the 14 of 2024.
- **Dating and switches.** Every named endorsement has a date. Ten 2020 endorsements appear only in the tracker's
  script, and seven 2024 endorsements seen in earlier captures are missing from the last file. Endorsers with more
  than one endorsee number 40 in 2016, 83 in 2020 and 15 in 2024. The same endorser and endorsee appear with two dates
  in 10 cases (2, 4 and 4), which are likely corrections by 538. One endorser appears under two spellings (William
  Lacy Clay Jr., 2020, renamed on July 23, 2019); the two rows do not overlap in time and are kept as published. The
  gap between 538's date and the first capture that shows a row has a median of 5 days in 2016, 1 day in 2020 and 48
  days in 2024. The 90th percentiles (440, 24 and 409 days) come mostly from endorsements made before the first
  capture of each tracker.
- **The 2016 page against the script.** The script's entries for a candidate after the drop-out are endorsers
  leaving: the candidate's points fall on those dates while the counts by office still rise. Compared up to each
  drop-out, the page's named rows reproduce the script's count by office on every date for 16 of the 18 candidates,
  among them Cruz (44 endorsements on 35 dates), Rubio and Bush. That is fair evidence that the names, offices and
  inferred years are read correctly. Clinton and Biden differ. The page shows a few more Clinton endorsements than the
  script in early 2015 (53 House members against 49 on January 29, 2015, and 232 against 226 overall), and Biden, who
  did not run, has one governor fewer on the page. These differences are reported, not corrected.
- **Rule 9, the June 30 check.** Of the 118 candidate rows compared, 56 agree exactly and 30 more are candidates with
  no series and zero points in the June 30 file. Ten series have no June 30 row (candidates who entered later) and one
  surname is ambiguous (Thompson, 2008 R). The other 21 differ. The median difference is one point, the script below
  the file, and 10 of the 21 differ by one point. The larger ones are Bush 2000 (357 against 382), Biden 2008 (0
  against 15), Alexander 2000 (23 against 33), McCain 2008 (93 against 99) and Brownback 2008 (6 against 1).
  Differences of a point or so in both directions look more like revisions of the series between the two publications
  than errors in reading it, but the check cannot settle which.
- **Rule 5, closing entries.** Of the nine closing entries in 2008 and 2012, seven fall on the candidate's `suspended`
  date in `primary_candidates.csv`. Pawlenty's is a day later (August 14 against August 13, 2011), and Thompson's
  cannot be matched by surname alone.
- **Rule 7, names.** Every endorsee in the seven open contests is matched to `primary_candidates.csv` except three: the
  surname Thompson (2008 R, which the source gives without a first name), Joe Biden in 2016 and Mike Pompeo in 2024,
  neither of whom ran. The cycles before 2008 are not in that file.

## 8. Endorsements in the model (PP-13)

### Scope (the owner's choice, December 18, 2026)

The owner chose both places the card named: PP-7's exit rule and the state model's momentum. The rules below are a
draft, written before anything was fitted, and are not yet agreed. On December 18, 2026 the owner paused the work here, before
any fit: money (DA-14) and endorsements are to enter the model together under a new card, PP-15, with DA-14 done first.
The draft below is kept as the starting point for PP-15 and is revised there. Seven contests cannot support a menu of
specifications, so each entry point gets one, with its expected sign and its adoption rule written first.

### What had been seen when this was written

- **The table and its checks** (section 7). No endorsement had been set beside a result, a poll or a withdrawal.
- **Fred Thompson.** The 2008 R series gives the surname only. It closes on January 22, 2008, Fred Thompson's
  suspension date, and stands at 22 points at June 30, 2007, Fred's 22 in the June 30 file, so it is matched to him by
  hand (`HAND` in the builder).
- **Late dating in the historical part.** The 2008 D series dates all 15 of Biden's points on November 15, 2007, while
  the June 30 file already counts 15 by June 30, 2007. The historical series may therefore date some endorsements
  later than they were made, which can only delay what a forecast sees.

### What the data allows

Only one measure exists for all seven open contests: points by candidate and date, on FiveThirtyEight's 2016 scale
(10 for a governor, 5 for a senator, 1 for a House member). The historical part has no endorser, office or state for
2008 and 2012, so a measure that uses the endorser's state could be fitted on four contests only, and the wider 2020
set on two. Both are left out of anything fitted.

### Rules (draft, December 18, 2026; not yet agreed)

**The measure**

1. **Points.** For candidate c on the morning of day d, P_c(d) is the sum of points, on the 10, 5 and 1 scale, over
   governors, senators and House members only, of the endorsements dated before d.
   - **Named rows** (2016, 2020, 2024) count from 538's date until the endorser's next endorsement of someone else, if
     that is dated before d. Other offices in 2020 and 2024 are left out.
   - **The historical part** (2008, 2012) is the running total at the last entry dated before d. Closing entries are
     dated on the suspension day, so they never enter a row that predicts that suspension.
2. **Share.** Over the candidates live on the morning of d (section 3, rule 5):

       e_c(d) = 100 × P_c(d) / Σ_live P(d)

   That is, a candidate's share of the points held by the field still running. If Σ_live P(d) is under 20 points
   (judgment: two governors), e is not defined and both terms below are off.
3. **Which date.** 538's date, not the first capture. FiveThirtyEight counted only public endorsements, so its date is
   when the endorsement was public; the first capture is late mostly because a tracker did not yet exist.

**In the exit rule (section 5, rule 8)**

4. **The term.** One value is added:

       logit p = a + b1 × g + b2 × log(v) + b3 × w + b4 × log(n) + b5 × log(e)

   with e floored at 1 point, and set to 100 / k (an even share among the k live candidates) where it is not defined.
   Expected sign: b5 < 0, so that a candidate with more of the field's endorsements is less likely to leave. For a
   candidate at e = 5 against one at e = 40, with b5 = −0.5, the odds of leaving differ by a factor of
   exp(0.5 × log 8) = 2.8.
5. **Fitting and scoring.** As in section 5, rule 9, with each open contest left out: six values in place of five, by
   maximum likelihood, on the same rows. Scored by C4's left-out log loss, pooled over the seven contests, against the
   five-value rule refitted on the same folds.
6. **Adoption.** The term is recommended if the pooled left-out log loss is lower than the five-value rule's and b5 is
   negative in at least six of the seven folds. The count of contests in which it is lower is reported, not required.

**In the state model's momentum (section 3, rules 8 and 12)**

7. **The term.** The national share used for a contest h days ahead is moved toward the endorsement share:

       n′_c = n_c × exp(γ × min(h, 90) / 30 × log(e_c / n_c))

   then rescaled over the live candidates to the same total. With e and n floored at 1 point, and the term off where e
   is not defined. Expected sign: γ > 0. With n = 20 and e = 40, γ = 0.1 moves n to 23.0 at 60 days, 20.3 at 7 days,
   and leaves it at 20 on the voting day itself (before rescaling). At γ = 0 the model is today's.
8. **Fitting.** γ alone is fitted, with the six values of section 3 held at their committed values (S21 under the
   taper T, section 6), by grid search on rule 16's squared error, with each open contest left out. The grid is 0,
   0.025, 0.05, 0.1, 0.15, 0.2 and 0.3. The voting-day forecast is unaffected (h = 0), so only the 30-day and 7-day
   dates carry the fit.
9. **Scoring and adoption.** PP-6's first reading (section 4) is rerun with γ, model against model at γ = 0. The term
   is recommended if the pooled left-out squared error and log loss at 30 and 7 days are both lower, and γ is above 0
   in at least six of the seven folds. The count of contests in which it helps is reported, not required.

**Order, reporting and 2028**

10. **Order.** The momentum term is fitted and scored first. The exit-rule term is then fitted on PP-7's rows, and
    PP-7's check (section 5, rule 19) is rerun once with whatever of the two is recommended, beside the last run.
11. **Description only.** The same two fits with the wider 2020 scale for 2020 D and 2024 R, and the share of each
    contest's points that the historical part dates after the June 30 file would, are reported and adopt nothing.
12. **Each run is reported**, and adoption is the owner's call, written here.
13. **2028.** FiveThirtyEight's trackers ended with the 2024 cycle. A term adopted here can enter the 2028 forecast
    only once a collector for 2028 endorsements exists, built to the same definitions (public, first choice,
    governors, senators and House members, dated). Until then an adopted term is historical only.

### Open for the owner (answered December 18, 2026)

The owner's answer to all three: pause before the fit, and do the fit under PP-15 after DA-14, with money and
endorsements together. The questions are kept as asked.

1. **The exit rule's timing.** The owner deferred the exit rule's rework to the round with DA-14's money data (section
   5). Rules 4 to 6 would refit that rule now, with five values already on 39 withdrawals and only the national
   average clearly apart from noise. Should the endorsement term join the DA-14 round instead, or run now?
2. **A card.** Should the fit run under PP-13, or under a new card of its own, with a plan commit?
3. **The draft.** Rules 1 to 13, including the 20-point threshold, the 90-day cap, the grid and the six-of-seven
   condition.

## 9. Campaign money (DA-14)

### Scope

DA-14 collects the money reports of every candidate in the seven open contests, dated as filed. Under plan
2026-12-18a the money inputs to the model are written and fitted under PP-15, beside endorsements, so this section
covers the source and the collection only. Nothing in it is set beside a withdrawal, a poll or a result.

### The source

The FEC's API serves the reports that each presidential campaign committee files on form F3P: receipts, of which
individual contributions, the candidate's own contributions and loans, transfers from the candidate's other
committees and federal matching funds; spending; cash on hand at the end of the period; and debts. Committees file
quarterly in the year before the election and monthly or quarterly in it. The reports are public records, and only
committee totals are taken. The FEC restricts the use of contributors' names, which this project does not collect.

The API keeps every version of each report, the original and each amendment, with the date each was filed. Obama's
2008 committee, for example, filed its first-quarter 2007 report on April 15, 2007, with $25,797,722 in receipts,
then four amendments through August 22, 2008, the last with $25,791,503. A forecast made on May 1, 2007 can therefore
see the first figure and not the last. The API's `most_recent` flag, and the logic of the older Senate collector
(`fec_money.py`), give today's version and would leak later amendments into past forecasts. Neither is used.

All 105 candidates in `primary_candidates.csv` for the seven open contests are matched to one campaign
committee each, 103 in all (`data/supplement/primary_fec_committees.csv`). The FEC labels a committee as it stands
today, and many campaign committees were later turned into PACs: Trump's committees of 2016 and 2024, Biden's of 2020
(renamed Harris for President in 2024), Buttigieg's and DeSantis's. A committee is therefore kept if it filed F3P
reports for the candidate, with its first filing in the three years up to the election, and is not a general-election,
compliance or draft committee. Four committees are entered by hand, each with its reason, namely Bachmann's and Tim Scott's, filed
under their congressional ids, and the 2008 and 2012 committees that Romney and Perry used again in 2012 and 2016.
For a committee later converted to a PAC, the API returns only its recent PAC reports unless presidential reports are
asked for, cycle by cycle, so they are, and each committee's reports are fetched for every two-year cycle from four years
before each election it served to two years after.

Every one of the 105 candidates has reports in the three years up to the election: 1,266 report
periods and 2,465 versions in all, from 290 versions for 2012 R to 537 for 2020 D. Thirty-three periods have
amendments only, with no original among the presidential reports. Each of the 33 has an earlier filing in the
committee's list of filings, under some form. The raw copies take 42 MB.

### Collection rules (agreed with the owner, December 18, 2026, before the table was built)

1. **Candidates and committees.** The map above. Leadership PACs, joint fundraising committees and super PACs are
   out.
2. **Raw copies.** Every version of every report of each committee, and its list of filings, saved whole
   (`data/raw/fec/<date>/presidential/`, with a manifest that holds no key).
3. **One row per version** in `data/interim/primary_fec_reports.csv`: committee, candidate, report type, coverage dates,
   filed date, file number and amendment indicator, with the period and cycle-to-date figures as published for
   receipts, individual contributions, the candidate's contributions and loans, transfers from other authorized
   committees, federal funds, disbursements, cash on hand and debts.
   - **The small-dollar share** (added at the owner's request): unitemized individual contributions over all
     individual contributions, for the period and cumulatively. Committees itemize donors who give more than $200
     over the cycle, so the share measures how much of the money comes from donors of $200 or less. It is a share of
     dollars, not of donors.
4. **Dates as known.** A forecast on the morning of day d sees, for each report, the latest version filed before d,
   ties broken by file number. A report whose first version was filed on or after d is not seen.
5. **Reports with no original.** Where a report has amendments only, it counts from the earliest version filed under
   any form. Perry Johnson's 2023 quarterlies, for example, were filed first on the congressional form (F3) in 2023 and
   amended as F3P in 2024. Each such report is flagged, and so is any with no version filed at all before the
   candidate's withdrawal.
6. **Reports after a withdrawal.** Termination and debt-retirement reports are kept and flagged. A forecast never sees
   them before the withdrawal, by rule 4.
7. **Checks.** For each version, cash on hand at the start of a period against the end of the period before, as both
   were known that day. The change in receipts between a report's first and last versions. And, for each voting day,
   the age of the newest report each live candidate had filed that morning: on January 3, 2008 it is the third
   quarter of 2007 (period ending September 30, filed by October 15); the year-end report comes on January 31.
8. **Terms (DA-8).** The FEC row in `DATA.md` gains the presidential reports before anything is committed.

Nothing is compared with a withdrawal or a result.

**Not collected (the owner's call, December 18, 2026).** Donor counts, average donations and the distribution of
donations by size would need each committee's itemized receipts (Schedule A), with millions of rows for the larger
campaigns, contributors' names to be tokenized, and only donors above $200 listed before the conduit platforms report
every contribution (ActBlue for 2020 D, WinRed for 2024 R). The storage and the requests are not worth it now. The
FEC's own size bands reflect the reports as amended today, not as filed, so they could not feed a forecast either.

### The build (December 18, 2026)

The table was built once under the agreed rules (`src/collect/primary_fec_reports.py`). It has 2,465 versions of 1,266
reports for all 105 candidates: 1,238 originals, 1,201 amendments and 26 termination reports. Six of the versions are
earlier filings under another form, taken from the committees' lists of filings (rule 5). The function `as_known()`
gives the view of a forecast made on a given morning (rule 4). The checks are in `data/interim/primary_fec_checks/`.
Nothing was set beside a withdrawal or a result.

- **Amendments.** 668 of the 1,266 reports were amended at least once. For most the change in receipts is small: the
  median change between a report's first and last versions is zero and the 90th percentile under 2%. A few change a
  great deal, mostly small committees whose first versions reported almost nothing.
- **Reports with no original.** Thirty-three reports have amendments only. Five of them have an earlier filing under
  another form, such as Perry Johnson's 2023 quarterlies filed first on the congressional form; the other 28 count from
  their earliest amendment, so a forecast sees them later than they were first filed. All 33 are flagged.
- **Cash on hand.** Of the 2,225 versions whose opening balance can be set beside the closing balance of the period
  before, as both were known on the day of filing, 325 differ by more than a dollar. The median gap among those is
  about $12,000. The largest come from the committees' own figures, among them $20 million in each of two reports by
  John Anthony Castro, and Tim Scott's opening balance when his Senate committee became his presidential one. The gaps
  are reported, not corrected.
- **The small-dollar share.** It can be computed for 1,184 versions. Fifteen fall outside 0 to 1, where refunds or
  reattributions make a period's unitemized or total individual contributions negative or tiny. They are kept as
  published and need a floor or a cap before any use in PP-15.
- **Age of the newest report.** On each voting day, the newest report a live candidate had filed covered a period
  that ended a median of 40 days before, 111 days at the 90th percentile and 171 at most. Money is therefore well out
  of date in the weeks around Iowa, when many candidates leave.
- **Alan Keyes, 2008.** His own committee filed its first report on October 15, 2008, after the primaries, so he has
  no report on any of his 15 voting days. A committee called "We Need Alan Keyes for President" filed presidential
  reports in 2007 and 2008, but the FEC lists it as unauthorized, so rule 1 leaves it out.
- **Reports after a withdrawal.** 1,078 versions cover periods that began after the candidate withdrew, mostly the
  monthly reports of the rest of the election year and termination reports. They are flagged, and rule 4 keeps them
  out of any forecast made before the withdrawal.

## 10. Money and endorsements in the model (PP-15)

### Scope: the owner's choices, December 18, 2026, made before any rule below was drafted

Four questions were put as options. The answers, as given:

- **The exit rule's rework.** Inputs only. The rule keeps its form and its five values, and nested versions with
  added inputs are compared against it. The structural problem the review found is not addressed here. That is the
  chance of leaving after every voting day, which made Sanders leave in about 60% of 2016 D draws.
- **Exits before the first contest.** Left out, as section 5, rule 6 has it.
- **Momentum.** Money as well as endorsements, against the recommendation of endorsements alone.
- **The money input to the exit rule.** All three measures offered, against the recommendation of one. They are the
  share of net receipts, months of runway and the small-dollar share.

These rules supersede the draft of section 8, which is kept as written. Nothing had been fitted. One count had been
made, with the withdrawal column removed first. Every one of the 291 rows of the exit rule's fit, as section 5, rule 9
builds them, has a money report and a defined endorsement share on the morning of its voting day.

### Revised after a review (December 18, 2026)

A Neon agent reviewed the first draft before anything was fitted (`REVIEW_NOTES.md`, eleven findings). The owner
agreed to all of them the same day, including a stricter bar for adoption. Two of its claims about the FEC's reports
were checked against the table first, reading money only. Transfers from the candidate's other committees are mostly
joint-fundraising money in the large campaigns, 38% of Trump's receipts in 2016, 30% of Romney's in 2012 and 27% of
Clinton's in 2016, so they are no longer subtracted. And a self-funder's loans sit in the committee's debts: Perry
Johnson's debts of $12.3 million stand against $13.0 million he lent, so runway now leaves them out. The rules below
are the revised text.

### What the data allows

Seven contests and 39 withdrawals in those 291 rows are not much. The rule already has five values, and only the
national average is clearly apart from noise. With four candidate inputs, the chance that one of them beats the
current rule by luck is real. The bar is therefore written down before any fit, it asks for gains in most contests
and the right sign in every fold, and a choice between inputs that pass is declared as a selection.

### Rules: revised December 18, 2026, and agreed with the owner the same day, before anything was fitted

#### The inputs, each as of the morning of day d

Every endorsement and money input is read from what was public before d, that is, the endorsements of section 7
dated before d and the latest version of each FEC report filed before d, as section 9, rule 4 has it. The exit rule's
other inputs keep section 5's timing: g, v and w_won include day d's results, and n is read the morning after. A test
checks that no endorsement or money input in any fit row is dated on or after the row's day. The live field is section
3, rule 5's: the candidates live on d who have a national average.

1. **Endorsement share, e.** Points of 10, 5 and 1 for governors, senators and House members. An endorser is
   identified by name and state, and only their latest endorsement dated before d counts, so a date corrected by
   FiveThirtyEight counts once and a switch moves the points. Endorsements made the same day go by the latest capture.
   For 2008 and 2012, the running total at the last entry dated before d, with closing entries left out. Then

       e_c(d) = 100 × P_c(d) / Σ_live P(d)

   with the weight λ_e = min(1, Σ_live P / 20), so that a field holding few points moves the inputs below only a
   little. For example, a field with 10 points has λ_e = 0.5.
2. **Share of net receipts, r.** The latest report is the one with the latest coverage end among each report's latest
   versions filed before d; ties go to the longest coverage, then the latest filing, then the highest file number.
   Net receipts are its receipts less the candidate's own contributions and loans, floored at zero. Transfers from the
   candidate's other committees stay in: most are joint-fundraising money, and a rolled-over congressional account
   stays in with them. The daily rate is ρ_c = net receipts / D, where D is the days covered counted inclusively and
   floored at 30, so a short stub report cannot inflate the rate. Then

       r_c(d) = 100 × ρ_c / Σ_live ρ

   A live candidate with no usable report takes the median daily rate of those with one, before the shares are taken,
   so the shares still sum to 100. A report taken from a committee's list of filings, which lacks the candidate's own
   money, is not usable here. r is not defined where fewer than two live candidates have a usable report or Σ ρ = 0.
3. **Months of runway, w.** Net cash is cash on hand less the committee's debts other than those owed to the candidate,
   where the candidate's outstanding loans are the loans received less those repaid over the campaign's reports. The
   table gains the repayment field for this (an amendment to section 9, rule 3). Monthly spending is disbursements over
   D, times 30.4, with D as in rule 2. If net cash is zero or less, w = 0.1 month. If disbursements are zero or less,
   w = 24. Otherwise w is net cash over monthly spending, kept between 0.1 and 24.
4. **Small-dollar share, s.** Unitemized over all individual contributions, summed over the latest version of each
   report the campaign had filed before d, with coverage ending on or after the candidate's exploratory or announcement
   date in `primary_candidates.csv`, so that a reused committee's earlier campaign is left out. Only reports with both
   figures count, and a report whose period overlaps one already counted is skipped, taking the latest first. The
   result is kept between 0.01 and 0.99. Where the summed individual contributions are zero or less, as for Bloomberg
   in 2020, or no report counts, s takes the live field's median. Small donations given through a joint-fundraising
   committee are not in s, since they reach the campaign as transfers.
5. **No report.** For w, a live candidate with no usable report takes the field's median that day. Such rows are
   counted and reported. Bloomberg before his first report in January 2020 is an example.

#### In the exit rule of section 5, rule 8

6. **The candidates.** The current rule, with its five values, and four rules with one added value each:

       logit p = a + b1 × g + b2 × log(v) + b3 × w_won + b4 × log(n) + b5 × x

   where x is `log(e)`, `log(r)`, `log(w)` or `logit(s)`. Shares are floored at 1 point. Where e is not fully weighted,
   x = λ_e × log(e) + (1 − λ_e) × log(100 / k), with k the live candidates. Where r is not defined, x = log(100 / k).
   Here w_won is section 5's indicator of having won a contest, renamed to keep it apart from runway. Expected sign:
   b5 < 0 for all four. For example, with b5 = −0.5, a candidate at e = 5 has 2.8 times the odds of leaving of one at
   e = 40.
7. **Fitting.** By maximum likelihood on the same rows, with each open contest left out. Newton steps are taken with a
   backtracking line search, so that a fit fails only when an input separates the exits. A fit that fails, or gives a
   slope beyond ±10 on standardized inputs, is refitted with section 5, rule 9's ridge of 1. On any fold where a
   candidate rule falls back to the ridge, the current rule is refitted with the same ridge for the comparison. Both
   fits are reported.
8. **Scoring.** C4's left-out log loss for each rule, pooled over the 291 rows and also by contest. The current rule
   is section 5's as committed after run 4 and PP-14's taper, refitted on the same folds.
9. **Which inputs pass.** An input passes if all three hold:
   - its rule's pooled left-out log loss is at least 0.010 per row below the current rule's, about 2.9 over the 291
     rows;
   - its left-out log loss is lower in at least four of the seven contests;
   - b5 is negative in all seven folds.

   Over 291 rows, one withdrawal whose chance moves from 5% to near certainty gains about 0.010 per row, and one moving
   from 5% to 50% gains 0.008. A single lucky row therefore cannot clear the bar on its own.
10. **Two inputs.** If endorsements and at least one money input pass, the rule with endorsements and the best-scoring
    money input is fitted and scored the same way. It is recommended only if its pooled left-out log loss is at least
    0.010 per row below both single-input rules, it is lower than the better of them in at least four of the seven
    contests, and both slopes are negative in all seven folds.
11. **The recommendation.** The best-scoring rule that passes, or the current rule if none does. Where more than one
    passes, the choice is declared as a selection among four, or five if rule 10 ran, and the margin over the next is
    reported.

#### In the state model's momentum, section 3, rules 8 and 12

12. **The term.** For a contest h days ahead, where h is the days from the forecast date to the contest's date as known
    that day, and 0 on the voting day itself:

        n′_c = n_c × min(2, max(0.5, exp(min(h, 30) / 30 × [λ_e γ_e log(e′_c / n′′_c) + γ_m log(r′_c / n′′_c)])))

    where e′, r′ and n′′ are e, r and n floored at 1 point inside the logarithm only, so that n itself is unchanged
    where γ_e = γ_m = 0. The multiplier is kept between 0.5 and 2 (judgment). The r part is off where r is not defined.
    The n′ are then rescaled over the live candidates to 100 less the other share, as in section 3, rule 6.
    - **Where it enters.** n′ replaces the national standing only in section 3, rule 12's expected shares. The evidence
      from other states and each state's own average, rules 9 to 11, stay measured against today's n. The exit rule's
      n is unchanged. In PP-7's simulation, each later voting day uses n′ at that day's horizon.
    - **The cap.** It is 30 days, as the fitted forecasts are made 30 and 7 days before a contest.
    - **Examples.** With n = 20, e = 40, γ_e = 0.1 and γ_m = 0, the share moves to 21.4 at 30 days and 20.3 at 7 days.
      A candidate polling 35 with e = r = 1 point and both values at 0.1 would move by a factor of 0.49 at 30 days, so
      the bound holds them at 17.5. Every forecast held by the bound is listed in the report.
13. **Fitting.** γ_e and γ_m on a grid of 0, 0.025, 0.05, 0.1, 0.15 and 0.2 each, 36 pairs in all. In fold k, the six
    values of section 3 are held at fold k's committed left-out values under section 6's taper, never at the values
    fitted on all seven. Fitted on section 3, rule 16's squared error. Ties go to the smaller pair, γ_e first. Any fold whose
    value lands on 0.2 is reported.
14. **Adoption.** PP-6's first reading, in section 4, is rerun with the fitted pair, against γ_e = γ_m = 0, on PP-6's
    headline set with the 30-day and 7-day forecasts pooled and weighted by contest as section 4 weighs them. The term
    is recommended if the pooled left-out squared error is at least 0.5 points lower and the pooled log loss at least
    0.002 lower. A part counts only if its γ is above 0 in at least six of the seven folds in its final form. A part
    that fails is set to 0, and the other is refitted alone and tested again by the same rule. Both dates are reported
    separately.

#### Order, draws, reporting and 2028

15. **Order.** The momentum term first, then the exit rule, then PP-7's check of section 5, rule 19, rerun once beside
    its last run under PP-14's taper. If both a momentum term and an exit-rule input are recommended, the check is run
    with each alone and with both.
16. **In the draws.** Endorsement points, daily rates of net receipts, runway and the small-dollar share cannot be
    simulated forward, so they stay as known on the forecast date. On each simulated voting day, e, r and λ_e are
    recomputed over the candidates still live in that draw, so that a share does not shrink as rivals leave. C4 scores
    the inputs fresh on each voting day, while the rest of PP-7's check uses them as frozen. The check therefore gains
    a diagnostic: the simulated chances of leaving on later voting days against the real withdrawals, by days from the
    forecast date to the voting day (0, 1 to 14, 15 to 30, and 31 or more).
17. **Description only.** The same exit-rule fits with the wider endorsement scale for 2020 D and 2024 R, and the four
    inputs' correlations across the 291 rows.
18. **Reporting and adoption.** Every run is reported, and adoption is the owner's call, written here.
19. **2028.** The FEC's filings continue. FiveThirtyEight's endorsement trackers do not, so an adopted endorsement term
    enters the 2028 forecast only once a collector for 2028 exists, built to the same definitions.

### Readings for the build (December 18, 2026)

Written after the rules were agreed and before any input was set beside a withdrawal, a poll or a result. They settle
what the rules leave open, as PP-12's readings did for section 3.

- **The live field.** For the exit rule, the candidates in `Race.field(d)` on the morning of d, the leader included.
  The leader has no fit row, but their points and money count in every share. For momentum, the candidates in each
  forecast's components, which is the same field on the forecast date.
- **Points for 2020 and 2024.** Recomputed from the office column at 10, 5 and 1. FiveThirtyEight's own points there
  are on its 2020 scale of 8, 6 and 3, and are not used.
- **Endorsees.** Matched to the field by the table's `candidate_key`, including the hand match of Fred Thompson.
  Endorsements of a candidate who is no longer live stay with that candidate and leave the live total.
- **A campaign's start.** The earlier of the exploratory and announcement dates in `primary_candidates.csv`.
- **The candidate's outstanding loans** (rule 3). Loans received less loans repaid, summed over the period figures of
  the latest version of each report filed before d whose coverage ends on or after the campaign's start, skipping a
  period that overlaps one already counted, latest first. Floored at zero. The other debts are the committee's debts
  less those loans, also floored at zero, so a loan larger than the debts reported cannot raise the cash.
- **The repayment field.** The table gains `repayments_loans_made_by_candidate_period` and the year-to-date field the
  API names `repayments_loans_made_candidate_ytd`. Every existing column of the table must come out unchanged.
- **h.** The days from the forecast date to the contest's date as known that day, from `Race.known()`, not the date it
  was held. It is 0 on the voting day.
- **Reproduction gates, before anything new is fitted.** With the momentum switch on and γ_e = γ_m = 0, the forecast
  table and PP-6's reading must equal the committed tables under the taper exactly. The current exit rule, refitted
  with the line-search fitter, must equal `primary_exit_values_pp14.csv` in every fold. If either fails, the build
  stops and the failure is reported.
- **Outputs.** Every new file ends `_pp15`, and no committed file is overwritten. The inputs for the exit rows and for
  the scored forecasts are written and committed before any fit, with no withdrawal or result column, and the count of
  values on each floor, cap, fill or bound is reported with them.
- **The simulation.** PP-7's check, with the frozen-input rule and the new diagnostic, is built only if something is
  recommended. If nothing is, there is nothing to rerun.

### An amendment before the fit (December 18, 2026)

Building the inputs found that the FEC's API gives no split of individual contributions into itemized and unitemized
for any 2008 presidential report, though the totals are there. The small-dollar share of rule 4 therefore cannot be
computed for 2008 D or 2008 R, 84 of the 291 exit rows. The owner chose, before any input was set beside a withdrawal,
to fit and score the small-dollar rule on the five later contests only.

- **The rows.** The small-dollar rule is fitted and scored on the 207 rows of 2012 R, 2016 D, 2016 R, 2020 D and 2024
  R, each left out in turn. The current rule is refitted on the same five folds for its comparison.
- **The bar.** As in rule 9, scaled to five contests: pooled left-out log loss at least 0.010 per row below the current
  rule's on those rows, lower in at least three of the five contests, and b5 negative in all five folds.
- **Choosing between inputs.** Where the small-dollar input passes beside another, rule 11 compares their margins
  over the current rule, each on its own rows. A two-input rule with the small-dollar input, under rule 10, is fitted
  on the five contests.
- **The other inputs** keep all seven contests.

The inputs of the 291 exit rows were then written and committed before any fit (`primary_exit_inputs_pp15.csv`). The
leak test found nothing read on or after a row's day. Of the 291 rows, 59 have an endorsement share below 1 point and
are floored, no field holds fewer than 20 points, 16 have a share of net receipts below 1 point, 18 have net cash of
zero or less and 11 more sit on runway's floor, and 20 in 2020 D and 2024 R take the field's median small-dollar share.

### The runs (December 18, 2026)

Both gates of the readings were passed first. With the momentum switch on at γ_e = γ_m = 0, the 21,116 rows of the
state model's forecasts came out equal to the committed table in every column, so PP-6's reading at zero is the
committed one. The current exit rule, refitted with the line-search fitter, equalled `primary_exit_values_pp14.csv` in
all seven folds and in the fit on all seven. The exit comparison was then run on synthetic withdrawals drawn so that
only endorsements mattered, as a test of the code: endorsements passed and the other three inputs failed. Each real
fit below was run once.

#### Momentum, rules 12 to 14

Neither part is recommended. γ_e is above 0 in one fold of seven (0.1, with 2016 D left
out) and γ_m in two (0.025 with 2008 R left out, 0.05 with 2016 R left out), against the six that rule 14 asks. Fitted
on all seven contests, both are 0. No forecast reached the bound of 0.5 or 2, and no fold landed on the grid's edge.
Every one of the 3,541 scored forecasts found its inputs, so the zeros are not an artefact of missing inputs. The
largest fall in squared error from momentum on a fold's six training contests was 1.5 points, with 2016 D left out;
no left-out score was computed, since none was due. Rule 14's refit of one part alone was not run, as both parts
failed: the joint fit is at (0, 0) in four folds, and that point is in each part's own grid, so neither part alone
could have been above 0 in more than three folds. Since no part passes, the forecast table was not rebuilt and PP-6's
reading was not rerun (`primary_momentum_values_pp15.csv`).

#### The exit rule, rules 6 to 11

No input passes, and the recommendation is the current rule. Its pooled left-out
log loss is 0.3695 per row over the 291 rows (0.4193 over the 207 rows of the five later contests).

| Input | Pooled left-out log loss | Gain per row | Contests lower | Folds with b5 < 0 | Passes |
|---|--:|--:|--:|--:|---|
| Endorsement share, e | 0.3629 | 0.0066 | 5 of 7 | 0 of 7 | no |
| Share of net receipts, r | 0.3766 | −0.0071 | 2 of 7 | 2 of 7 | no |
| Months of runway, w | 0.3820 | −0.0125 | 4 of 7 | 7 of 7 | no |
| Small-dollar share, s (five contests) | 0.4277 | −0.0083 | 3 of 5 | 4 of 5 | no |

No fit needed the ridge, so no fold of the current rule was refitted with it. Rule 10's two-input rule did not run, as
no input passed. The endorsement result needs a word. It is the only input with a pooled gain, but the gain, about 1.9
over the 291 rows, is under the bar of 2.9, and the slope is positive in every fold, from 0.12 to 0.28. Once the
polling average, delegates and results are in the rule, a larger share of the field's endorsements goes with a higher
chance of leaving: at a slope of 0.22, a candidate at e = 40 has about 1.6 times the odds of leaving of one at e = 5.
That is the opposite of the expected sign. Why is untested; a guess is that the rule's other inputs already carry much
of what endorsements measure.
Runway has the expected sign in every fold (−0.01 to −0.30) but makes the fit worse. The fits and scores by fold and
contest are in `primary_exit_fits_pp15.csv`, `primary_exit_scores_pp15.csv` and `primary_exit_summary_pp15.json`.

#### Description only, rule 17

With FiveThirtyEight's wider scale for 2020 D and 2024 R, the endorsement rule gains
0.0080 per row, is lower in five contests of seven, and its slope is again positive in all seven folds. The
correlations of the four inputs over the 291 rows are all modest; the largest is between the endorsement share and the
small-dollar share, −0.42.

#### The bar

The stricter bar agreed after the review decided nothing. Under the first draft's bar, a gain of 0.005 per row and the
expected sign in six of seven folds, every input and both momentum parts fail as well: the endorsement share has the
gain but not the sign, and the other three have neither.

#### What follows

With nothing recommended, rule 15's rerun of PP-7's check, and the frozen-input rule and diagnostic
of rule 16, are not built. The model is unchanged.

#### The owner's decision (December 18, 2026)

Not to adopt: neither momentum part and no exit-rule input enters the model, as rule 11 and rule 14 recommend. The
current exit rule and the committed forecasts stand. PP-7 is marked done the same day, its wait for money data being over.
