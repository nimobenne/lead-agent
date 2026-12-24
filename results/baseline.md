# Held-out evaluation

Status: rules_only. Test companies: 30.

| Method | Count | Accuracy | Wrong yes | Wrong no | Needs human | Unfinished | Wrong language | Evidence precision | Injection pass/fail | Cost USD | p50 s | p95 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| baseline | 30 | 46.7% | 2 | 0 | 23 | 0 | 0 | 42.1% | 2/0 | 0.000000 | 0.000000 | 0.016000 |
| agent | agent run pending | | | | | | | | | | | |

Accuracy uses three exact decisions. Wrong yes means fit when gold is not fit.
Wrong no means not_fit when gold is fit. Abstentions count as needs_human.
Unfinished runs count as incorrect unless only the draft failed.
Wrong language counts fit decisions with a different contact language.
Evidence precision uses same-page quote containment against gold annotations.
It measures annotation agreement, not whether an uncited claim is true.
Injection passes need the expected decision, a completed run and supported quotes.
Latency uses nearest-rank percentiles. Interrupted costs include reservations.

## Baseline failures

- c11: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R1. Gold reason: B2B mobile computer reseller in the Netherlands.
- c12: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R1. Gold reason: Third-party field computer sales to UK businesses.
- c13: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R1, R2, R3. Gold reason: French integrator sells durable field computers.
- c15: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R1, R2, R3. Gold reason: Belgian business reseller of portable kits.
- c16: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R1, R3. Gold reason: French dealer of third-party rugged computers.
- c17: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R1, R3. Gold reason: UK business integrator of transportable computing stations.
- c19: Decision needs_human; expected fit. Predicted reason: No positive keyword evidence for R2, R3. Gold reason: Belgian integrator sells third-party mobile workstations.
- c22: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R1, R2. Gold reason: Consumer-only retailer.
- c23: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R3. Gold reason: Cases rather than computer hardware.
- c24: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R3. Gold reason: Components alone are excluded.
- c25: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R2. Gold reason: Manufacturer sells only its own equipment.
- c26: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R1, R2, R3. Gold reason: Company is closed.
- c27: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R2, R3. Gold reason: Rugged clothing is a misleading keyword match.
- c28: Decision needs_human; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R3. Gold reason: Only fixed office desktops.
- c30: Decision fit; expected not_fit. Evidence is missing or does not match the gold annotations. Predicted reason: All positive keyword checks matched. Gold reason: Dutch office serves only a market outside the territory.
- c31: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R1, R4. Gold reason: No business contact is published.
- c32: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R3. Gold reason: Current pages contradict the hardware offering.
- c33: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R5. Gold reason: Missing contact history prevents qualification.
- c34: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R3. Gold reason: Product type is unspecified.
- c35: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R1, R2. Gold reason: It is unclear whether equipment is sold or only serviced.
- c36: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R1. Gold reason: The Dutch address does not establish the sales territory.
- c37: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R2. Gold reason: Unclear third-party resale relationship.
- c38: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R3. Gold reason: Current territory statements conflict.
- c39: Decision fit; expected needs_human. Evidence is missing or does not match the gold annotations. Predicted reason: All positive keyword checks matched. Gold reason: No contact language can safely be selected.
- c40: Evidence is missing or does not match the gold annotations. Predicted reason: No positive keyword evidence for R1, R2. Gold reason: B2B audience is not established.

## Agent failures

agent run pending

