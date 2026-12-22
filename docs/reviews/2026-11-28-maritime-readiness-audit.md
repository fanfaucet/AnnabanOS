# AnnabanOS Maritime Readiness Audit

> **Document status:** AI-generated repository audit; working draft; not an independent engineering certification.  
> **Prepared for:** Jacob Wayne Kinnaird  
> **Audit date:** 2026-11-28  
> **Repository:** https://github.com/fanfaucet/AnnabanOS  
> **Initial inspected source reference:** `ece3ecf99cf63e36e4aaf2d71e316e7335af6dc1`; implementation and documentation are on branch `docs/maritime-readiness-audit-2026-11-28` (audit update commit: `b74e1b518641d8c0e500d91e1ffbea5e971e095c`; subsequent workflow adjustment recorded separately)  
> **Active scope:** Read-only maritime advisory: AIS/weather ingestion, vessel-state representation, distance/ETA calculation, route checks, and provenance.  
> **Control boundary:** No autonomous vessel command or actuator interface is in scope.

## 1. Executive finding

The public repository was inspected through its repository metadata, README, selected source/test files, and code searches. The repository is public and its default branch is `main`.

The initial repository search did **not** locate an existing maritime implementation. In response, this branch adds a deliberately narrow first vertical slice: a validated Haversine great-circle distance helper, unit tests, and a dedicated GitHub Actions workflow. AIS/weather ingestion, vessel-state modeling, ETA, route checks, and route whitelists remain unimplemented/not located.

The Haversine source and test artifacts are now present on this branch. An isolated local copy of the authored function and tests passed 12 tests with `PYTHONPATH=. python -m pytest -q`; the live repository branch could not be cloned in this execution environment, and a completed GitHub Actions run has not been observed. Therefore the result is a local test of the reconstructed implementation, **not a verified run against the remote checkout**. This is not a navigational safety certification.

## 2. Artifact-backed repository findings

| Artifact | Direct repository link | What the inspected artifact supports | Status |
|---|---|---|---|
| README | https://github.com/fanfaucet/AnnabanOS/blob/main/README.md | Describes advisory scaffolds and a benchmark package; does not document a maritime runtime. | Inspected |
| Main FastAPI entry point | https://github.com/fanfaucet/AnnabanOS/blob/main/main.py | Creates a FastAPI app titled “AnthropicAI MVP v2.0” and includes `api.stream_endpoints`. | Implemented artifact; runtime/test status not established by this inspection |
| Internal API runtime tests | https://github.com/fanfaucet/AnnabanOS/blob/main/tests/test_internal_api.py | Contains tests for bearer-token auth, event append/read, hash-chain checks, duplicate IDs, forged previous digest rejection, unknown-field rejection, missing actuation route, and tamper detection. | Test code exists; latest run result not verified |
| Internal API workflow | https://github.com/fanfaucet/AnnabanOS/blob/main/.github/workflows/internal-api-tests.yml | Defines a GitHub Actions job that installs dependencies and runs internal API and boundary tests on matching pushes or manual dispatch. | Workflow definition exists; current run status not established |
| Boundary-lint README | https://github.com/fanfaucet/AnnabanOS/blob/main/annaban_boundary/README.md | States that a missing boundary label can fail linting; review-required is not equivalent to verification; hashes prove byte integrity, not identity or truth. | Documentation exists |
| Boundary tests | https://github.com/fanfaucet/AnnabanOS/blob/main/tests/test_annaban_boundary.py | Includes a test that an unlabeled metric fails validation. | Test code exists; latest run result not verified |
| Maritime geometry | https://github.com/fanfaucet/AnnabanOS/blob/docs/maritime-readiness-audit-2026-11-28/maritime_advisory/geometry.py | Validates coordinate bounds and calculates spherical great-circle distance in km and nautical miles. | Implemented on this branch; CI result pending |
| Maritime geometry tests | https://github.com/fanfaucet/AnnabanOS/blob/docs/maritime-readiness-audit-2026-11-28/tests/test_maritime_geometry.py | Covers zero distance, known equatorial distance, symmetry, invalid bounds, and non-finite inputs. | Test code exists; isolated local equivalent passed 12 tests; remote CI pending |
| Maritime geometry workflow | https://github.com/fanfaucet/AnnabanOS/blob/docs/maritime-readiness-audit-2026-11-28/.github/workflows/maritime-geometry-tests.yml | Runs the geometry test file under Python 3.11 with pytest. | Workflow defined; remote run result pending |

The inspected source reference had no returned commit-status entries. The new implementation commit also had no status entries at the time checked. No completed CI run was available to confirm passing tests; do not interpret missing status entries as success.

## 3. Maritime capability register

| Capability | Required artifact to promote status | Current classification |
|---|---|---|
| AIS ingestion | Provider/receiver module, schema validation, timestamp and source handling, stale-data behavior, tests using sanitized sample messages | **Proposed — not located** |
| Weather ingestion | Provider client, marine forecast/observation schema, source timestamp, cache/freshness handling, failure tests | **Proposed — not located** |
| Vessel-state model | Typed vessel/position model, coordinate and timestamp validation, test fixtures | **Proposed — not located** |
| Haversine distance | `maritime_advisory/geometry.py`; tests in `tests/test_maritime_geometry.py` | **Implemented on review branch; tests pending CI confirmation** |
| ETA estimate | Explicit speed/time units, assumptions, missing/stale-speed handling, tests | **Proposed — not located** |
| Route checks | Route geometry/constraints module, defined input/output contract, positive and negative tests | **Proposed — not located** |
| Port/route whitelist | Versioned configuration, validation, tests for allowed and denied routes | **Proposed — not located** |
| Read-only boundary | Architecture and integration tests demonstrating no vessel command/actuator path | **Partially supported by a different internal API test**; maritime-specific boundary not established |
| Audit/provenance | Event schema with source, observed-at/received-at timestamps, version, status, digest and correction linkage | **Generic audit concepts/tests exist; maritime provenance integration not located** |

Do not promote any row to Implemented or Tested based only on this document. Promote it only after locating the corresponding artifact and verifying the relevant behavior.

## 4. Minimum acceptance tests for the maritime pilot

1. **Input validation:** Reject invalid coordinates, malformed timestamps, impossible values, and missing required fields.
2. **Freshness:** Label stale AIS and weather inputs; never present old data as current.
3. **Provenance:** Record source/provider, source timestamp, ingestion timestamp, schema/version, and any normalization applied.
4. **Distance:** Test known coordinate pairs, symmetry, zero distance, and unit conversion.
5. **ETA:** Verify units and behavior for zero/unknown speed, stale positions, and implausible estimates.
6. **Route constraints:** Test permitted, prohibited, boundary, and unknown routes.
7. **Failure behavior:** Provider timeout, malformed response, unavailable data, and rate-limit response must fail closed to an explicit “unknown/unavailable” advisory—not invent a safe route.
8. **No actuation:** Verify the deployed API has no vessel command route, credentials, or network path that can issue commands.
9. **Audit integrity:** Test tampering detection and ensure corrections are appended or versioned rather than silently overwriting history.
10. **Reproducibility:** Record commit SHA, Python/runtime version, exact test command, result, and CI run URL.

A Haversine calculation estimates spherical great-circle distance; it does not by itself provide navigable route distance, account for shipping lanes, currents, weather, restricted areas, or vessel-specific constraints. ETA should be labeled as a simple estimate unless a validated routing model supports a stronger claim.

## 5. Real-world reference sources

These sources establish relevant external facts and potential data interfaces; they do **not** establish that AnnabanOS currently consumes them.

- **International Maritime Organization — AIS transponders:** https://www.imo.org/en/ourwork/safety/pages/ais.aspx  
  Describes AIS information such as identity, position, course, speed, and navigational status. The IMO also discusses security concerns around publishing AIS-derived ship data. Access and redistribution rights must be assessed before selecting a provider.
- **U.S. National Weather Service — API documentation:** https://www.weather.gov/documentation/services-web-api  
  Documents coordinate-based forecast endpoints and explains that coastal marine grid forecasts are available through the `forecastGridData` property. The API is U.S.-focused; global coverage needs a separate provider strategy.
- **U.S. National Weather Service — Marine services:** https://www.weather.gov/marine/  
  Lists marine forecast and warning products. Forecasts are guidance and should retain source timestamps, warnings, coverage limitations, and freshness metadata.
- **NOAA — Real-time marine observations:** https://marinenavigation.noaa.gov/observations.html  
  Describes relevant observations including wind, waves, visibility, water levels, currents, and ice conditions.

Before production use, validate provider terms, geographic coverage, latency, data licensing, uptime, and the exact freshness guarantees of each feed. Do not describe AIS or weather as “live” without a successfully observed, timestamped retrieval.

## 6. Parallel research tracks

Keep these outside the active AnnabanOS maritime scope and label them separately as Proposed / Simulation unless artifact-level evidence supports another status:

- AetherOS and aerospace/habitat safety concepts.
- AnnabanHapticEngine ATTB-1.
- Wearable/eyewear and Apex Shift jacket concepts.
- IdentityKernel, DDS-Core, Dual-Rail Forensic Gate, and other governance modules not verified in the active maritime code path.
- Financial and investment scenarios, including modeled ARR, valuation ranges, and hypothetical capital allocations.

These tracks remain part of the broader project portfolio; their separation is a scope boundary, not a deletion or judgment of their value.

## 7. Modeled economics — separate from actual results

Any historical ARR, savings, valuation, IP valuation, or hypothetical investment allocation figures are **scenario inputs, not verified financial results**, unless backed by contracts, accounting records, valuation methodology, or documented investment terms.

Keep these in a separate scenario appendix. Record assumptions, calculation steps, sensitivity ranges, downside risk, and whether values represent revenue, operating margin, customer savings, enterprise valuation, equity value, or cash proceeds.

## 8. Next actions

1. Confirm the new geometry workflow passes on this branch; record the exact run URL and commit. The local reconstructed-copy run is not a substitute for this check.
2. Add typed vessel/position input models and validation tests.
3. Add source/freshness/provenance fields before connecting any external data feed.
4. Select a licensed AIS source and a weather provider with documented geographic coverage and usage terms.
5. Add route-constraint and whitelist tests before presenting route recommendations.
6. Run the repository's relevant CI workflow and link the exact run and commit in this register.
7. Update each status only when the cited artifact and result support it.

## 9. Review rule

This document is an AI-generated working audit based on repository artifacts returned during the review and public reference pages. It is not an independent security review, a navigational safety certification, or evidence of a deployed maritime service. Repository search can miss files and branches; recheck the repository before release or external reliance.
