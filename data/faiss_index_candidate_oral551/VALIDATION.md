# Candidate corpus validation

This staged bundle preserves all 548 records from the active candidate and adds three passages. The DailyMed oral tablet label contributes its Purpose and Uses sections. An FDA consumer overview contributes a definition of acetaminophen. The bundled SPL XML is version 13 and its SHA-256 matches the label records.

- [DailyMed oral tablet label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1622f694-4d63-4c56-8737-fae31f0ecfb7)
- [FDA acetaminophen overview](https://www.fda.gov/drugs/drug-safety-and-availability/questions-and-answers-fda-warns-rare-serious-skin-reactions-pain-relieverfever-reducer-acetaminophen)

The local CDS gateway returned grounded responses for both drug names and the oral-tablet uses question in both doctor and patient modes. It also withheld an answer for the fictional drug Fenoxilip.

**Activation blocked by route mismatch.** The gateway cited the oral tablet label for questions that explicitly asked about injection or intravenous use. Before activating this bundle, verify that route-specific answers use matching evidence and that absent route-specific evidence produces a gap or a clarification. Recheck the four generic alias cases, the two oral-tablet cases, and the fictional-drug case after the gateway change.
