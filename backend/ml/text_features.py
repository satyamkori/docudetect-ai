import math
import re
from typing import Dict, List, Optional

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
WORD_RE = re.compile(r"\b[A-Za-z0-9']+\b")

DISCOURSE_MARKERS = {
    "furthermore",
    "moreover",
    "additionally",
    "consequently",
    "therefore",
    "nevertheless",
    "nonetheless",
    "notably",
    "importantly",
    "ultimately",
    "overall",
    "delve",
    "tapestry",
    "landscape",
    "underscore",
    "pivotal",
}

COMMON_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "is", "are", "was", "were", "be", "been", "being",
    "that", "this", "these", "those", "it", "its", "as", "which", "who", "what",
}

FEATURE_ORDER = [
    "word_count",
    "sentence_count",
    "avg_sentence_len",
    "sentence_len_std",
    "sentence_len_cv",
    "type_token_ratio",
    "hapax_ratio",
    "avg_word_len",
    "punctuation_rate",
    "semicolon_colon_rate",
    "discourse_marker_rate",
    "stopword_ratio",
    "uppercase_word_ratio",
    "char_entropy",
]


def split_sentences(text: str) -> List[str]:
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    return sentences if sentences else ([text.strip()] if text.strip() else [])


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    counts: Dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    total = len(text)
    return -sum((c / total) * math.log2(c / total) for c in counts.values())


def extract_stylometric_features(text: str) -> Dict[str, float]:
    """Extract deterministic, interpretable stylometric and burstiness features."""
    sentences = split_sentences(text)
    words = WORD_RE.findall(text)
    lower_words = [w.lower() for w in words]

    word_count = len(words)
    sentence_count = len(sentences)

    sent_lengths = [len(WORD_RE.findall(s)) for s in sentences] or [0]
    avg_sent_len = sum(sent_lengths) / max(1, len(sent_lengths))
    variance = sum((l - avg_sent_len) ** 2 for l in sent_lengths) / max(1, len(sent_lengths))
    sent_std = math.sqrt(variance)
    # Burstiness proxy: coefficient of variation of sentence lengths
    sent_cv = sent_std / avg_sent_len if avg_sent_len > 0 else 0.0

    unique_words = set(lower_words)
    ttr = len(unique_words) / word_count if word_count > 0 else 0.0

    freq: Dict[str, int] = {}
    for w in lower_words:
        freq[w] = freq.get(w, 0) + 1
    hapax_count = sum(1 for c in freq.values() if c == 1)
    hapax_ratio = hapax_count / word_count if word_count > 0 else 0.0

    avg_word_len = sum(len(w) for w in words) / word_count if word_count > 0 else 0.0
    punct_count = sum(1 for ch in text if ch in ",.;:!?-()[]\"'")
    punct_rate = punct_count / max(1, len(text))
    semi_colon_count = sum(1 for ch in text if ch in ";:")
    semi_colon_rate = (semi_colon_count / word_count) * 100.0 if word_count > 0 else 0.0

    marker_hits = sum(1 for w in lower_words if w in DISCOURSE_MARKERS)
    discourse_rate = (marker_hits / word_count) * 100.0 if word_count > 0 else 0.0

    stop_hits = sum(1 for w in lower_words if w in COMMON_STOPWORDS)
    stopword_ratio = stop_hits / word_count if word_count > 0 else 0.0

    upper_hits = sum(1 for w in words if len(w) > 1 and w.isupper())
    upper_ratio = upper_hits / word_count if word_count > 0 else 0.0

    return {
        "word_count": float(word_count),
        "sentence_count": float(sentence_count),
        "avg_sentence_len": round(avg_sent_len, 4),
        "sentence_len_std": round(sent_std, 4),
        "sentence_len_cv": round(sent_cv, 4),
        "type_token_ratio": round(ttr, 4),
        "hapax_ratio": round(hapax_ratio, 4),
        "avg_word_len": round(avg_word_len, 4),
        "punctuation_rate": round(punct_rate, 4),
        "semicolon_colon_rate": round(semi_colon_rate, 4),
        "discourse_marker_rate": round(discourse_rate, 4),
        "stopword_ratio": round(stopword_ratio, 4),
        "uppercase_word_ratio": round(upper_ratio, 4),
        "char_entropy": round(_shannon_entropy(text), 4),
    }


def feature_dict_to_vector(feat: Dict[str, float]) -> List[float]:
    return [float(feat.get(name, 0.0)) for name in FEATURE_ORDER]


class PerplexityEstimator:
    """Optional causal-LM perplexity estimator (distilgpt2/gpt2) with safe offline fallback."""

    def __init__(self, model_name: str = "distilgpt2") -> None:
        self.model_name = model_name
        self._tokenizer = None
        self._model = None
        self._unavailable = False

    def _load(self) -> bool:
        if self._model is not None:
            return True
        if self._unavailable:
            return False
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name, local_files_only=True)
            self._model = AutoModelForCausalLM.from_pretrained(self.model_name, local_files_only=True)
            self._model.eval()
            return True
        except Exception:
            self._unavailable = True
            return False

    def score(self, text: str) -> Optional[float]:
        if len(text.split()) < 15 or not self._load():
            return None
        try:
            import torch

            enc = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
            with torch.no_grad():
                outputs = self._model(**enc, labels=enc["input_ids"])
                loss = float(outputs.loss.item())
            return round(min(math.exp(loss), 10000.0), 3)
        except Exception:
            return None
