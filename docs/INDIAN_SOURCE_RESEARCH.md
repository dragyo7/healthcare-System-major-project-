# Indian Medicine Source Research

**Date:** 2026-12-21
**Status: Research only; nothing ingested.** No file from these sources was added to the repository, and no source was added to the knowledge base.

## Why this exists

The CDS answers medicine questions by quoting official label text word for word (DailyMed, MedlinePlus). Medicines on India's NLEM 2022 that have no US label are refused as unknown. This report checks which Indian (and WHO) sources could be quoted the same way, with provenance, and which medicines they would cover.

## Method and evidence rules

- Every URL in the "Opened" lists below was actually fetched on 2026-12-21, as an HTML page or as a PDF whose text was extracted. Licence text is quoted exactly as the page served it.
- PDFs were read into a temporary scratch folder outside the repository, only to test text extraction. None were saved in the repo.
- "UNKNOWN" or "TODO" means not verified. It does not mean absent.
- Coverage below means "the source has a monograph or a dosing section". It does **not** mean the text has been clinically reviewed for quoting.
- Firecrawl credits ran out partway through. The remaining pages were fetched with `curl` and `pdftotext`.

---

## 1. CDSCO (Central Drugs Standard Control Organisation)

**Authority:** India's national drug regulator. Highest authority for what is approved in India.

**What it publishes**

1. **Prescribing Information page.** This is the only place where CDSCO publishes package inserts. It is a table: drug name, company, release date, PDF. The page served **10 entries**, released 2017-Dec-29 to 2019-Aug-30 (for example mycophenolate, nilotinib, enoxaparin, ceritinib, trametinib, topotecan, tacrolimus, nintedanib, ribociclib, ruxolitinib). There was no pagination and no newer entries. **None of the target medicines are on it.**
2. **Approved New Drugs lists.** Year-wise PDFs, 1981 to "2026 to till date". Each row gives drug, strength, a **one- or two-line indication**, and approval date. There is no dosing, no contraindications and no adverse effects. The text layer extracts, but the table columns interleave (checked on the 1991-2000 list and the SND 2022 list).
3. **SND (Subsequent New Drugs) lists, SEC committee minutes, public notices.** Includes PI-change notices, for example safety label updates. These are fragments, not full labels.

**Licence:** the CDSCO Copyright Policy page says:
> "The contents of this website may not be reproduced partially or fully, without due permission from Central Drugs Standard Control Organization, Govt. of India. If referred to as a part of another publication, the source must be appropriately acknowledged. The contents of this website can not be used in any misleading or objectionable context."

**Assessment**
- Content for quoting: **not usable as a label source.** There is no per-drug PI index for marketed generics, and approval lists give only short indication lines.
- Possible use: **approval provenance only**, for example "approved in India on <date> for <indication>". Even that needs CDSCO permission under the policy above.
- Extraction: text PDFs with poor table structure.
- Update cadence: approval lists are updated through the year. The PI page has not changed since 2019.
- TODO: approval year and row for teneligliptin, vildagliptin, aceclofenac, nimesulide and etizolam (not checked).

**Opened:**
- https://cdsco.gov.in/opencms/opencms/en/Notifications/Prescribing-Information/
- https://cdsco.gov.in/opencms/opencms/en/Approval_new/Approved-New-Drugs/
- https://cdsco.gov.in/opencms/opencms/en/Copyright-Policy/
- https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadApprovalNewDrugs/1991_2000new.pdf
- https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadApprovalMarketingFDC/snd2022.pdf

---

## 2. National Formulary of India (NFI), Indian Pharmacopoeia Commission

**Authority:** published by IPC on behalf of MoHFW. IPC's public notice for NFI 2026 calls it "one of the necessary books as per Schedule N of The Drugs and Cosmetics Act, 1940". It also says NFI "is a guidance document and is neither legally binding nor a substitute for applicable statutory provisions". PIB (2021) said that for NFI 2021, "Only indications approved by the Indian drug regulator (CDSCO) ... are included".

**Editions**

| Edition | Status | Public access found |
|---|---|---|
| 7th, NFI 2026 | Launched 21 Sep 2026 (PIB). 34 chapters, 20 appendices, 653 drugs incl. 42 FDCs and 30 immunologicals. "Also ... available digitally through NFI Online." | IPC shop lists it at Rs 800. Contents PDF only (3 pages, no monograph list). NFI Online access model: **UNKNOWN/TODO** (the IPC site menu shows "Order NFI Online", which suggests it is paid) |
| 6th, NFI 2021 | Launched 28 Oct 2021 (PIB). 591 monographs | IPC shop Rs 330. `NFI_2021_Content.pdf` returned 404 |
| 6th, **draft** 2019-20 | Draft posted on ipc.gov.in | **Full 1,001-page PDF publicly downloadable**; text extracts cleanly |
| 5th, NFI 2016 | Superseded | Front matter (60 pages, incl. full monograph index) on ipc.gov.in |
| 4th, NFI 2011 | Superseded | Full PDF hosted by NHSRC (qps.nhsrcindia.org); not opened |

**Monograph structure** (checked in the 6th-edition draft, domperidone and metoclopramide): name, NLEM marker (asterisks), Schedule (H/H1/X/C), **Indications; Dosage forms; Dose** (adult and child, by route); **Contraindications; Precautions; Adverse effects**; cross-references to appendices (interactions, pregnancy, lactation, renal and hepatic impairment). The appendices include drug-drug, drug-food, drug-alcohol interactions and special populations. This is the closest Indian equivalent to a label, and it maps well onto the current section-quoting design.

**Licence:** every NFI edition opened carries:
> "All rights reserved. No part of this publication may be reproduced, stored in a retrieval system/ transmitted in any form by any means such as electronic, mechanical including photocopying, recording or otherwise without the prior written permission of the Indian Pharmacopoeia Commission."

(NFI 2016 adds "© 2016, Indian Pharmacopoeia Commission". The site footer says "Copyright © 2017 Indian Pharmacopoeia Commission, All Rights Reserved".) The IPC Copyright Policy page (https://www.ipc.gov.in/copyright-policy.html) returned an empty body and HTTP 500, so the site-level terms are **UNKNOWN**.

**Assessment**
- Authority: high (government formulary, CDSCO-approved indications).
- Licence: **blocks ingestion without written IPC permission.** Storing the text in a retrieval index is "stored in a retrieval system".
- Content quality: good structure. The **draft has defects**, so do not quote it: unfilled cross-references ("Refer Page No. -----"), some wrong appendix references, run-on adverse-effect lists, and an unfinished preface ("----- total drug monographs"). Quote only a final edition (2021 or 2026).
- Extraction: the draft PDF has a clean text layer with consistent bold section labels ("**Indications;**", "**Dose;**"), so parsing is feasible. The NFI 2026 contents PDF has broken font encoding: some lines come out as shifted glyphs, for example "$FNQRZOHGJHPHQWV" for "Acknowledgements". The final 2026 PDF may need OCR or a glyph remap (TODO: test on the real book or e-version).
- Update cadence: about every 5 years (2011, 2016, 2021, 2026), with amendments.

**Opened:**
- https://www.ipc.gov.in/images/Draft_Version_NFI_6th_edition.pdf (all 1,001 pages extracted)
- https://www.ipc.gov.in/images/news/NFI-0414979118.pdf (NFI 2016, 60 pages)
- https://ipc.gov.in/images/Biologics/NFI-2026-Contents.pdf
- https://www.ipc.gov.in/images/Public-Notice-for-NFI-2026_0001.pdf
- https://www.ipc.gov.in/news-highlights/1523-public-notice-for-nfi-2026.html
- https://ipc.gov.in/shop/index.php?route=product/category&path=60
- https://www.ipc.gov.in/copyright-policy.html (empty, HTTP 500)
- https://www.pib.gov.in/PressReleasePage.aspx?PRID=1767300 (NFI 2021 launch)
- https://www.pib.gov.in/PressReleasePage.aspx?PRID=2312930&reg=6&lang=1 (NFI 2026 launch)

---

## 3. Indian Pharmacopoeia (IP)

**Relevance:** low for clinical quoting. IPC describes the IP as "authoritative and officially accepted standards for quality of drugs" (mission text in the NFI front matter). IP monographs are about identity, assay, impurities and storage, not indications or dosing. The one use would be IP drug names and synonyms for **alias resolution** (for example "Thiopental (Thiopentone)", "Ispaghula (Isabgol)"), and the NFI already carries those names.

**Licence:** not opened. The IP is a priced IPC publication. Its licence terms are **UNKNOWN/TODO**; assume the same "All rights reserved" as the NFI until checked.

**Recommendation:** do not pursue for the knowledge base.

---

## 4. Official government clinical guidelines

### 4a. ICMR Standard Treatment Workflows (STWs)
- **Authority:** ICMR with the Department of Health Research, for primary to tertiary care.
- **Format:** per-condition PDFs (and volume PDFs, Vol 1-4) on icmr.gov.in; stw.icmr.org.in is a JavaScript app (1.2 KB shell, no server-rendered content). Each STW is a **one- or two-page flowchart** with multi-column text. The text layer extracts (Type 2 diabetes STW: 8.4 KB of text; paediatric diarrhoea STW: 18 KB), but columns interleave, so a quote would need manual or column-aware segmentation.
- **Medicine text:** disease workflows with some drug names and doses (for example ORS volumes "75ml/kg over 4 hour", zinc for 14 days; metformin escalation by HbA1c). These are **not drug monographs**: no contraindications or adverse-effect sections.
- **Licence:** the ICMR Copyright Policy (https://www.icmr.gov.in/copyright-policy) says:
  > "Material featured on this Website may be reproduced free of charge. However, the material has to be reproduced accurately and not to be used in a derogatory manner or in a misleading context. Wherever the material is being published or issued to others, the source must be prominently acknowledged. However, the permission to reproduce this material shall not extend to any material which is identified as being copyright of a third party."

  This is the **most permissive Indian licence found**: free reproduction, with accuracy and attribution required.
- **Cadence:** Volumes I-IV, 2019-2022 onwards; per-PDF upload timestamps in 2024. Update cadence: UNKNOWN.
- **Opened:** https://www.icmr.gov.in/standard-treatment-workflows-stws, https://stw.icmr.org.in/, https://www.icmr.gov.in/copyright-policy, https://www.icmr.gov.in/icmrobject/uploads/STWs/1726567245_diabetes_mellitus_type_2.pdf, https://www.icmr.gov.in/icmrobject/uploads/STWs/1725952338_paediatrics_diarrhea.pdf

### 4b. NCVBDC (formerly NVBDCP): National Drug Policy on Malaria 2013 and "Diagnosis and Treatment of Malaria 2013"
- **Content:** artesunate dosing in prose and tables. For example: "Artesunate 4 mg/kg body weight daily for 3 days" (ACT-SP), and for severe malaria "Artesunate: 2.4 mg/kg i.v. or i.m.". Also covers artemether-lumefantrine (north-east states) and primaquine.
- **Format:** text PDFs that extract cleanly (26.8 KB and 38.4 KB of text).
- **Currency risk:** both are dated 2013. NCVBDC's Nov 2025 procurement letter still names ACT-SP, ACT-AL and injection artesunate. A newer national treatment guideline was **not found (TODO)**.
- **Licence:** the NCVBDC Copyright policy says:
  > "The contents on this website may not be reproduced partially or fully, without duly & prominently acknowledging the source. The contents of this website cannot be used in any misleading or objectionable context or derogatory manner. However the permission to reproduce the material available on the Ministry of Health & Family Welfare website shall not extend to any material which is identified as being copyright of a third party."

  Read plainly, reproduction is allowed **with prominent acknowledgement**.
- **Opened:** https://ncvbdc.mohfw.gov.in/WriteReadData/l892s/National-Drug-Policy-2013.pdf, https://clinicalestablishments.mohfw.gov.in/sites/default/files/standard-treatment-guidelines/892.pdf, https://ncvbdc.mohfw.gov.in/index4.php?lang=1&level=0&linkid=537&lid=3827
- DEC (lymphatic filariasis MDA guidelines, also NCVBDC): **not opened (TODO)**.

### 4c. NCDC: National Guidelines on Rabies Prophylaxis (National Rabies Control Programme, 2015)
- **Content:** wound categories, anti-rabies vaccine (IM and intradermal regimens), RIG dosing: "The dose of ERIG is 40 IU per kg body weight ... The dose of the HRIG is 20 IU per kg body weight".
- **Format:** text PDF, 76 KB of text, extracts cleanly (two-column layout in places).
- **Currency risk:** dated **2015**. WHO revised its rabies recommendations in 2018, and minutes of an Indian expert meeting in January 2019 reviewed the national guideline against them. A newer national edition was **not confirmed (TODO; check rabiesfreeindia.mohfw.gov.in, whose PDF download failed)**. Do not ingest the 2015 text until the current edition is confirmed.
- **Licence:** the NCDC Copyright Policy text is identical to the NCVBDC text quoted above (reproduction with prominent acknowledgement).
- **Opened:** https://clinicalestablishments.mohfw.gov.in/sites/default/files/standard-treatment-guidelines/238.pdf, https://ncdc.mohfw.gov.in/includes/Footer/Copyright_Policy.php

### 4d. MoHFW/NCDC: Standard Treatment Guidelines for Management of Snake Bite (2017)
- **Content:** ASV dosing, for example "ASV 10 vials stat as infusion over 30 minutes followed by 2nd dose of 10 vials after 1 hour if no improvement", low-dose regimens, ASV in pregnancy and children, atropine-neostigmine.
- **Format:** text PDF, 170 KB of text, extracts cleanly.
- **Licence:** the NCDC policy quoted above.
- **Opened:** https://ncdc.mohfw.gov.in/uploads/pdf/Standard-Treatment-Guidelines-for-Management-of-Snake-Bite.pdf

### 4e. Clinical Establishments Act STG portal (clinicalestablishments.mohfw.gov.in)
- MoHFW hosts many programme STGs here (malaria and rabies above came from it). The licence is **more restrictive** than the NCDC and ICMR policies:
  > "Material featured on this Portal may be reproduced free of charge after taking proper permission by sending a mail to us."
- Prefer the issuing programme's own site (NCDC, NCVBDC) for the same document where possible. **TODO:** confirm the same PDF is hosted there.

### 4f. NTEP (TB) and IDSP
- **Not opened (TODO).** No TB drug is in the target list. IDSP is surveillance, not treatment.

---

## 5. Other candidates

### WHO Model Formulary 2008 and WHO EML
- **WHO Model Formulary 2008:** WHO lists it under "CC BY-NC-SA 3.0 IGO" and dates it 12 May 2010, 634 pages (who.int publication page, opened). It has real monographs (indications, contraindications, precautions, dose, adverse effects) and covers many older essentials (ORS, glucose, Ringer lactate, povidone iodine, chlorhexidine, oxygen, nitrous oxide, thiopental, DEC, carbimazole, artesunate, antivenom, immunoglobulins, vaccines).
  - Caveats: it is **16+ years old**, not India-specific, and NonCommercial-ShareAlike. NonCommercial is fine for an academic, non-commercial project. ShareAlike means any adapted knowledge-base file derived from it must carry the same licence.
  - A newer general edition: **not found (TODO)**. There is also a WHO Model Formulary for Children 2010.
- **WHO EML 2025 (24th list):** this is a **list only** (medicine, form, strength), not quotable clinical text. Its licence was reported as CC BY-NC-SA 3.0 IGO by search results; the licence text itself was **not opened (TODO)**.
- **Opened:** https://www.who.int/publications/i/item/9789241547659

### Jan Aushadhi (PMBJP)
- Official material is a **product and price list** (drug code, generic name, pack), for example a PIB-hosted annexure starting "Aceclofenac 100mg and Paracetamol 325mg Tablets". There is **no clinical text** and no package-insert index. janaushadhi.gov.in returned a 4 KB JavaScript shell.
- Possible use: alias and strength vocabulary for Indian generic names, not answers.
- Not opened beyond search results; licence **UNKNOWN**.

---

## 6. Source comparison

| Source | Authority | Licence for verbatim storage and quoting | Clinical content | Extraction | Cadence |
|---|---|---|---|---|---|
| CDSCO PI page | Regulator | Permission required | 10 PIs (2017-19), none relevant | Text PDF | Dormant since 2019 |
| CDSCO approval lists | Regulator | Permission required | 1-line indication + date | Text PDF, messy tables | Yearly |
| NFI 2021/2026 | Govt formulary (IPC) | **All rights reserved; written IPC permission required** | Full monographs, Indian indications | Draft text clean; 2026 font-encoding risk | ~5 years |
| NFI 6th draft | Same | Same, and it is a draft | Has defects; do not quote | Clean | n/a |
| ICMR STWs | ICMR / DHR | **Free reproduction, accurate, attributed** | Disease workflows, some doses | Text PDF, interleaved columns | Irregular |
| NCVBDC malaria (2013) | National programme | Reproduce with prominent acknowledgement | Artesunate/ACT dosing | Clean text | Old (2013) |
| NCDC rabies (2015) | National programme | Same | Vaccine + RIG dosing | Clean text | Possibly superseded |
| NCDC snakebite STG (2017) | MoHFW/NCDC | Same | ASV dosing | Clean text | 2017 |
| WHO Model Formulary 2008 | WHO | CC BY-NC-SA 3.0 IGO | Full monographs | Text PDF (not tested) | Stale |
| Jan Aushadhi list | Dept of Pharmaceuticals | UNKNOWN | None (names, prices) | PDF annexure | Periodic |

---

## 7. Coverage of the missing medicines

"NFI" = monograph heading found in the 6th-edition draft, or listed in the NFI 2016 index. Confidence: High = monograph or dosing section seen in an opened document; Med = listed in an index but section not read; Low = expected but not verified.

| Medicine | Best source with licence that allows quoting | NFI monograph (licence blocked) | Confidence | Notes |
|---|---|---|---|---|
| Domperidone | none | Yes (draft, read) | High (NFI) | No free-licence Indian monograph found |
| Carbimazole | WHO MF 2008 (TODO check) | Yes | High (NFI) | ICMR STW list showed hypothyroidism; hyperthyroidism STW not seen (TODO) |
| Teneligliptin | **none** | **Not in 2016 index or 6th draft** | High that it is absent | NFI 2026 unknown (TODO). Only CDSCO approval line. **Uncoverable today** |
| Artesunate (+ combinations) | **NCVBDC 2013** | Yes (AS-SP, AS+mefloquine, artemether-lumefantrine) | High | Check for a newer malaria guideline before ingesting |
| Diethylcarbamazine | NCVBDC filariasis MDA (TODO), WHO MF | Yes | High (NFI); Low (free) | |
| Flunarizine | none | Yes | High (NFI) | Not in WHO MF (it is not a WHO essential medicine) |
| Thiopentone | WHO MF (Low) | Yes ("Thiopental (Thiopentone)") | High (NFI) | Anaesthesia; hospital use |
| Ispaghula | none | Yes ("Ispaghula (Isabgol)") | High (NFI) | |
| ORS | **ICMR STW diarrhoea** (dosing), WHO MF | Yes | High | STW gives volumes, not a monograph |
| Glucose / dextrose injection | WHO MF (Low) | Yes ("Glucose", "Glucose + Sodium Chloride") | High (NFI) | |
| Ringer lactate | WHO MF (Low) | Yes | High (NFI) | |
| Antisnake venom | **NCDC snakebite STG 2017** | Yes ("Polyvalent antisnake venom") | High | |
| Anti-rabies vaccine | **NCDC rabies 2015** (currency TODO) | Yes | High (content); currency Med | |
| Rabies immunoglobulin | **NCDC rabies 2015** | Yes | High (content) | ERIG 40 IU/kg, HRIG 20 IU/kg (2015 text) |
| Tetanus immunoglobulin | WHO MF (Low) | Yes ("Antitetanus Immunoglobulin (Human)") | High (NFI) | |
| Anti-D immunoglobulin | WHO MF (Low) | Yes | High (NFI) | |
| Other vaccines (UIP) | MoHFW immunisation handbooks (not opened, TODO) | NFI Immunologicals chapter (30 items in 2026) | Med | |
| Povidone iodine | WHO MF (Low) | Yes | High (NFI) | |
| Chlorhexidine | WHO MF (Low) | Yes | High (NFI) | |
| Oxygen | WHO MF (Low) | Yes | High (NFI) | |
| Nitrous oxide | WHO MF (Low) | Yes | High (NFI) | |
| Aceclofenac | none | Yes (draft); not in 2016 index | High (draft) | |
| Nimesulide | none | Yes (draft); not in 2016 index | High (draft) | Has Indian regulatory restrictions (paediatric ban); text must be the current edition |
| Etizolam | **none** | **No** (2016 index, 6th draft) | High that it is absent | **Uncoverable today** |
| Vildagliptin | none | Yes (2016 index and draft) | High (NFI) | |

### Summary
- **Coverable now from sources whose terms allow reproduction with attribution (Indian government):** artesunate and ACTs (NCVBDC), antisnake venom (NCDC), anti-rabies vaccine and RIG (NCDC, after the currency check), ORS dosing (ICMR STW). That is **4-5 medicines**, all as guideline dosing text, not label-style monographs.
- **Coverable only with NFI and written IPC permission:** about 20 of the 25 listed (all except teneligliptin and etizolam; the vaccine group is partial).
- **Possible fallback with a CC licence:** WHO Model Formulary 2008 for about 12 of the older essentials (fluids, antiseptics, gases, thiopental, DEC, carbimazole, immunoglobulins). It is outdated and not India-specific.
- **Uncoverable from any authoritative source found:** **teneligliptin, etizolam.** Flunarizine, ispaghula, domperidone, aceclofenac, nimesulide and vildagliptin have **no free-licence source**, only the NFI.

---

## 8. Recommendation

1. **First source to ingest (after owner approval): NCDC Standard Treatment Guidelines for Management of Snake Bite (2017)**, followed by the NCVBDC malaria treatment guideline.
   - Both are official national programme documents with clean text layers.
   - Both carry a copyright policy that allows reproduction "duly & prominently acknowledging the source".
   - Both fill high-stakes emergency gaps (ASV, severe-malaria artesunate).
   - Keep them as **guideline evidence**, labelled with document title, issuer, year and page. They must not be presented as a drug label.
   - Rabies follows once the current edition is confirmed.
2. **Biggest gain: ask IPC for written permission to use NFI 2026** (or NFI 2021) text in a non-commercial academic CDS. Email lab.ipc@gov.in, the address given in the NFI 2026 public notice for feedback. With permission, the NFI covers about 20 of the missing medicines in a structure close to the current label sections. Without it, **do not ingest the NFI**, including the publicly posted draft.
3. **Do not use** the CDSCO PI page (nothing relevant), the Indian Pharmacopoeia (quality standards), Jan Aushadhi (no clinical text), or the NFI 6th-edition **draft** (defects, and still all rights reserved).
4. ICMR STWs are useful as **condition-level** guidance (ORS, diabetes escalation). They need column-aware extraction and should be a second-phase source.

## 9. Decisions that need the project owner

1. **NFI licence.** Approve contacting IPC for written permission, or accept that NFI-only medicines stay unanswered.
2. **Attribution-only government licences.** Confirm that "reproduce with prominent acknowledgement" (NCDC, NCVBDC) is acceptable for storing and quoting verbatim. Note that MoHFW's Clinical Establishments portal instead requires "taking proper permission by sending a mail". Use the issuing programme's own copy.
3. **WHO Model Formulary 2008 (CC BY-NC-SA 3.0 IGO).** Accept the NonCommercial-ShareAlike terms and the 2008 age, or skip it.
4. **Guideline text vs label text.** Approve answering from programme guidelines (dosing in a treatment context) for medicines that have no label. The UI and answer should name the source type.
5. **Teneligliptin and etizolam.** Confirm they stay refused until an authoritative source appears.

## 10. Open TODOs
- NFI 2026 monograph list and NFI Online access model and terms.
- IPC site copyright policy (page returned HTTP 500 and an empty body).
- Current national rabies prophylaxis guideline (post-2015) and current malaria treatment guideline (post-2013).
- NCVBDC lymphatic filariasis (DEC) MDA guideline: content and dosing.
- MoHFW immunisation (UIP) handbook for vaccines: content and licence.
- CDSCO approval rows for teneligliptin, vildagliptin, aceclofenac, nimesulide, etizolam.
- WHO EML 2025 licence text (not opened directly).
- Text-extraction test of a final NFI edition (font-encoding risk).
