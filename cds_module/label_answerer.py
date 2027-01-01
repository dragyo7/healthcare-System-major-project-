"""
Answers medicine and health-topic questions by quoting the real corpus.

1. Find which medicine or health topic the question names. An unknown name: abstain.
2. A medicine: work out which label sections can answer (dose, contraindications, ...), rank only those passages of
   only that medicine, and quote them word for word. A passage about another medicine can never be used.
3. A medicine described but not named ("Which gout medicine can cause a rash?"): quote the labels of medicines that are
   of that kind and say that (DEC-108).
4. A health topic, or no name at all: hybrid search over every passage, quote the best ones the reranker scores as
   relevant, and abstain when there are none (DEC-106).

No text is generated. Used by CDSOrchestrator for every question (DEC-076).
"""
import difflib
import json
import os
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)
# KNOWLEDGE_DATA_ROOT: the same folder scripts/knowledge_admin.py publishes to (tests use a copy)
_DATA = os.getenv("KNOWLEDGE_DATA_ROOT")
CORPUS = Path(_DATA) / "corpus_real" if _DATA else Path(__file__).resolve().parent.parent / "data" / "corpus_real"
DRUG_LIST = Path(_DATA) / "corpus_drug_names.txt" if _DATA else Path(__file__).resolve().parent.parent / "scripts" / "corpus_drug_names.txt"

FOOD = r"\b(alcohol|drink(ing)?|food|meals?|milk|breakfast|grapefruit|empty stomach|juice)\b"
FOOD_SECTIONS = ["Dosage & Administration", "Drug Interactions", "Patient Counseling Information", "Patient Information",
                 "Warnings & Precautions"]
DOSE = "Dosage & Administration"
DOSE_SECTIONS = [DOSE, "Patient Counseling Information"]
MISSED_DOSE = r"\bmiss(ed|ing|es)?\b.*\bdose|forg[eo]t"
# First match wins for each rule; a question can match several rules.
INTENTS: list[tuple[str, list[str]]] = [
    (MISSED_DOSE, ["Patient Information", "Patient Counseling Information", "Dosage & Administration"]),
    (r"boxed|black box", ["Boxed Warning"]),
    (r"(serious|important|main|biggest) (warning|risk|danger)", ["Boxed Warning", "Warnings & Precautions"]),
    (r"contraindicat|should not (take|use)|who (should|can)(not|n't| not)|\bavoid", ["Contraindications", "Warnings & Precautions"]),
    (r"pregnan|breast ?feed|lactat|trimester|nursing", ["Use in Specific Populations", "Contraindications", "Boxed Warning", "Warnings & Precautions"]),
    (r"overdos|antidote|toxicity", ["Overdosage", "Warnings & Precautions", "Boxed Warning", "Adverse Reactions"]),
    (r"interact|together|given with|taken? with|combin|concurrent|co-?admin", ["Drug Interactions", "Contraindications", "Warnings & Precautions"]),
    (FOOD, FOOD_SECTIONS),
    (r"side effect|adverse|reaction", ["Adverse Reactions", "Patient Information", "Warnings & Precautions"]),
    (r"renal|kidney|hepatic impair|creatinine|egfr|dialysis", ["Dosage & Administration", "Use in Specific Populations", "Contraindications"]),
    (r"\bdos(e|es|age|ing)\b|how (often|much|many|frequently)|once daily|twice daily|when (should|to)\b|be taken|administer|administration timing|monitor",
     DOSE_SECTIONS),
    (r"how does .*work|mechanism|pharmacolog", ["Clinical Pharmacology"]),
    (r"stor(e|age|ed)\b|refrigerat", ["Storage & Handling", "How Supplied & Storage", "Patient Counseling Information"]),
    (r"used (for|to)|\buses?\b|indicat|prescrib|\btreats?\b|approved|^what (is|are) [\w/ -]+\??$", ["Indications & Usage"]),
]
COMMON_REACTIONS = re.compile(r"(most )?common(ly reported)? (adverse reactions|side effects)", re.IGNORECASE)
PERCENT = re.compile(r"\d+(\.\d+)?\s?%")
POSTMARKETING = re.compile(r"post-?\s?marketing", re.IGNORECASE)
GENERAL_SIDE_EFFECT_WORDS = set("what which are is the a an of does do can could will have has cause causes side effect effects "
                                "adverse reaction reactions common commonly most main usual any list known possible its it "
                                "from with taking take i my me be there".split())
# "When should X be taken?" asks how to take it, not how much: the label's administration instructions answer it.
WHEN_TO_TAKE = re.compile(r"when (should|to|do|is)\b|what time|best time|how (should|do|to) (i |you |we )?(take|use|give)", re.IGNORECASE)
ADMINISTRATION = re.compile(r"administration instructions|\b(take|taken|administer\w*|swallow\w*)\b[^.]{0,80}\b(empty stomach|before|"
                            r"after|with (food|a meal|meals|water)|at bedtime|in the morning|same time)", re.IGNORECASE)
SAFETY = ["Boxed Warning", "Contraindications", "Warnings & Precautions", "Adverse Reactions", "Overdosage",
          "Patient Counseling Information", "Drug Interactions"]
TOPIC_INTENTS = [(r"symptom|\bsigns?\b", "Symptoms"), (r"treat|cure|manage|therapy", "Treatment"), (r"diagnos|test", "Diagnosis"),
                 (r"prevent|avoid", "Prevention"), (r"cause|spread|transmi", "Causes"), (r"risk", "Risk Factors"),
                 (r"complication", "Complications")]
# The reranker's score is a logit, so 0 is its own "as likely relevant as not" line. Checked on topic_dev_v1, not on the
# questions the results are reported for.
RELEVANT, HYBRID_QUOTES = 0.0, 3
# "Which gout medicine can cause a rash?": the kind of medicine, then what its label must say
KIND = (r"(?:medicines?|drugs?|tablets?|pills?|capsules?|injections?|drops|inhalers?|patch(?:es)?|creams?|painkillers?|thinners?|"
        r"steroids?|statins?|antibiotics?|anti(?!body|bodies)[a-z]+)")
DESCRIBED = re.compile(rf"(?:which|what) ((?:[\w'-]+ ){{0,5}}?{KIND}(?: {KIND})?) (.+?)\??", re.IGNORECASE)
NOT_A_KIND = re.compile(r"\b(is|are|do|does|did|can|should|of|for|to|with|the)\b|^(medicines?|drugs?|tablets?|pills?|capsules?|injections?|"
                        r"drops|inhalers?|patch(es)?|creams?)$", re.IGNORECASE)
KIND_SECTIONS = {"Indications & Usage": 2, "Description": 1, "Patient Information": 1}  # what a medicine is; passages read from each
USED_FOR = re.compile(r"used (to|for|in|with|along)|treat")
# Reranker score both halves must reach. Chosen on describe_dev_v1, not on the questions the results are reported for.
FITS, SHORTLIST = 4.0, 12
RARE = 10  # a word in fewer passages than this is a name we know almost nothing about
SALT = r" (sodium|potassium|calcium|carbonate|sulfate|acetate|succinate|fumarate|decanoate|propionate|bromide|chloride)$"
# Topic abbreviations and slang that are also everyday words, e.g. ALL = acute lymphocytic leukemia.
ORDINARY_WORDS = {"all", "art", "ad", "ed", "oi", "pad", "sad", "cam", "dip", "pot", "ice", "snow", "blow", "junk", "coke", "hash"}
# Standard (INN) drug-name endings: catches real drugs that other labels mention but the corpus has no label for.
DRUG_LIKE = re.compile(
    r"[a-z]{2}(azole|mycin|cillin|statin|pril|sartan|olol|dipine|floxacin|prazole|gliflozin|gliptin|glutide|"
    r"tinib|ciclib|aban|oxetine|azepam|cycline|profen|parin|triptan|setron|zodone|vudine|navir|tegravir)$")


# "1 to 2 tablets every 4 hours" with no mg means nothing for a tablet of another strength (DEC-113)
TABLETS = re.compile(r"\b(\d+|one|two|three|four) (tablet|caplet|capsule|softgel|gelcap)s?\b", re.IGNORECASE)
MG = re.compile(r"\d\s?(mg|mcg|g)\b", re.IGNORECASE)
SHORT_NAME = re.compile(
    r"\b(?:of|take|taking|what is|is(?= \w+ safe))\s+(?!the\b|this\b)([a-z]{3,5})\b"
    r"|\b(?!the\b|this\b)([a-z]{3,5})\s+(?:\d+\s*(?:mg)?\s+)?(?:k[eia]\s+)?(?:side effects?|dos(?:e|age)|tablets?|uses)\b|^\W*([a-z]{3,5})\W*$")
INJECTION = re.compile(r"\binj|infusion|intravenous|\biv\b", re.IGNORECASE)


def british_to_us(text: str) -> str:
    """Indian prescriptions use British spelling; US labels do not ("ferrous sulphate" -> "ferrous sulfate")."""
    return re.sub(r"sulph", "sulf", text)


def described(question: str) -> Optional[tuple[str, str]]:
    """(kind of medicine, what is said about it) when the question describes a medicine instead of naming it."""
    m = DESCRIBED.fullmatch(question.strip())
    if not m or NOT_A_KIND.search(m.group(1)):
        return None
    # "Water tablet" is the everyday name; labels say diuretic
    return re.sub(r"\bwater (tablet|pill)s?\b", "diuretic", m.group(1), flags=re.IGNORECASE), m.group(2)


def mentions(chunk: dict[str, Any], word: str) -> bool:
    """The passage uses the word, another form of it (dehydrated, dehydration) or another spelling (anaemia, anemia)."""
    words = set(re.findall(r"[a-z]{5,}", chunk["text"].lower()))
    return any(w.startswith(word[:6]) for w in words) or bool(difflib.get_close_matches(word, words, n=1, cutoff=0.88))


class RankingFailed(RuntimeError):
    pass


class LabelAnswerer:
    def __init__(self, chunks: list[dict[str, Any]], reranker, brands: Optional[dict[str, str]] = None,
                 common_words: frozenset = frozenset(), hybrid=None):
        self.hybrid = hybrid  # HybridRetriever over the same passages; None: topics are answered by their own sections only
        # common_words: ordinary English ("grandma"), never mistaken for an unknown medicine
        self.chunks, self.reranker, self.common_words = chunks, reranker, common_words
        self.by_id = {c["chunk_id"]: c for c in chunks}
        self.by_name: dict[str, list[int]] = {}
        self.names: dict[str, tuple[str, str]] = {}  # spoken name -> (kind, name in the corpus)
        others = []
        for i, c in enumerate(chunks):
            kind, name = ("drug", c["drug_name"]) if c["drug_name"] else ("topic", c["topic_name"])
            plain = re.sub(r"\(.*?\)", "", name).strip().lower()  # tablets and injections of one drug go together
            name = plain if kind == "drug" else name
            self.by_name.setdefault(f"{kind}:{name}", []).append(i)
            for spoken in [plain, c.get("drug_alias", "").lower()]:
                if len(spoken) >= 2 and spoken not in ORDINARY_WORDS:
                    self.names.setdefault(spoken, (kind, name))
            others += [(a.lower(), (kind, name)) for a in c.get("also_called", [])]
        # Other names from the sources after every own name and curated drug name: "Typhoid fever" is another name
        # for Salmonella Infections in MedlinePlus, but the Typhoid Fever page is about it (DEC-087).
        for spoken, target in others:
            if len(spoken) >= 2 and spoken not in ORDINARY_WORDS:
                self.names.setdefault(spoken, target)
        # Another name that is also an ordinary word ("Joint" for cannabis, "Period" for menstruation) is weak:
        # it counts only when the question names nothing else.
        self.weak = {s for s, (kind, name) in self.names.items()
                     if kind == "topic" and s in common_words and s != name.lower()}
        # How people say it: "lithium" for lithium carbonate, "typhoid" for typhoid fever, singular for plural.
        for spoken, target in list(self.names.items()):
            short = re.sub(SALT if target[0] == "drug" else r"^common | (fever|disease)$|s$", "", spoken)
            if len(short) >= 4:
                self.names.setdefault(short, target)
        for brand, generic in (brands or {}).items():
            plain, brand = re.sub(r"\(.*?\)", "", generic).strip().lower(), brand.lower()
            if f"drug:{plain}" in self.by_name and len(brand) >= 4 and (
                    brand not in common_words or self.label_uses(f"drug:{plain}", brand)):  # Julie: a name; Adrenaline: a drug
                self.names.setdefault(brand, ("drug", plain))
        # A part of a combination with no label of its own ("hydrocodone") is found through the combination's label.
        for key in list(self.by_name):
            if key.startswith("drug:") and "/" in key:
                for part in key[5:].split("/"):
                    if len(part) >= 4:
                        self.names.setdefault(part.strip(), ("drug", key[5:]))
        # Every word the sources use. A word found nowhere in them is something we know nothing about.
        self.vocabulary = Counter(w for c in chunks for w in set(re.findall(r"[a-z]{6,}", c["text"].lower())))
        self.short_words = Counter(w for c in chunks for w in set(re.findall(r"(?<![a-z])[a-z]{3,5}(?![a-z])", c["text"].lower())))
        self.drug_words = [n for n, (kind, _) in self.names.items() if kind == "drug" and len(n) >= 6 and " " not in n]
        self.pattern = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, self.names), key=len, reverse=True)) + r")(?![\w-])")

    def find_entities(self, question: str) -> tuple[list[tuple[str, str]], list[str]]:
        """(entities named in the question, words the corpus knows nothing about)."""
        q = british_to_us(question.lower())
        spoken = [m.group(1) for m in self.pattern.finditer(q)]
        strong = [s for s in spoken if s not in self.weak]
        found = [self.names[s] for s in (strong or spoken)]
        unknown = []
        for word in re.findall(r"[a-z]{6,}", self.pattern.sub(" ", q)):
            close = difflib.get_close_matches(word, self.drug_words, n=1, cutoff=0.88)
            if close:
                found.append(self.names[close[0]])
            elif DRUG_LIKE.search(word) or (word not in self.vocabulary and word not in self.common_words
                                            and not difflib.get_close_matches(word, self.vocabulary, n=1, cutoff=0.88)):
                unknown.append(word)
        # Short words are often Hindi or typing mistakes, so only where a medicine name goes: "side effects of dolo" (DEC-114)
        for m in SHORT_NAME.finditer(q):
            word = m.group(1) or m.group(2) or m.group(3)
            # Beside a named medicine it is mostly Hindi grammar ("sertraline ... ki jati hai"), except in "can I take zify"
            if any(kind == "drug" for kind, _ in found) and not m.group().startswith("tak"):
                continue
            # Labels spell names by sound, "mox i flox a sin", so a few uses do not make it a word
            if self.short_words[word] < RARE and word not in self.common_words and word not in self.names:
                unknown.append(word)
        found = list(dict.fromkeys(found))
        # "hydrocodone with paracetamol" is the combination, not also plain paracetamol
        parts = {p for kind, n in found if kind == "drug" and "/" in n for p in n.split("/")}
        found = [e for e in found if not (e[0] == "drug" and e[1] in parts)]
        drugs = [e for e in found if e[0] == "drug"]
        return (drugs or found), unknown

    def rank(self, question: str, pool: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        ranked = self.reranker.rerank(question, pool, top_k=top_k)
        if getattr(self.reranker, "error", None):
            raise RankingFailed(self.reranker.error)
        return ranked

    def answer(self, question: str) -> dict[str, Any]:
        try:
            return self._answer(question)
        except RankingFailed:  # unranked passages may not fit the question, so none is quoted
            return {"abstained": True, "reason": "ranking_failed", "unknown": [], "quotes": [],
                    "answer": "The search is not working properly right now. Try again later."}

    def _answer(self, question: str) -> dict[str, Any]:
        entities, unknown = self.find_entities(question)
        parts = described(question) if self.hybrid and not unknown else None
        if parts and not any(kind == "drug" for kind, _ in self.find_entities(parts[0])[0]):
            quotes = self.by_description(question, *parts)
            if quotes:
                return {"abstained": False, "reason": "described", "unknown": [], "quotes": quotes, "answer": self.quoted(quotes)}
            # No medicine fits: a health topic may still answer, another medicine's label may not
            return self.search(question, [name for kind, name in entities if kind == "topic"], labels=False)
        if self.hybrid and not unknown and (not entities or entities[0][0] == "topic"):
            return self.search(question, [name for _, name in entities])
        if unknown or not entities:
            what = ", ".join(unknown) if unknown else "this question"
            return {"abstained": True, "reason": "unknown_name" if unknown else "no_entity", "unknown": unknown,
                    "answer": f"I have no verified source for {what}.", "quotes": []}
        quotes = []
        for kind, name in entities[:3]:
            for sections in self.sections_for(question, kind):
                for c in self.best_passages(question, f"{kind}:{name}", sections):
                    if c["chunk_id"] not in {b["chunk_id"] for b in quotes}:
                        quotes.append(c)
        if not quotes:
            return {"abstained": True, "reason": "not_covered", "unknown": [],
                    "answer": "The verified source does not cover this question.", "quotes": []}
        text = "\n\n".join(f"{c['title']}:\n{c['raw_passage']}\nSource: {c['official_label']} {c['url']}" for c in quotes)
        return {"abstained": False, "reason": "quoted", "unknown": [], "answer": text, "quotes": quotes}

    @staticmethod
    def quoted(quotes: list[dict[str, Any]]) -> str:
        return "\n\n".join(f"{c['title']}:\n{c['raw_passage']}\nSource: {c['official_label']} {c['url']}" for c in quotes)

    def by_description(self, question: str, kind: str, says: str) -> list[dict[str, Any]]:
        """One passage from each medicine that is of this kind and whose label says this, best first."""
        near = [dict(self.hybrid.dense_retriever.search(q, top_k=len(self.chunks))) for q in (kind, says, question)]

        def fact(i):
            return max(near[1].get(i, 0), near[2].get(i, 0))

        def best(ids, closeness, n):
            return sorted(ids, key=closeness, reverse=True)[:n]

        medicines = {}
        for key, ids in self.by_name.items():
            if key.startswith("drug:"):
                what = [i for i in ids if self.chunks[i]["section"] in KIND_SECTIONS] or ids
                medicines[key] = max(near[0].get(i, 0) for i in what) + max(fact(i) for i in ids)
        fits = []
        for key in best(medicines, medicines.get, SHORTLIST):
            name, ids = key[5:], self.by_name[key]
            # The name is filled in, so the reranker judges one claim about one medicine
            passage = self.closest(f"{name} {says}", best(ids, fact, 3))
            if passage["rerank_score"] < FITS:
                continue
            what = [i for section, n in KIND_SECTIONS.items() for i in best(
                [i for i in ids if self.chunks[i]["section"] == section
                 and (section != "Patient Information" or USED_FOR.search(self.chunks[i]["text"]))], near[0].get, n)]
            score = min(passage["rerank_score"], self.closest(f"Is {name} a {kind}?", what)["rerank_score"])
            if score >= FITS:
                fits.append(dict(passage, rerank_score=score))
        return sorted(fits, key=lambda c: c["rerank_score"], reverse=True)[:HYBRID_QUOTES]

    def closest(self, claim: str, ids: list[int]) -> dict[str, Any]:
        """The passage that best supports the claim. No score (nothing to read, or the reranker did not run) never counts."""
        ranked = self.rank(claim, [self.chunks[i] for i in ids], top_k=1)
        return {"rerank_score": float("-inf"), **(ranked[0] if ranked else {})}

    def search(self, question: str, topics: list[str], labels: bool = True) -> dict[str, Any]:
        """Best passages anywhere: dense and BM25 fused, reranked, and kept only when relevant."""
        # The sources' own name for the topic: "hypertension" is filed under High Blood Pressure
        query = " ".join([question] + [t for t in topics if t.lower() not in question.lower()])
        # A name the sources barely use must be in the passage: gliclazide is not answered from glimepiride's label
        names = [w for w in re.findall(r"[a-z]{6,}", self.pattern.sub(" ", british_to_us(question.lower())))
                 if w not in self.common_words and self.vocabulary[w] < RARE]
        pool = [c for c in self.hybrid.search(query, final_k=40) if all(mentions(c, w) for w in names)
                and (labels or not c["drug_name"])]
        ranked = self.rank(question, pool, top_k=len(pool))
        # No score means the reranker did not run: nothing vouches for the passage, so it is not quoted
        quotes = [c for c in ranked if c.get("rerank_score", float("-inf")) >= RELEVANT]
        # Relevant passages from the named topic's own page come first (sort is stable)
        quotes = sorted(quotes, key=lambda c: c.get("topic_name") not in topics)[:HYBRID_QUOTES]
        if not quotes:
            return {"abstained": True, "reason": "nothing_relevant", "unknown": [],
                    "answer": "No published passage answers this question.", "quotes": []}
        return {"abstained": False, "reason": "searched", "unknown": [], "quotes": quotes,
                "answer": "\n\n".join(f"{c['title']}:\n{c['raw_passage']}\nSource: {c['official_label']} {c['url']}" for c in quotes)}

    def label_uses(self, key: str, word: str) -> bool:
        return any(re.search(rf"\b{re.escape(word)}\b", self.chunks[i]["text"].lower()) for i in self.by_name[key])

    def sections_for(self, question: str, kind: str) -> list[list[str]]:
        q = question.lower()
        if kind == "topic":
            return [[s] for pat, s in TOPIC_INTENTS if re.search(pat, q)][:2] or [["Overview"]]
        hits = [s for pat, s in INTENTS if re.search(pat, q)]
        if not hits:
            return [SAFETY]
        # "used for ... and contraindications" asks two things; otherwise the first rule decides.
        return hits[:3] if " and " in q else hits[:1]

    def best_passages(self, question: str, key: str, sections: list[str]) -> list[dict[str, Any]]:
        mine = [self.chunks[i] for i in self.by_name[key]]
        pool = [c for c in mine if c["section"] in sections]
        if not pool and key.startswith("topic:"):
            pool = mine
        if re.search(MISSED_DOSE, question.lower()):
            pool = [c for c in pool if re.search(r"\bmiss(ed)?\b", c["raw_passage"].lower())]  # never guess this one
            return self.rank(question, pool, top_k=2)
        # A short main section is quoted whole: half a list of contraindications is misleading.
        # Not for broad questions ("with food?", "is it safe?"): there the best passage anywhere answers.
        main = [c for c in pool if c["section"] == sections[0]]
        # Nor for "symptoms of lithium toxicity": the signs are listed under Warnings, not in Overdosage.
        if 0 < len(main) <= 3 and sections not in (SAFETY, FOOD_SECTIONS) and not re.search(r"symptom|\bsigns?\b", question.lower()):
            return main
        if sections[0] == "Dosage & Administration" and WHEN_TO_TAKE.search(question):
            how = [c for c in pool if ADMINISTRATION.search(c["raw_passage"])]
            if how:
                return self.rank(question, how, top_k=2)
        # "Side effects?" means the common ones. Rerankers favour any passage saying "side effects",
        # often a list of rare post-marketing reports, so prefer the passages naming the common reactions.
        if sections[0] == "Adverse Reactions":
            common = [c for c in pool if COMMON_REACTIONS.search(c["raw_passage"])]
            if common:
                best = self.rank(question, common, top_k=2)
                following = self.next_passage(best[0])  # "... are as follows:" then the table
                if following and best[0]["raw_passage"].rstrip().endswith(":"):
                    return [best[0], following]
                return best
            # Without that sentence, a general question still means the usual effects, not the rare
            # post-marketing reports. A question naming an effect ("liver damage?") is left to the ranking.
            if main and self.asks_generally(question, key):
                usual = [c for c in main if not POSTMARKETING.search(c["raw_passage"])] or main
                # The usual effects are the ones the label gives a frequency for.
                stated = [c for c in usual if PERCENT.search(c["raw_passage"])]
                if stated:
                    return self.rank(question, stated, top_k=2)
                # No frequencies at all: an unranked list. Ranking its fragments picks arbitrary ones,
                # so quote it in the label's own order.
                return usual[:3]
        return self.rank(question, pool, top_k=2)

    def asks_generally(self, question: str, key: str) -> bool:
        """'What are the side effects of X?' rather than 'Can X cause liver damage?'"""
        name = set(re.findall(r"[a-z]+", key.split(":", 1)[1].lower()))
        words = set(re.findall(r"[a-z]+", question.lower())) - name - GENERAL_SIDE_EFFECT_WORDS
        return not words

    def next_passage(self, chunk: dict[str, Any]) -> Optional[dict[str, Any]]:
        m = re.match(r"(.*-c)(\d+)$", chunk["chunk_id"])
        return self.by_id.get(f"{m.group(1)}{int(m.group(2)) + 1}") if m else None


def name_aliases(path: Path = DRUG_LIST) -> dict[str, str]:
    """Other names for corpus drugs, from "Name = alias; alias" lines. Read at start-up, so a clinic can add
    the names its doctors use (Indian names, local spellings) without rebuilding the corpus."""
    found = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if " = " in line and not line.startswith("#"):
            name, others = line.split(" = ", 1)
            found.update({a.strip().lower(): name.strip() for a in others.split(";") if a.strip()})
    return found


def load(reranker=None) -> Optional[LabelAnswerer]:
    """The answerer over data/corpus_real, or None if that corpus has not been built on this machine."""
    path = CORPUS / "candidate_chunks.json"
    if not path.exists():
        logger.error("Label corpus missing (%s): build it with scripts/build_real_corpus.py", path)
        return None
    from transformers import AutoTokenizer
    from rag_module.config.rag_config import RAGConfig
    from rag_module.retrieval import real_corpus
    if reranker is None:
        from rag_module.reranking.cross_encoder_reranker import CrossEncoderReranker
        reranker = CrossEncoderReranker()
    brands = json.loads((CORPUS / "candidate_provenance_manifest.json").read_text(encoding="utf-8"))["brands"]
    brands = {**brands, **name_aliases()}
    corpus = real_corpus.load(CORPUS)
    # Without the index: medicines are still quoted from their labels, topics from their own sections
    chunks = corpus.chunks if corpus else json.loads(path.read_text(encoding="utf-8"))
    # Whole words of the embedding model's English vocabulary: ordinary words, not medicine names
    vocab = AutoTokenizer.from_pretrained(RAGConfig().EMBEDDING_MODEL_NAME).vocab
    return LabelAnswerer(chunks, reranker, brands, frozenset(w for w in vocab if w.isalpha() and len(w) >= 4),
                         corpus.hybrid if corpus else None)
