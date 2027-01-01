"""
Build data/indian_brands.json.gz from BrandMaster.txt of the Common Drug Codes for India (C-DAC, CC BY 4.0).
Source used: github.com/ohcnetwork/cdci, commit c6c800b9f00e3371a1fcac2f918551c7a8a7f383, data/source/BrandMaster.txt

    python scripts/build_indian_brands.py <folder that holds BrandMaster.txt>
"""
import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from drug_module.indian_brands import BRANDS_FILE, words  # noqa: E402

# "Glycomet-GP PR (glimepiride and metformin hydrochloride) 1 mg + 850 mg ..."
ROW = re.compile(r"(.+?) \(((?:[^()]|\([^()]*\))+)\) .*")

# The form is written after the last bracket. First match wins; None: swallowed, injected or inhaled.
PLACES = [(r"oral|inject|infus|inhal|tablet|capsule|rectal|vaginal|transdermal", None), (r"nasal", "nose"), (r"\beye", "eye"), (r"\bear\b", "ear"),
          (r"cutaneous|shampoo", "skin"), (r"oromucosal|dental|mouthwash", "mouth")]


# Hindi, Marathi and Gujarati words typed in English letters in health questions. Extend it when one is taken for a brand.
ROMANISED = set("""aaj aala aap aata agar ahe ahet aram asar aur aushadh baad baal baar bacha bachcha badan bahut balak band bharosa bimari bina
bukhar chakkar chalu chhati chhe dabav dard dava davai dawa dawai deva dikkat dil din divas doodh dudh dukh garam garbh garmi ghav ghyava ghyavi goli
goliyan gola haath hai hota hoti jada jaruri jevan julab kab kabhi kafi kaise kam kamjori karu kaun khali khana khane khansi khasi khokla khoon khujli
kidney kitna kitni kyu lena leni madad mala manai mujhe nahi nako nasha neend pair pani pehle pet phayda pita rakt raat roj roz saath sakal sakta sakte
sardi shakkar sharir shugar sir sobat subah sujan sugar taap tabiyat tap tav theek thakan thand ulti upay upvas vajan varsh zukam zyada""".split())
ENGLISH = {"splint"}  # everyday words that neither vocabulary below holds


def ordinary_words(first_words: set) -> list:
    """Words of everyday English or of our own sources: not read as a brand inside a question unless written like one."""
    from transformers import AutoTokenizer
    from rag_module.config.rag_config import RAGConfig
    seen = Counter()
    for c in json.loads((BRANDS_FILE.parent / "corpus_real" / "candidate_chunks.json").read_text(encoding="utf-8")):
        seen.update(set(re.findall(r"[a-z]{3,}", c["text"].lower())))
    vocabulary = AutoTokenizer.from_pretrained(RAGConfig().EMBEDDING_MODEL_NAME).vocab
    return sorted(w for w in first_words if w in vocabulary or w in ROMANISED | ENGLISH or seen[w] >= 5)


if __name__ == "__main__":
    brands: dict = {}
    places: dict = {}
    unread = 0
    with open(Path(sys.argv[1]) / "BrandMaster.txt", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            m = ROW.fullmatch(row["Brand Name"].strip())
            if m:
                brand = " ".join(words(m[1]))
                brands.setdefault(brand, set()).add(tuple(sorted(m[2].lower().split(" and "))))
                form = m[0].rsplit(")", 1)[-1].lower()
                places.setdefault(brand, set()).add(next((place for pat, place in PLACES if re.search(pat, form)), None))
            else:
                unread += 1
    body = json.dumps({"source": "Common Drug Codes for India, C-DAC Pune, CC BY 4.0",
                       "local_only": {b: " or ".join(sorted(p)) for b, p in sorted(places.items()) if None not in p},
                       "ordinary": ordinary_words({b.split()[0] for b in brands}),
                       "brands": {b: sorted(mixes) for b, mixes in sorted(brands.items())}}, ensure_ascii=False)
    BRANDS_FILE.write_bytes(gzip.compress(body.encode("utf-8"), mtime=0))
    print(f"{BRANDS_FILE.name}: {len(brands)} brands, {unread} rows not read, {BRANDS_FILE.stat().st_size / 1e6:.2f} MB")
