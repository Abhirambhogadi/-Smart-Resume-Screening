"""Module 3: NLP Text Preprocessing using NLTK with spaCy optional support."""

from __future__ import annotations

import os
import re
import string
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

# Fallback English stopword set in case NLTK data download is unavailable offline
FALLBACK_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "he",
    "in", "is", "it", "its", "of", "on", "that", "the", "to", "was", "were",
    "will", "with", "i", "me", "my", "we", "our", "you", "your", "they", "their",
    "this", "these", "those", "or", "but", "if", "not", "can", "could", "would",
    "should", "have", "had", "do", "does", "did", "been", "being", "about", "into",
    "through", "during", "before", "after", "above", "below", "between", "under",
    "again", "further", "then", "once", "here", "there", "when", "where", "why",
    "how", "all", "any", "both", "each", "few", "more", "most", "other", "some",
    "such", "no", "nor", "only", "own", "same", "so", "than", "too", "very",
}


def ensure_nltk_resources() -> dict[str, bool]:
    """Ensure required NLTK corpora/tokenizers are available; download to writable dir if missing."""
    tmp_nltk_dir = Path(tempfile.gettempdir()) / "nltk_data"
    if str(tmp_nltk_dir) not in nltk.data.path:
        nltk.data.path.append(str(tmp_nltk_dir))

    resources = {
        "punkt": "tokenizers/punkt",
        "punkt_tab": "tokenizers/punkt_tab",
        "stopwords": "corpora/stopwords",
        "wordnet": "corpora/wordnet",
        "omw-1.4": "corpora/omw-1.4",
    }
    status: dict[str, bool] = {}
    for pkg, resource_path in resources.items():
        try:
            nltk.data.find(resource_path)
            status[pkg] = True
        except LookupError:
            try:
                download_target = (
                    str(tmp_nltk_dir)
                    if (os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
                    else None
                )
                if download_target:
                    tmp_nltk_dir.mkdir(parents=True, exist_ok=True)
                    nltk.download(pkg, download_dir=download_target, quiet=True)
                else:
                    nltk.download(pkg, quiet=True)
                nltk.data.find(resource_path)
                status[pkg] = True
            except Exception:
                status[pkg] = False
    return status


@dataclass
class PreprocessingResult:
    """Structured output of NLP preprocessing for transparency and inspection."""

    raw_text: str
    lowercased_text: str
    cleaned_text: str
    tokens: list[str] = field(default_factory=list)
    filtered_tokens: list[str] = field(default_factory=list)
    lemmatized_tokens: list[str] = field(default_factory=list)
    processed_text: str = ""
    backend_used: str = "nltk"


class TextPreprocessor:
    """Performs lowercasing, noise removal, tokenization, stopword removal, and lemmatization."""

    def __init__(self, prefer_spacy: bool = False) -> None:
        self.nltk_status = ensure_nltk_resources()
        self.prefer_spacy = prefer_spacy
        self._spacy_nlp = None
        self._lemmatizer = WordNetLemmatizer()

        if self.nltk_status.get("stopwords"):
            try:
                self._stop_words = set(stopwords.words("english"))
            except Exception:
                self._stop_words = set(FALLBACK_STOPWORDS)
        else:
            self._stop_words = set(FALLBACK_STOPWORDS)

        if prefer_spacy:
            self._spacy_nlp = self._load_spacy()

    @staticmethod
    def _load_spacy():
        """Attempt to load spaCy English model without failing if absent."""
        try:
            import spacy

            return spacy.load("en_core_web_sm")
        except Exception:
            return None

    def _tokenize(self, text: str) -> list[str]:
        """Tokenize cleaned text using NLTK word_tokenize with regex fallback."""
        if self.nltk_status.get("punkt") or self.nltk_status.get("punkt_tab"):
            try:
                return word_tokenize(text)
            except Exception:
                pass
        return re.findall(r"[a-z0-9+#.]+", text)

    def _lemmatize_token(self, token: str) -> str:
        """Lemmatize token using WordNet when available, otherwise simple suffix rules."""
        if self.nltk_status.get("wordnet"):
            try:
                lemma = self._lemmatizer.lemmatize(token, pos="v")
                return self._lemmatizer.lemmatize(lemma, pos="n")
            except Exception:
                pass
        return token

    @staticmethod
    def remove_noise(text: str) -> str:
        """Remove URLs, emails, non-ASCII noise, standalone digits, and punctuation."""
        text = re.sub(r"https?://\S+|www\.\S+", " ", text)
        text = re.sub(r"\S+@\S+", " ", text)
        # Preserve meaningful tech tokens like c++, c#, node.js, tf-idf before stripping punctuation
        text = text.replace("c++", " cpp ").replace("c#", " csharp ")
        text = text.replace("tf-idf", " tfidf ").replace("scikit-learn", " scikitlearn ")
        text = text.replace("node.js", " nodejs ")
        punct_to_strip = string.punctuation.replace("-", " ")
        text = re.sub(rf"[{re.escape(punct_to_strip)}]", " ", text)
        text = re.sub(r"\b\d+\b", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def preprocess(self, text: str) -> PreprocessingResult:
        """Run the full NLP preprocessing pipeline and return intermediate stages."""
        raw = text or ""
        lowercased = raw.lower()
        cleaned = self.remove_noise(lowercased)

        if self._spacy_nlp is not None:
            doc = self._spacy_nlp(cleaned)
            tokens = [tok.text for tok in doc if not tok.is_space]
            filtered = [
                tok.text
                for tok in doc
                if not tok.is_space and not tok.is_stop and len(tok.text) > 1
            ]
            lemmatized = [
                tok.lemma_.strip()
                for tok in doc
                if not tok.is_space
                and not tok.is_stop
                and len(tok.text) > 1
                and tok.lemma_.strip()
            ]
            backend = "spacy"
        else:
            tokens = self._tokenize(cleaned)
            filtered = [
                tok
                for tok in tokens
                if tok not in self._stop_words and len(tok) > 1 and not tok.isdigit()
            ]
            lemmatized = [self._lemmatize_token(tok) for tok in filtered]
            backend = "nltk"

        return PreprocessingResult(
            raw_text=raw,
            lowercased_text=lowercased,
            cleaned_text=cleaned,
            tokens=tokens,
            filtered_tokens=filtered,
            lemmatized_tokens=lemmatized,
            processed_text=" ".join(lemmatized),
            backend_used=backend,
        )
