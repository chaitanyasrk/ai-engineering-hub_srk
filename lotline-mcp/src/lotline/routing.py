"""Score a question against example intents without learning specific lot identifiers."""

import re

from sklearn.feature_extraction.text import TfidfVectorizer

from .ledger import LOT_PATTERN

WRITE_REQUEST = re.compile(
    r"\b(approve|cancel|change|delete|dispatch|hold|quarantine|recall|release|scrap|ship)\b",
    re.IGNORECASE,
)
LOT = re.compile(rf"(?<![\w-]){LOT_PATTERN}(?![\w-])", re.IGNORECASE | re.ASCII)
EXAMPLES = {
    "trace": (
        "Which finished batches used this component?",
        "Trace the lot downstream through the factory",
        "Trace from the incoming material to finished products",
        "List downstream batches using the component",
        "Which assemblies consumed this material?",
        "Show the genealogy for a suspect supplier lot",
        "Where did this seal end up?",
        "Find affected pumps and show the consumption evidence",
        "List finished products containing this part",
        "What was built with this lot?",
    ),
    "unsupported": (
        "What is the purchase price for this part?",
        "How many seals are in stock?",
        "Who approved the invoice?",
        "Change the status and release the shipment",
        "Place a hold on all affected products",
        "What caused the failure?",
        "Who supplied this component?",
        "What were the inputs to this finished batch?",
        "Which factory manufactured it and where did it come from?",
        "Find the original producer and upstream plant",
        "Which site made this assembly?",
        "Quarantine a batch or scrap the material",
    ),
}


class IntentRouter:
    def __init__(self):
        examples = [(label, text) for label, texts in EXAMPLES.items() for text in texts]
        self.labels = [label for label, _ in examples]
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2), stop_words=["a", "an", "for", "it", "of", "the", "this"]
        )
        self.vectors = self.vectorizer.fit_transform(text for _, text in examples)

    def route(self, question: str) -> dict:
        if WRITE_REQUEST.search(question):
            return {"status": "unsupported"}
        masked = LOT.sub(" ", question)
        vector = self.vectorizer.transform([masked])
        # L2-normalized TF-IDF makes the dot product the cosine similarity.
        scores = (self.vectors @ vector.T).toarray().ravel()
        best = {
            label: max(s for s, tag in zip(scores, self.labels, strict=True) if tag == label)
            for label in EXAMPLES
        }
        if best["trace"] < 0.20 or best["trace"] - best["unsupported"] < 0.05:
            return {"status": "unsupported"}
        lots = sorted({match.upper() for match in LOT.findall(question)})
        if len(lots) != 1:
            return {"status": "need_one_lot", "candidates": lots}
        return {"status": "lookup", "lot": lots[0]}
