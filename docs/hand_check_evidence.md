# DET-4 source evidence

Fixed sample: four demo cases, then 16 cases selected across lanes with seed 20261130.
These are source quotations and tool recommendations for human review. Exact-quote verification does not establish that the case or action is legally correct.

Inspect the full provision and fill `reviewer_1`, `reviewer_1_label`, and `reviewer_1_reason` in `docs/hand_check.csv`. Use exactly `action correct`, `action wrong`, or `not a real case`. A second independent reviewer may fill the `reviewer_2` fields; disagreements then need a consensus label and reason. Run `python tools/scorecard.py --md` after all 20 cases are reviewed.

Mark `action correct` when the case is real and the recommended action is supported; `action wrong` when the case is real but the action should differ; and `not a real case` when the cited provisions do not establish the alleged duplication, overlap, conflict, or reference problem. State the source-based reason in one line.

## 1. 'apron' is defined in CAR-BR, Part-ADR and CAR-DEF

Case: `case:definitions:apron`

Lane: definitions

Tool action: `cross_reference`

Proposed home: `CAR-DEF|Apron (APN)`

Tool reason: CAR-BR Art. 3(18) and Part-ADR ADR.DEF.A.005 give the same meaning as CAR-DEF 'Apron (APN)'; keep one definition in CAR-DEF and refer to it instead of repeating it.

### CAR-DEF|Apron (APN) · PDF p. 20

```text
A defined area, on a land aerodrome, intended to accommodate aircraft for purposes of loading or unloading passengers, mail or cargo, fuelling, parking or maintenance.
```

### CAR-BR|3 · PDF p. 5

```text
(18) ‘apron’ means a defined area of an aerodrome intended to accommo date aircraft for
purposes of loading or unloading passengers, baggage, mail or cargo, fuelling, parking or
maintenance;
```

### CAR-AGA-PART-ADR|ADR.DEF.A.005 · PDF p. 17

```text
‘Apron’
A defined area, on a land aerodrome intended to accommodate aircraft for purposes of loading or
unloading passengers, mail or cargo, fuelling, parking, or maintenance.
```

## 2. 'apron management service (AMS)' is defined in CAR-BR, Part-ADR and CAR-DEF

Case: `case:definitions:apronmanagementservice`

Lane: definitions

Tool action: `cross_reference`

Proposed home: `CAR-DEF|Apron management service`

Tool reason: CAR-BR Art. 3(19) and Part-ADR ADR.DEF.A.005 repeat CAR-DEF 'Apron management service' word for word; keep one definition in CAR-DEF and refer to it instead of repeating it.

### CAR-DEF|Apron management service · PDF p. 21

```text
A service provided to regulate the activities and the movement of aircraft and vehicles on an apron.
```

### CAR-BR|3 · PDF p. 5

```text
(19) ‘apron management service (AMS)’ means a service provided to regulate the activities and
the movement of aircraft and vehicles on an apron;
```

### CAR-AGA-PART-ADR|ADR.DEF.A.005 · PDF p. 17

```text
‘Apron Management Service’
A service provided to regulate the activities and the movement of aircraft and vehicles on an apron.
```

## 3. Apron floodlighting: 'shall' in Part-ADR, 'should' in Part-VFI

Case: `case:obligations:CAR-AGA-PART-ADR|CS ADR-DSN.M.750+CAR-AGA-PART-VFI|CS VPT-DSN.C.340`

Lane: obligations

Tool action: `harmonize_wording`

Proposed home: `CAR-AGA-PART-ADR|CS ADR-DSN.M.750`

Tool reason: Part-ADR CS ADR-DSN.M.750 states the requirement with 'shall'; Part-VFI CS VPT-DSN.C.340 states the same requirement with 'should'. The expert decides which obligation is intended.

### CAR-AGA-PART-ADR|CS ADR-DSN.M.750 · PDF p. 699

```text
The arrangement and aiming of
floodlights shall be such that an aircraft stand receives light from two or more directions to
minimise shadows.
```

### CAR-AGA-PART-VFI|CS VPT-DSN.C.340 · PDF p. 293

```text
The arrangement and aiming of floodlights should be such that a VCA stand receives  light from
two or more directions to minimise shadows.
```

## 4. Repeated in Part-ADR and Part-ACM: Aerodrome works safety

Case: `case:requirements:CAR-AGA-PART-ACM|ACM.OPS.CERT.G.005+CAR-AGA-PART-ADR|ADR.OPS.B.070`

Lane: requirements

Tool action: `cross_reference`

Proposed home: `CAR-AGA-PART-ADR|ADR.OPS.B.070`

Tool reason: Part-ACM ACM.OPS.CERT.G.005(3) repeats the requirement of Part-ADR ADR.OPS.B.070(c) (both titled 'Aerodrome works safety'); keep it in Part-ADR ADR.OPS.B.070(c) and refer to it instead of repeating it.

### CAR-AGA-PART-ADR|ADR.OPS.B.070 · PDF p. 346

```text
(c) airfield work permit system is established and implemented involving all relevant stake holders.
```

### CAR-AGA-PART-ACM|ACM.OPS.CERT.G.005 · PDF p. 616

```text
(3) airfield work permit system is established and implemented involving all relevant stake
holders.
```

## 5. 'Primary runway(s)' is defined in Part-ADR and CAR-DEF

Case: `case:definitions:primaryrunway`

Lane: definitions

Tool action: `cross_reference`

Proposed home: `CAR-DEF|Primary runway(s)`

Tool reason: Part-ADR ADR.DEF.A.005 repeats CAR-DEF 'Primary runway(s)' word for word; keep one definition in CAR-DEF and refer to it instead of repeating it.

### CAR-DEF|Primary runway(s) · PDF p. 80

```text
Runway(s) used in preference to others whenever conditions permit.
```

### CAR-AGA-PART-ADR|ADR.DEF.A.005 · PDF p. 17

```text
‘Primary runway(s)’
Runway(s) used in preference to others whenever conditions permit.
```

## 6. 'Aeroplane Reference Field Length' is defined in Part-ADR and CAR-DEF

Case: `case:definitions:aeroplanereferencefieldlength`

Lane: definitions

Tool action: `cross_reference`

Proposed home: `CAR-DEF|Aeroplane reference field length`

Tool reason: Part-ADR ADR.DEF.A.005 gives the same meaning as CAR-DEF 'Aeroplane reference field length'; keep one definition in CAR-DEF and refer to it instead of repeating it.

### CAR-DEF|Aeroplane reference field length · PDF p. 11

```text
The minimum field length required for take-off at maximum certificated take-off mass, sea level, standard atmospheric conditions, still air and zero runway slope, as shown in the appropriate aeroplane flight manual prescribed by the certificating authority or equivalent data from the aeroplane manufacturer. Field length means balanced field length for aeroplanes, if applicable, or take- off distance in other cases.
```

### CAR-AGA-PART-ADR|ADR.DEF.A.005 · PDF p. 17

```text
‘Aeroplane Reference Field Length’
The minimum field length required for take-off at maximum certificated take-off mass, sea level, standard
atmospheric conditions, still air and zero runway slope, as shown in the appropriate aeroplane flight
manual prescribed by the certificating authority  or equivalent data from the aeroplane manufacturer.
```

## 7. 'Landing Direction Indicator' is defined in Part-ADR and CAR-DEF

Case: `case:definitions:landingdirectionindicator`

Lane: definitions

Tool action: `cross_reference`

Proposed home: `CAR-DEF|Landing Direction Indicator (LDI)`

Tool reason: Part-ADR ADR.DEF.A.005 repeats CAR-DEF 'Landing Direction Indicator (LDI)' word for word; keep one definition in CAR-DEF and refer to it instead of repeating it.

### CAR-DEF|Landing Direction Indicator (LDI) · PDF p. 62

```text
A device to indicate visually the direction currently designated for landing and for take-off.
```

### CAR-AGA-PART-ADR|ADR.DEF.A.005 · PDF p. 17

```text
‘Landing Direction Indicator’
A device to indicate visually the direction currently designated for landing and for take-off.
```

## 8. Repeated in Part-ACM and Part-TRG: Emergency planning

Case: `case:requirements:CAR-AGA-PART-ACM|AMC1 ACM.OPS.CERT.D.010(b)+CAR-AGA-PART-TRG|AMC3 TRG.OR.D.005`

Lane: requirements

Tool action: `cross_reference`

Proposed home: `CAR-AGA-PART-ACM|AMC1 ACM.OPS.CERT.D.010(b)`

Tool reason: Part-TRG AMC3 TRG.OR.D.005(4) repeats the requirement of Part-ACM AMC1 ACM.OPS.CERT.D.010(b); keep it in Part-ACM AMC1 ACM.OPS.CERT.D.010(b) and refer to it instead of repeating it.

### CAR-AGA-PART-ACM|AMC1 ACM.OPS.CERT.D.010(b) · PDF p. 319

```text
(4) an approval process by the Accountable Manager or a delegated executive;
```

### CAR-AGA-PART-TRG|AMC3 TRG.OR.D.005 · PDF p. 49

```text
(4) an approval process by the Accountable Manager or a delegated executive;
```

## 9. Partly repeated in Part-ADR and Part-VFI: Personnel requirements- Landing Area Acceptance

Case: `case:requirements:CAR-AGA-PART-ADR|AMC1 ADR.OR.A.030(c)+CAR-AGA-PART-VFI|AMC1 VFI.OR.A.035(c)`

Lane: requirements

Tool action: `harmonize_wording`

Proposed home: `CAR-AGA-PART-ADR|AMC1 ADR.OR.A.030(c)`

Tool reason: Part-VFI AMC1 VFI.OR.A.035(c) and Part-ADR AMC1 ADR.OR.A.030(c) share part of a requirement; align the shared wording and keep any difference in scope, or record why they differ.

### CAR-AGA-PART-ADR|AMC1 ADR.OR.A.030(c) · PDF p. 56

```text
(a) The GCAA’s acceptance of operations Post Holders is based on the applicable assessment criteria
for operations holder as established in AMC7.ADR.OR.A.025(c) - Personnel requirements, and the
applicant’s demonstration of knowledge of the applicable regulations and an understanding of the
proposed position.
```

### CAR-AGA-PART-VFI|AMC1 VFI.OR.A.035(c) · PDF p. 24

```text
(a) The GCAA’s acceptance of nominated Post Holders is based on the applicable assessment criteria as established in AMC7 VFI.OR.A.035(b)(c)
Personnel requirements, and the applicant’s demonstration of knowledge of the applicable regulations and an understanding of the proposed
position.
```

## 10. Repeated in Part-ADR and Part-VFI: Application for an Aerodrome Certificate

Case: `case:requirements:CAR-AGA-PART-ADR|AMC1 ADR.OR.C.010(e)(g)+CAR-AGA-PART-VFI|AMC1 VFI.OR.C2.010(f)(g)`

Lane: requirements

Tool action: `cross_reference`

Proposed home: `CAR-AGA-PART-ADR|AMC1 ADR.OR.C.010(e)(g)`

Tool reason: Part-VFI AMC1 VFI.OR.C2.010(f)(g) repeats the requirement of Part-ADR AMC1 ADR.OR.C.010(e)(g); keep it in Part-ADR AMC1 ADR.OR.C.010(e)(g) and refer to it instead of repeating it.

### CAR-AGA-PART-ADR|AMC1 ADR.OR.C.010(e)(g) · PDF p. 91

```text
(a) The manuals mentioned below and their amendments should be submitted to the GCAA in
electronic format that allows the GCAA to review, store, and reproduce it.
```

### CAR-AGA-PART-VFI|AMC1 VFI.OR.C2.010(f)(g) · PDF p. 46

```text
(a) The manual mentioned below and their amendments should be submitted to the GCAA in electronic format that allows the GCAA to review,
store, and reproduce it.
```

## 11. Repeated in Part-ADR and Part-TRG

Case: `case:requirements:CAR-AGA-PART-ADR|AMC1 ADR.OPS.B.024(c)+CAR-AGA-PART-TRG|ADR.OPS.B.024(c)`

Lane: requirements

Tool action: `cross_reference`

Proposed home: `CAR-AGA-PART-ADR|AMC1 ADR.OPS.B.024(c)`

Tool reason: Part-TRG ADR.OPS.B.024(c) repeats the requirement of Part-ADR AMC1 ADR.OPS.B.024(c); keep it in Part-ADR AMC1 ADR.OPS.B.024(c) and refer to it instead of repeating it.

### CAR-AGA-PART-ADR|AMC1 ADR.OPS.B.024(c) · PDF p. 278

```text
(1) local instructions regarding the use of portable radios and hand-held microphones while
driving a vehicle;
```

### CAR-AGA-PART-TRG|ADR.OPS.B.024(c) · PDF p. 23

```text
(1) local instructions regarding the use of portable radios and hand-held microphones while
driving a vehicle;
```

## 12. Repeated in Part-ACM and Part-TRG: Provision of services and/or activities

Case: `case:requirements:CAR-AGA-PART-ACM|GM ACM.OPS.CERT.A.005(a)+CAR-AGA-PART-ACM|GM ACM.OPS.LAA.A.005(a)+CAR-AGA-PART-TRG|GM1 TRG.OR.A.005`

Lane: requirements

Tool action: `cross_reference`

Proposed home: `CAR-AGA-PART-ACM|GM ACM.OPS.LAA.A.005(a)`

Tool reason: Part-ACM GM ACM.OPS.CERT.A.005(a) and Part-TRG GM1 TRG.OR.A.005 repeat the requirement of Part-ACM GM ACM.OPS.LAA.A.005(a); keep it in Part-ACM GM ACM.OPS.LAA.A.005(a) and refer to it instead of repeating it.

### CAR-AGA-PART-ACM|GM ACM.OPS.LAA.A.005(a) · PDF p. 619

```text
However, the
aerodrome operator, being responsible for the operation of the aerodrome should have
arrangements and interfaces with the third party to ensure that these services and/or
activities are provided according to the legal requirements.
```

### CAR-AGA-PART-ACM|GM ACM.OPS.CERT.A.005(a) · PDF p. 20

```text
However, the
aerodrome operator, being responsible for the operation of the aerodrome should have
arrangements and interfaces with the third party to ensure that these services and/or
activities are provided according to the legal requirements.
```

### CAR-AGA-PART-TRG|GM1 TRG.OR.A.005 · PDF p. 5

```text
However, the
operator, being responsible for the operation of the aerodrome should have arrangements
and interfaces with the third party to ensure that these services and/or activities are provided
according to the legal requirements.
```

## 13. Wind direction indicator: 'shall' in Part-ADR, 'should' in Part-VFI

Case: `case:obligations:CAR-AGA-PART-ADR|CS ADR-DSN.K.490+CAR-AGA-PART-VFI|CS VPT-DSN.C.195`

Lane: obligations

Tool action: `harmonize_wording`

Proposed home: `CAR-AGA-PART-ADR|CS ADR-DSN.K.490`

Tool reason: Part-ADR CS ADR-DSN.K.490(ii) states the requirement with 'shall'; Part-VFI CS VPT-DSN.C.195 states the same requirement with 'should'. The expert decides which obligation is intended.

### CAR-AGA-PART-ADR|CS ADR-DSN.K.490 · PDF p. 578

```text
(ii) where a combination of two colours is required to give adequate conspicuity
against changing backgrounds, they should preferably be orange and white, red
and white, or black and white, and shall be arranged in five alternate bands, the first
and last bands being the darker colour.
```

### CAR-AGA-PART-VFI|CS VPT-DSN.C.195 · PDF p. 243

```text
Where a combination of two colours is required to give adequate conspicuity against changing backgrounds, they shoul d
preferably be orange and white, red and white, or black and white, and should be arranged in five alternate bands the first and last band
being the darker colour.
```

## 14. Unserviceable areas: 'shall' in Part-ADR, 'should' in Part-VFI

Case: `case:obligations:CAR-AGA-PART-ADR|CS ADR-DSN.R.870+CAR-AGA-PART-VFI|CS HPT-DSN.D.250`

Lane: obligations

Tool action: `harmonize_wording`

Proposed home: `CAR-AGA-PART-ADR|CS ADR-DSN.R.870`

Tool reason: Part-ADR CS ADR-DSN.R.870 states the requirement with 'shall'; Part-VFI CS HPT-DSN.D.250 states the same requirement with 'should'. The expert decides which obligation is intended.

### CAR-AGA-PART-ADR|CS ADR-DSN.R.870 · PDF p. 781

```text
The light shall have intensity
sufficient to ensure conspicuity considering the intensity of the adjacent lights and the
general level of illumination against which it would normally be viewed.
```

### CAR-AGA-PART-VFI|CS HPT-DSN.D.250 · PDF p. 169

```text
The light should have an intensity sufficient to ensure conspi cuity considering the
intensity of the adjacent lights and the general level of illumination against which it would normally be viewed.
```

## 15. Aerodrome reference point: 'shall' in Part-ADR, 'should' in Part-VFI

Case: `case:obligations:CAR-AGA-PART-ADR|ADR.OPS.A.006+CAR-AGA-PART-VFI|AMC2 VFI.OPS.A.010`

Lane: obligations

Tool action: `harmonize_wording`

Proposed home: `CAR-AGA-PART-ADR|ADR.OPS.A.006`

Tool reason: Part-ADR ADR.OPS.A.006(c) states the requirement with 'shall'; Part-VFI AMC2 VFI.OPS.A.010(c) states the same requirement with 'should'. The expert decides which obligation is intended.

### CAR-AGA-PART-ADR|ADR.OPS.A.006 · PDF p. 210

```text
(c) The aerodrome reference point shall be measured and reported to the aeronautical information
services in degrees, minutes, and seconds.
```

### CAR-AGA-PART-VFI|AMC2 VFI.OPS.A.010 · PDF p. 86

```text
(c) The position of the heliport/ vertiport reference point should be measured and reported to the aeronautical information services authority in
degrees, minutes and seconds.
```

## 16. CAR-BR Art. 11 cites 'CAR PART IX' (+2 more)

Case: `case:references:CAR-BR|11`

Lane: references

Tool action: `correct_reference`

Proposed home: `CAR-BR|11`

Tool reason: CAR-BR Art. 11 refers to 'CAR PART IX', which is now published as CAR-ADR, CAR-AGA-PART-ADR, CAR-AGA-PART-ACM, CAR-AGA-PART-TRG and CAR-AGA-PART-VFI; and to 'CAR Part IV', an old Part number that no longer identifies one document; and to 'CAR PART VIII', an old Part number that no longer identifies one document; the expert confirms which current document is meant and updates the reference.

### CAR-BR|11 · PDF p. 12

```text
CAR PART VIII and CAR PART IX.
```

### CAR-BR|11 · PDF p. 12

```text
comply with the essential  requirements set out in Annex II and, if applicable, Annex IV, CAR Part IV,
```

## 17. Part-ACM ACM.DEF.A.001 cites 'CAR-ADR-PART-ACM'

Case: `case:references:CAR-AGA-PART-ACM|ACM.DEF.A.001`

Lane: references

Tool action: `correct_reference`

Proposed home: `CAR-AGA-PART-ACM|ACM.DEF.A.001`

Tool reason: Part-ACM ACM.DEF.A.001 refers to 'CAR-ADR-PART-ACM', which is not a published name (the loaded document is CAR-AGA-PART-ACM); the expert confirms which current document is meant and updates the reference.

### CAR-AGA-PART-ACM|ACM.DEF.A.001 · PDF p. 10

```text
(1) The regulation specific to the discipline (CAR-ADR PART ACM);
```

## 18. CAR-DEF 'Serious incident, INCID' cites 'CAR Part VI'

Case: `case:references:CAR-DEF|Serious incident, INCID`

Lane: references

Tool action: `correct_reference`

Proposed home: `CAR-DEF|Serious incident, INCID`

Tool reason: CAR-DEF 'Serious incident, INCID' refers to 'CAR Part VI', an old Part number that no longer identifies one document; the expert confirms which current document is meant and updates the reference.

### CAR-DEF|Serious incident, INCID · PDF p. 93

```text
NOTE: Examples of serious incidents can be found in Appendix A to this CAR Part VI, Chapter 3.
```

## 19. Part-ADR AMC1 ADR.OPS.B.075(d) cites CAR-ASP-PART-ASSP (not loaded)

Case: `case:other:CAR-AGA-PART-ADR|AMC1 ADR.OPS.B.075(d)`

Lane: other

Tool action: `keep_with_justification`

Proposed home: `CAR-AGA-PART-ADR|AMC1 ADR.OPS.B.075(d)`

Tool reason: Part-ADR AMC1 ADR.OPS.B.075(d) refers to CAR-ASP-PART-ASSP, which is not in the loaded set; RegLens cannot check it. Keep it unless the expert knows the name is outdated.

### CAR-AGA-PART-ADR|AMC1 ADR.OPS.B.075(d) · PDF p. 357

```text
in CAR ASP PART ASSP.
```

## 20. Part-ADR ADR.OPS.C.005 cites CAR-ANS-PART-CNS (not loaded)

Case: `case:other:CAR-AGA-PART-ADR|ADR.OPS.C.005`

Lane: other

Tool action: `keep_with_justification`

Proposed home: `CAR-AGA-PART-ADR|ADR.OPS.C.005`

Tool reason: Part-ADR ADR.OPS.C.005 refers to CAR-ANS-PART-CNS, which is not in the loaded set; RegLens cannot check it. Keep it unless the expert knows the name is outdated.

### CAR-AGA-PART-ADR|ADR.OPS.C.005 · PDF p. 377

```text
accordance with the requirements of the CAR ANS PART CNS.
```
