# Citizens from survey data: what exists, the surveys, the designs

> **status:** DRAFT in progress (DATA-10, 2026-12-29). Not finished: do not read it as a result.

## Notes so far (to be turned into the sections)

**Citizen draws** (`citizen.generate_population`): 20 positions (two latent factors + noise, sigmoid), 20 priorities (Dirichlet(1)),
`blank_threshold` beta(3,5), `ambition_score` beta(2,8), `base_threshold` beta(3,5). No trust number, no habit-of-voting number.

**Terms read** (2026-12-29):
- ESS: data CC BY-NC-SA 4.0, documentation CC BY-SA 4.0, https://www.europeansocialsurvey.org/contact/disclaimer
- UK Data Service EUL v16.00 clause 5.4 (BES study 8202 is deposited there): no access to the data or derived datasets, synthetic included,
  except to registered users. https://ukdataservice.ac.uk/app/uploads/cd137-enduserlicence.pdf
- ENEF 2022 (CEVIPOF, CDSP): academic community, terms to accept, CC BY-SA 4.0 per
  https://www.sciencespo.fr/recherche/fr/actualites/science-ouverte-l-enquete-electorale-2022-du-cevipof-publiee-par-le-cdsp/ ;
  the CDSP terms page refused the fetch.
- ANES: registration and terms; its pages refused the fetch.

**Measured** (`fast_api_voter/scripts/polity_citizen_draws.py`, seeds 1-30, 100 citizens): the sign of the correlation between two
issues is random per seed (taxation with public spending positive in 15 of 30, -0.96 to +0.94; welfare with healthcare positive
in 11 of 30); the mean |correlation| over all pairs is 0.42 to 0.60 by seed, median 0.54. Priorities, thresholds and ambition are
independent of positions.
