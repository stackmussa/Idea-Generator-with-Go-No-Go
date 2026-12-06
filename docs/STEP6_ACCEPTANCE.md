# Step 6 acceptance checklist — 2026-12-06

| Requirement | Evidence | State |
| --- | --- | --- |
| Final Kaggle run and local final-tag import | Saved run, manifest, digest in STEP6C/STEP6D | Verified as experimental |
| 300 examples, six dimensions, disjoint ideas, Section 10 exclusion, internal evidence links | Read-only private package audit in STEP6H | Verified |
| 60 held-out manual approvals | Mussa 30, Nisar 30; IDs and judgments match packaged test set | Verified for held-out set |
| All score levels | No score level 5 in the package | Open |
| Comparable base and final evaluation | Saved 60-example prediction files; final has zero numerical outputs | Measured; final not accepted |
| Hosted teacher comparison and per-score cost | No comparable hosted predictions or cost | Open |
| Base default and final opt-in | Live M3 readiness, manifest selection | Verified |
| M12 controlled defenses and challenge logic | Four focused tests passed; earlier controlled suite | Controlled only |
| M13 trace and budget stop | Persisted failed live Validate trace; 100-token preflight and decline | Verified for observed paths |
| Successful Discover/Validate, citations, M11 verdict, history/What-if | Disposable live runs did not complete an accepted result | Open |
| Connected frontend recovery, activity, challenge, accessibility and themes | Live gateway browser test passed; demo themes/layout/accessibility/recovery passed with 25 local screenshots; no completed live workflow UI | Partially verified |
| Live hosted fallback | Historical response rejected by M10; strict budget rejects unbounded calls | Open |
| CI and reciprocal reviews | All eleven existing heads have four passing PR-attached checks; no submitted human reviews | Open until integration passes and humans approve |

The detailed observations and limits are in [STEP6H.md](STEP6H.md). No open item is converted to a pass by an abstention, a synthetic fixture, or a zero configured local cost rate.

Targeted update: base Validate completed with saved insufficient-evidence verdict and valid citations. Discover was interrupted; live What-if and challenge remain open.
