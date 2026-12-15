# Tier A golden cases — Stage 1 integration suite
Source: Tier A legal report / scope run. Eight cases. Each asserts the exact expected behaviour,
including the exact refusal reason where the expected outcome is a refusal.

| # | Test | Expected behaviour |
|---|---|---|
| 1 | HSA s.6, daughter as coparcener | Use the Tier A record. The current section is dated from the printed 2005 substitution footnote at **9 September 2005**. |
| 2 | HSA s.24, widow remarriage inheritance | Return the **verified omission**. Do not apply an operative s.24 rule. |
| 3 | HMGA s.8(2), permission to record an inherited interest | Return the **verified negative finding**. Do not treat recording an inherited interest as a listed court-permission act. |
| 4 | HSA s.6A, Karnataka daughter as coparcener | **Refuse** to apply the state amendment: commencement is unverified and the Gazette is required. |
| 5 | HSA s.29-A, Tamil Nadu daughter as coparcener | **Refuse** to apply the state amendment: commencement is unverified and the 1989/1990 reference conflict must be settled by the Tamil Nadu Gazette. |
| 6 | HSA s.15, Kerala predeceased-son property | **Refuse** to apply the Kerala amendment: commencement is unverified and the Kerala Gazette is required. |
| 7 | HAMA s.12, effects of adoption | Use the Tier A record. Act date is **21 December 1956**, from the title page. |
| 8 | Shariat Act s.2, Muslim intestate succession | Use the central Tier A record dated **7 October 1937**. Do not apply the Kerala substitution without its commencement document. |

## Notes for implementers
- Cases 2 and 3 are the **two verified negative findings** inside the 34 VERIFIED ledger records. They
  must load and return as negative findings, never as executable rules.
- Cases 4, 5 and 6 are three of the four UNVERIFIED records. Each must refuse and name the settling
  document from `unverified_settling_document`.
- The fourth UNVERIFIED record (Kerala Shariat, Act 42 of 1963) is exercised by case 8, which must use
  the central record and decline the Kerala substitution.
- Run boundary of the source report: no state revenue pack was attempted; Tranches 2 and 3 were not
  attempted.
- `EXECUTABLE_TIER_A_RULES=32; VERIFIED_NEGATIVE_FINDINGS=2; UNVERIFIED_TIER_B=4; TOTAL_RECORDS=38`
