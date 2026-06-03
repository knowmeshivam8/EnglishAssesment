"""
English Speaking Assessment - Python FastWhisper Service
REST API for speech-to-text transcription and evaluation
"""

import os
import io
import re
import json
import math
import tempfile
import time
from pathlib import Path
from typing import Optional

import numpy as np
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Faster-Whisper for transcription
from faster_whisper import WhisperModel

# LanguageTool for grammar checking
try:
    import language_tool_python
    GRAMMAR_TOOL_AVAILABLE = True
except ImportError:
    GRAMMAR_TOOL_AVAILABLE = False

# ============================================================================
# Configuration
# ============================================================================

MODEL_SIZE = os.environ.get("WHISPER_MODEL", "base")
DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")
COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE", "int8")
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "./uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================================
# Pydantic Models
# ============================================================================

class TranscribeResponse(BaseModel):
    success: bool
    text: str = ""
    segments: list = []
    words: list = []
    language: str = ""
    duration: float = 0.0
    error: Optional[str] = None

class EvaluationRequest(BaseModel):
    original_sentence: str
    transcribed_text: str
    segments: Optional[list] = []
    words: Optional[list] = []
    audio_duration: Optional[float] = 0.0

class DetailedScores(BaseModel):
    pronunciation_score: float = 0.0
    accuracy_score: float = 0.0
    grammar_score: float = 0.0
    fluency_score: float = 0.0
    overall_score: float = 0.0

class GrammarIssue(BaseModel):
    message: str = ""
    replacements: list = []
    offset: int = 0
    length: int = 0

class WordAnalysis(BaseModel):
    reference_word: str = ""
    recognized_word: str = ""
    category: str = ""  # correct, substituted, deleted, inserted
    confidence: float = 0.0

class ErrorBreakdown(BaseModel):
    substitutions: int = 0
    deletions: int = 0
    insertions: int = 0
    total_errors: int = 0

class EvaluationResponse(BaseModel):
    success: bool
    original_sentence: str = ""
    recognized_text: str = ""
    scores: DetailedScores = DetailedScores()
    feedback: list = []
    suggestions: list = []
    grammar_issues: list = []
    wer: float = 0.0
    word_count_original: int = 0
    word_count_recognized: int = 0
    word_analysis: list = []
    error_breakdown: ErrorBreakdown = ErrorBreakdown()
    seg_count: int = 0
    seg_duration: float = 0.0
    pronunciation_details: list = []
    error: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    model: str
    device: str
    model_loaded: bool
    grammar_tool_available: bool

# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="English Speaking Assessment API",
    description="Speech-to-text and evaluation engine powered by Faster-Whisper",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global model instance (lazy loaded)
_whisper_model = None
_grammar_tool = None

# ============================================================================
# Model Loading
# ============================================================================

def get_whisper_model():
    """Lazy-load the Whisper model."""
    global _whisper_model
    if _whisper_model is None:
        print(f"[INFO] Loading Faster-Whisper model '{MODEL_SIZE}' on {DEVICE}...")
        _whisper_model = WhisperModel(
            MODEL_SIZE,
            device=DEVICE,
            compute_type=COMPUTE_TYPE
        )
        print("[INFO] Model loaded successfully.")
    return _whisper_model

def get_grammar_tool():
    """Lazy-load LanguageTool."""
    global _grammar_tool
    if not GRAMMAR_TOOL_AVAILABLE:
        return None
    if _grammar_tool is None:
        try:
            print("[INFO] Loading LanguageTool (this may download data on first run)...")
            _grammar_tool = language_tool_python.LanguageTool('en-US')
            print("[INFO] LanguageTool loaded successfully.")
        except Exception as e:
            print(f"[WARN] Failed to load LanguageTool: {e}")
            return None
    return _grammar_tool

# ============================================================================
# Phonetic & Linguistic Utilities
# ============================================================================

# Common English phoneme confusion pairs (similar sounding sounds)
PHONEME_CONFUSIONS = {
    # Vowel confusions
    'iy': ['ih', 'ey', 'eh'],
    'ih': ['iy', 'eh', 'ae'],
    'ey': ['eh', 'iy', 'ay'],
    'eh': ['ae', 'ih', 'ey'],
    'ae': ['eh', 'aa', 'ah'],
    'aa': ['ae', 'ah', 'ao'],
    'ah': ['aa', 'ao', 'uh'],
    'ao': ['aa', 'ow', 'ah'],
    'ow': ['ao', 'uw', 'uh'],
    'uh': ['ah', 'uw', 'ow'],
    'uw': ['uh', 'ow'],
    'ay': ['ey', 'aw'],
    'aw': ['ay', 'ow'],
    'oy': ['ay', 'ow'],
    # Consonant confusions
    'p': ['b'],
    'b': ['p', 'v'],
    't': ['d', 'th_dh'],
    'd': ['t', 'dh'],
    'k': ['g'],
    'g': ['k'],
    'f': ['v', 'th'],
    'v': ['f', 'b'],
    'th': ['f', 't', 's'],
    'dh': ['d', 'v', 'z'],
    's': ['z', 'sh', 'th'],
    'z': ['s', 'dh', 'zh'],
    'sh': ['s', 'zh', 'ch'],
    'zh': ['z', 'sh'],
    'ch': ['sh', 'jh'],
    'jh': ['ch', 'zh'],
    'm': ['n'],
    'n': ['m', 'ng'],
    'ng': ['n', 'nk'],
    'l': ['r', 'w'],
    'r': ['l', 'w'],
    'w': ['r', 'l', 'v'],
    'y': ['iy', 'ih'],
    'h': [],
}


def _vowel(c: str) -> str:
    """Classify a character as vowel or consonant for skeleton extraction."""
    return 'V' if c in 'aeiou' else 'C'


def phonetic_skeleton(word: str) -> str:
    """
    Extract a phonetic skeleton from a word:
    - Normalized consonant-vowel pattern
    - Start/end consonant clusters preserved
    - Repeated consonants collapsed

    Example: 'speaking' -> 'spVkVng', 'beautiful' -> 'bVtVfl'
    """
    w = word.lower().strip()
    if not w:
        return ""
    skeleton = []
    prev = ''
    for c in w:
        if c in 'aeiou':
            sk = 'V'
        elif c.isalpha():
            sk = c
        else:
            continue
        if sk != prev or sk == 'V':
            skeleton.append(sk)
        prev = sk
    return ''.join(skeleton)


def phonetic_similarity(word1: str, word2: str) -> float:
    """
    Compute phonetic similarity between two words (0.0 to 1.0).
    Combines:
    1. Skeleton pattern match (40% weight)
    2. Edit distance on skeletons (30% weight)
    3. Length similarity bonus (15% weight)
    4. First/last character match (15% weight)
    """
    w1, w2 = word1.lower().strip(), word2.lower().strip()
    if not w1 or not w2:
        return 1.0 if w1 == w2 else 0.0

    # Exact match
    if w1 == w2:
        return 1.0

    sk1, sk2 = phonetic_skeleton(w1), phonetic_skeleton(w2)

    # 1. Skeleton edit distance similarity
    max_len = max(len(sk1), len(sk2))
    if max_len == 0:
        return 1.0

    # Levenshtein on skeletons
    d = [[0] * (len(sk2) + 1) for _ in range(len(sk1) + 1)]
    for i in range(len(sk1) + 1):
        d[i][0] = i
    for j in range(len(sk2) + 1):
        d[0][j] = j
    for i in range(1, len(sk1) + 1):
        for j in range(1, len(sk2) + 1):
            cost = 0 if sk1[i-1] == sk2[j-1] else 1
            d[i][j] = min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + cost)

    skeleton_sim = 1.0 - (d[len(sk1)][len(sk2)] / max_len)

    # 2. Raw consonant match (which consonants appear)
    cons1 = set(c for c in w1 if c not in 'aeiou')
    cons2 = set(c for c in w2 if c not in 'aeiou')
    if cons1 or cons2:
        cons_sim = len(cons1 & cons2) / max(len(cons1 | cons2), 1)
    else:
        cons_sim = 1.0

    # 3. Length similarity
    ratio = min(len(w1), len(w2)) / max(len(w1), len(w2), 1)

    # 4. First/last character bonus
    edge_bonus = 0.0
    if w1 and w2:
        if w1[0] == w2[0]:
            edge_bonus += 0.5
        if len(w1) > 1 and len(w2) > 1 and w1[-1] == w2[-1]:
            edge_bonus += 0.5

    # Weighted combination
    score = (
        skeleton_sim * 0.35 +
        cons_sim * 0.25 +
        ratio * 0.25 +
        edge_bonus * 0.15
    )
    return min(1.0, max(0.0, score))


# ============================================================================
# Word Alignment (Needleman-Wunsch at word level)
# ============================================================================

def align_words(reference: list, hypothesis: list) -> list:
    """
    Align reference words with hypothesis words using DP.
    Returns list of {ref_word, hyp_word, category, index}.

    Categories:
    - 'correct': ref word matched to identical hyp word
    - 'substituted': ref word matched to different hyp word
    - 'deleted': ref word has no matching hyp word
    - 'inserted': hyp word has no matching ref word
    - 'partial': ref word has good phonetic match but not identical
    """
    if not reference and not hypothesis:
        return []
    if not reference:
        return [{"ref_word": "", "hyp_word": w, "category": "inserted", "index": i}
                for i, w in enumerate(hypothesis)]
    if not hypothesis:
        return [{"ref_word": w, "hyp_word": "", "category": "deleted", "index": i}
                for i, w in enumerate(reference)]

    m, n = len(reference), len(hypothesis)
    # DP matrix: d[i][j] = min cost to align ref[:i] with hyp[:j]
    d = [[0] * (n + 1) for _ in range(m + 1)]

    for i in range(m + 1):
        d[i][0] = i
    for j in range(n + 1):
        d[0][j] = j

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            rw = reference[i-1].lower()
            hw = hypothesis[j-1].lower()

            if rw == hw:
                cost = 0  # exact match
            elif phonetic_similarity(rw, hw) > 0.7:
                cost = 0.3  # good phonetic match
            else:
                cost = 1  # substitution cost

            d[i][j] = min(
                d[i-1][j] + 1,      # deletion
                d[i][j-1] + 1,      # insertion
                d[i-1][j-1] + cost, # match/substitution
            )

    # Backtrack to find alignment
    alignment = []
    i, j = m, n
    pos = max(m, n) - 1

    while i > 0 or j > 0:
        rw = reference[i-1].lower() if i > 0 else ""
        hw = hypothesis[j-1].lower() if j > 0 else ""

        if i > 0 and j > 0:
            if rw == hw:
                cost = 0
            elif phonetic_similarity(rw, hw) > 0.7:
                cost = 0.3
            else:
                cost = 1

        if i > 0 and j > 0 and d[i][j] == d[i-1][j-1] + cost:
            if cost == 0:
                alignment.append({"ref_word": reference[i-1], "hyp_word": hypothesis[j-1],
                                  "category": "correct", "index": pos})
            elif cost <= 0.3:
                alignment.append({"ref_word": reference[i-1], "hyp_word": hypothesis[j-1],
                                  "category": "partial", "index": pos})
            else:
                alignment.append({"ref_word": reference[i-1], "hyp_word": hypothesis[j-1],
                                  "category": "substituted", "index": pos})
            i -= 1
            j -= 1
            pos -= 1
        elif i > 0 and d[i][j] == d[i-1][j] + 1:
            alignment.append({"ref_word": reference[i-1], "hyp_word": "",
                              "category": "deleted", "index": pos})
            i -= 1
            pos -= 1
        else:
            alignment.append({"ref_word": "", "hyp_word": hypothesis[j-1],
                              "category": "inserted", "index": pos})
            j -= 1
            pos -= 1

    alignment.reverse()
    return alignment


def categorize_alignment(alignment: list) -> ErrorBreakdown:
    """Summarize word alignment into error categories."""
    subs = sum(1 for a in alignment if a["category"] == "substituted")
    dels = sum(1 for a in alignment if a["category"] == "deleted")
    inss = sum(1 for a in alignment if a["category"] == "inserted")
    return ErrorBreakdown(
        substitutions=subs,
        deletions=dels,
        insertions=inss,
        total_errors=subs + dels + inss,
    )


# ============================================================================
# Scoring Functions
# ============================================================================

def compute_wer(reference: str, hypothesis: str) -> float:
    """
    Compute Word Error Rate (WER) between reference and hypothesis.
    Uses Levenshtein distance at word level.
    """
    ref_words = reference.lower().strip().split()
    hyp_words = hypothesis.lower().strip().split()

    if not ref_words:
        return 1.0 if hyp_words else 0.0

    d = [[0] * (len(hyp_words) + 1) for _ in range(len(ref_words) + 1)]

    for i in range(len(ref_words) + 1):
        d[i][0] = i
    for j in range(len(hyp_words) + 1):
        d[0][j] = j

    for i in range(1, len(ref_words) + 1):
        for j in range(1, len(hyp_words) + 1):
            if ref_words[i - 1] == hyp_words[j - 1]:
                d[i][j] = d[i - 1][j - 1]
            else:
                d[i][j] = min(
                    d[i - 1][j] + 1,
                    d[i][j - 1] + 1,
                    d[i - 1][j - 1] + 1,
                )

    word_errors = d[len(ref_words)][len(hyp_words)]
    wer = word_errors / len(ref_words)
    return min(wer, 1.0)


def compute_pronunciation_score(words_data: list, original_sentence: str,
                                 alignment: list) -> dict:
    """
    Enhanced pronunciation scoring combining:
    1. Whisper word-level confidence (40%)
    2. Phonetic similarity between reference and recognized words (35%)
    3. Word match rate from alignment (25%)

    Also penalizes:
    - Missing words
    - Extra words
    - Low-confidence recognized words
    - Consonant cluster differences

    Returns dict with score, details, per-word analysis.
    """
    original_words = original_sentence.lower().strip().split()

    if not words_data:
        return {
            "score": 50.0,
            "details": [],
            "per_word": [],
        }

    # 1. Whisper confidence component
    confidences = []
    word_details = []
    for w in words_data:
        word_text = w.get("word", "").strip().lower()
        confidence = w.get("probability", 0.0)
        confidences.append(confidence)
        word_details.append({
            "word": word_text,
            "confidence": round(confidence, 3),
        })

    avg_confidence = sum(confidences) / max(len(confidences), 1)

    # Map typical Whisper confidence (often 0.3-0.9) to a 30-95 range
    conf_score = 30.0 + (avg_confidence * 70.0)

    # 2. Phonetic similarity component
    phonetic_scores = []
    per_word_phonetic = []

    for a in alignment:
        if a["category"] == "correct":
            phonetic_scores.append(1.0)
            per_word_phonetic.append({"ref": a["ref_word"], "hyp": a["hyp_word"],
                                       "phonetic_sim": 1.0, "category": "correct"})
        elif a["category"] in ("substituted", "partial"):
            sim = phonetic_similarity(a["ref_word"], a["hyp_word"])
            phonetic_scores.append(sim)
            per_word_phonetic.append({"ref": a["ref_word"], "hyp": a["hyp_word"],
                                       "phonetic_sim": round(sim, 3),
                                       "category": a["category"]})
        elif a["category"] == "deleted":
            phonetic_scores.append(0.0)
            per_word_phonetic.append({"ref": a["ref_word"], "hyp": "(missing)",
                                       "phonetic_sim": 0.0, "category": "deleted"})
        elif a["category"] == "inserted":
            # Inserted words don't have a reference to compare against
            phonetic_scores.append(0.3)
            per_word_phonetic.append({"ref": "(extra)", "hyp": a["hyp_word"],
                                       "phonetic_sim": 0.3, "category": "inserted"})

    avg_phonetic = sum(phonetic_scores) / max(len(phonetic_scores), 1)
    phonetic_score = avg_phonetic * 100.0

    # 3. Word match rate
    total_aligned = max(len(alignment), 1)
    correct_count = sum(1 for a in alignment if a["category"] == "correct")
    partial_count = sum(1 for a in alignment if a["category"] == "partial")
    match_rate = (correct_count + partial_count * 0.6) / total_aligned
    match_score = match_rate * 100.0

    # 4. Penalties
    penalty = 0.0

    # Missing word penalty
    missing_count = sum(1 for a in alignment if a["category"] == "deleted")
    if len(original_words) > 0:
        penalty += (missing_count / len(original_words)) * 25.0

    # Extra word penalty
    extra_count = sum(1 for a in alignment if a["category"] == "inserted")
    if len(original_words) > 0:
        penalty += (extra_count / len(original_words)) * 15.0

    # Low confidence penalty
    low_conf_count = sum(1 for c in confidences if c < 0.3)
    if len(confidences) > 0:
        penalty += (low_conf_count / len(confidences)) * 10.0

    # Combined score with weights
    base_score = (
        conf_score * 0.40 +
        phonetic_score * 0.35 +
        match_score * 0.25
    )

    final_score = max(0.0, min(100.0, base_score - penalty))

    return {
        "score": round(final_score, 2),
        "details": word_details,
        "per_word": per_word_phonetic,
        "components": {
            "confidence_raw": round(conf_score, 2),
            "phonetic_raw": round(phonetic_score, 2),
            "match_rate_raw": round(match_score, 2),
            "penalty": round(penalty, 2),
        },
    }


def compute_accuracy_score(original_sentence: str, transcribed_text: str,
                           alignment: list) -> dict:
    """
    Enhanced accuracy scoring:
    1. WER-based accuracy (50% weight)
    2. Alignment-based exact match rate (30% weight)
    3. Word order/presence score (20% weight)

    Includes detailed error breakdown.
    """
    wer = compute_wer(original_sentence, transcribed_text)
    wer_accuracy = (1.0 - wer) * 100.0

    # Exact match rate from alignment
    total = max(len(alignment), 1)
    correct = sum(1 for a in alignment if a["category"] == "correct")
    partial = sum(1 for a in alignment if a["category"] == "partial")
    exact_rate = (correct + partial * 0.5) / total

    # Word order score: how many words appear in correct relative order
    ref_words = original_sentence.lower().strip().split()
    hyp_words = transcribed_text.lower().strip().split()

    order_score = 1.0
    if ref_words and hyp_words:
        # Longest common subsequence ratio
        lcs_len = _lcs_length(ref_words, hyp_words)
        order_score = lcs_len / max(len(ref_words), 1)

    # Combined accuracy
    accuracy = (
        wer_accuracy * 0.50 +
        exact_rate * 100.0 * 0.30 +
        order_score * 100.0 * 0.20
    )

    return {
        "score": round(accuracy, 2),
        "wer": round(wer, 4),
        "components": {
            "wer_accuracy": round(wer_accuracy, 2),
            "exact_match_rate": round(exact_rate, 4),
            "order_score": round(order_score, 4),
        },
    }


def _lcs_length(a: list, b: list) -> int:
    """Longest common subsequence length."""
    m, n = len(a), len(b)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i-1] == b[j-1]:
                dp[i][j] = dp[i-1][j-1] + 1
            else:
                dp[i][j] = max(dp[i-1][j], dp[i][j-1])
    return dp[m][n]


def compute_grammar_score(text: str) -> dict:
    """
    Enhanced grammar evaluation using LanguageTool with rule-based fallback.
    Returns dict with score, issues, and check source.
    """
    if not text or not text.strip():
        return {"score": 100.0, "issues": [], "source": "empty"}

    word_count = len(text.strip().split())
    if word_count <= 1:
        return {"score": 100.0, "issues": [], "source": "single_word"}

    grammar_tool = get_grammar_tool()

    if grammar_tool is not None:
        # Use LanguageTool
        try:
            matches = grammar_tool.check(text)
            issue_count = len(matches)
            error_ratio = issue_count / max(word_count, 1)
            score = max(10.0, 100.0 - (error_ratio * 120.0))

            issues = []
            for m in matches:
                # language_tool_python API compatibility: newer versions may not have errorLength
                issue_len = getattr(m, 'errorLength', None) or getattr(m, 'errorlength', None) or len(m.message) if hasattr(m, 'message') else 5
                issues.append({
                    "message": m.message,
                    "replacements": m.replacements[:3] if m.replacements else [],
                    "offset": m.offset,
                    "length": issue_len,
                })

            return {"score": round(score, 2), "issues": issues, "source": "languagetool"}

        except Exception as e:
            print(f"[WARN] LanguageTool check error: {e}, falling back to rule-based")

    # Rule-based fallback grammar checker
    return _rule_based_grammar_check(text)


def _rule_based_grammar_check(text: str) -> dict:
    """
    Basic rule-based grammar checker when LanguageTool is unavailable.
    Detects common English errors.
    """
    issues = []
    penalty = 0.0
    text_lower = text.lower().strip()

    # 1. Subject-verb agreement patterns
    sv_patterns = [
        # Pattern: pronoun + wrong verb form
        (r'\bi\s+(is|are|was|were|has|have)\b', {
            "is": "am", "are": "am", "was": "was",
            "were": "was", "has": "have", "have": "have"
        }),
        (r'\bhe\s+(am|are)\b', {"am": "is", "are": "is"}),
        (r'\bshe\s+(am|are)\b', {"am": "is", "are": "is"}),
        (r'\bit\s+(am|are)\b', {"am": "is", "are": "is"}),
        (r'\bthey\s+(is|am)\b', {"is": "are", "am": "are"}),
        (r'\bwe\s+(is|am)\b', {"is": "are", "am": "are"}),
        (r'\byou\s+(is|am)\b', {"is": "are", "am": "are"}),
    ]

    for pattern, corrections in sv_patterns:
        for match in re.finditer(pattern, text_lower):
            wrong_word = match.group(2)
            correct_word = corrections.get(wrong_word)
            if correct_word:
                start = match.start(2)
                issues.append({
                    "message": f"Subject-verb agreement: '{wrong_word}' should be '{correct_word}'",
                    "replacements": [correct_word],
                    "offset": start,
                    "length": len(wrong_word),
                })
                penalty += 8.0

    # 2. Article usage (a vs an)
    a_an_pattern = re.compile(r'\ba\s+([aeiou]|\b(?:hour|honest|heir|honor)\b)', re.IGNORECASE)
    for match in a_an_pattern.finditer(text):
        following = match.group(1).lower()
        # Check it's not a consonant-sound 'u' word
        if not re.match(r'^(?:university|unicorn|union|unique|unit|use|user|usual|europe)',
                         following[:10] if len(following) > 1 else following):
            issues.append({
                "message": f"Article: 'a' should be 'an' before '{following}'",
                "replacements": ["an"],
                "offset": match.start(),
                "length": 1,
            })
            penalty += 5.0

    an_a_pattern = re.compile(r'\ban\s+([^aeiou\s])', re.IGNORECASE)
    for match in an_a_pattern.finditer(text_lower):
        following_char = match.group(1)
        if following_char not in 'aeiou':
            issues.append({
                "message": f"Article: 'an' should be 'a' before consonant '{following_char}'",
                "replacements": ["a"],
                "offset": match.start(),
                "length": 2,
            })
            penalty += 5.0

    # 3. Double word detection
    double_word_pattern = re.compile(r'\b(\w+)\s+\1\b', re.IGNORECASE)
    for match in double_word_pattern.finditer(text):
        issues.append({
            "message": f"Repeated word: '{match.group(1)}' appears twice",
            "replacements": [match.group(1)],
            "offset": match.start(),
            "length": len(match.group()),
        })
        penalty += 10.0

    # 4. Common misspellings
    common_misspellings = {
        'teh': 'the', 'recieve': 'receive', 'beleive': 'believe',
        'seperate': 'separate', 'definately': 'definitely',
        'occured': 'occurred', 'untill': 'until', 'begining': 'beginning',
        'wierd': 'weird', 'alot': 'a lot', 'your': "you're",
        'its': "it's", 'thier': 'their', 'tommorow': 'tomorrow',
        'goverment': 'government', 'enviroment': 'environment',
        'experiance': 'experience', 'acheive': 'achieve',
        'accomodate': 'accommodate', 'nessecary': 'necessary',
        'occassion': 'occasion', 'priviledge': 'privilege',
    }

    words = text.split()
    offset = 0
    for word in words:
        clean_word = re.sub(r'[^\w\']', '', word.lower())
        if clean_word in common_misspellings:
            issues.append({
                "message": f"Spelling: '{clean_word}' should be '{common_misspellings[clean_word]}'",
                "replacements": [common_misspellings[clean_word]],
                "offset": offset,
                "length": len(clean_word),
            })
            penalty += 15.0
        offset += len(word) + 1

    # 5. Missing capitalization at start
    if text and text[0].islower():
        issues.append({
            "message": "Sentence should start with a capital letter",
            "replacements": [text[0].upper() + text[1:]],
            "offset": 0,
            "length": 1,
        })
        penalty += 3.0

    # 6. Common grammar pattern: "more better", "most best"
    double_comp = re.finditer(r'\b(more|most)\s+(better|best|worse|worst)\b', text_lower)
    for match in double_comp:
        issues.append({
            "message": f"Double comparative: '{match.group()}' is redundant",
            "replacements": [match.group(2)],
            "offset": match.start(),
            "length": len(match.group()),
        })
        penalty += 8.0

    # Calculate score
    word_count = len(text.strip().split())
    score = max(10.0, 100.0 - (penalty / max(word_count, 1) * 3.0))

    # Cap the number of issues (avoid overwhelming)
    issues = issues[:15]

    return {"score": round(score, 2), "issues": issues, "source": "rule_based"}


def compute_fluency_score(words_data: list, audio_duration: float,
                          alignment: list) -> dict:
    """
    Enhanced fluency scoring:
    1. Speaking rate with progressive scoring (30%)
    2. Pause analysis: frequency, duration, distribution (40%)
    3. Speech continuity and rhythm (30%)

    Natural pauses (up to ~500ms) are penalized less.
    """
    if not words_data or audio_duration <= 0:
        return {"score": 60.0, "feedback": [], "components": {}}

    word_count = len(words_data)
    feedback = []

    # =====================================================================
    # 1. Speaking Rate (WPM) with progressive scoring
    # =====================================================================
    duration_minutes = audio_duration / 60.0
    wpm = word_count / max(duration_minutes, 0.01)

    # Progressive rate scoring (bell curve centered around 130-150 WPM)
    if wpm < 50:
        rate_score = (wpm / 50.0) * 40.0
        feedback.append(f"Speaking rate is very slow ({wpm:.0f} WPM). Practice speaking more naturally.")
    elif wpm < 80:
        rate_score = 40.0 + ((wpm - 50) / 30.0) * 30.0
        feedback.append(f"Speaking rate is slow ({wpm:.0f} WPM). Try to build more fluency.")
    elif wpm < 110:
        rate_score = 70.0 + ((wpm - 80) / 30.0) * 20.0
        feedback.append(f"Speaking rate is slightly below average ({wpm:.0f} WPM).")
    elif wpm <= 160:
        rate_score = 90.0 + ((wpm - 110) / 50.0) * 10.0
        # No negative feedback for ideal range, but note it positively
        feedback.append(f"Speaking rate is natural ({wpm:.0f} WPM).")
    elif wpm <= 200:
        rate_score = 85.0 - ((wpm - 160) / 40.0) * 25.0
        feedback.append(f"Speaking rate is slightly fast ({wpm:.0f} WPM).")
    elif wpm <= 250:
        rate_score = 60.0 - ((wpm - 200) / 50.0) * 20.0
        feedback.append(f"Speaking rate is fast ({wpm:.0f} WPM). Slow down slightly for clarity.")
    else:
        rate_score = max(20.0, 40.0 - ((wpm - 250) / 100.0) * 20.0)
        feedback.append(f"Speaking rate is very fast ({wpm:.0f} WPM). Slow down for clarity.")

    # =====================================================================
    # 2. Pause Analysis
    # =====================================================================
    pauses = []
    total_speech_time = 0.0
    total_pause_time = 0.0

    for i in range(1, len(words_data)):
        prev_end = words_data[i - 1].get("end", 0)
        curr_start = words_data[i].get("start", 0)
        gap = curr_start - prev_end

        if gap > 0.15:  # Pause longer than 150ms
            pauses.append({
                "duration": gap,
                "position": i,
                "between": f"{words_data[i-1].get('word', '?')} → {words_data[i].get('word', '?')}"
            })
            total_pause_time += gap
        elif gap > 0:
            total_speech_time += gap

    # Add speech time from word durations
    for w in words_data:
        word_dur = w.get("end", 0) - w.get("start", 0)
        if word_dur > 0:
            total_speech_time += word_dur

    # Categories of pauses
    natural_pauses = [p for p in pauses if p["duration"] <= 0.5]   # < 500ms = natural
    moderate_pauses = [p for p in pauses if 0.5 < p["duration"] <= 1.2]  # 500ms-1.2s
    long_pauses = [p for p in pauses if p["duration"] > 1.2]       # > 1.2s
    very_long_pauses = [p for p in pauses if p["duration"] > 2.0]  # > 2s

    # Pause score (different penalties for different types)
    pause_penalty = 0.0

    # Natural pauses: minimal penalty (normal in speech)
    pause_penalty += len(natural_pauses) * 1.5

    # Moderate pauses: moderate penalty
    pause_penalty += len(moderate_pauses) * 5.0

    # Long pauses: significant penalty
    pause_penalty += len(long_pauses) * 10.0

    # Very long pauses: heavy penalty
    pause_penalty += len(very_long_pauses) * 8.0  # Additional penalty

    # Normalize by word count
    pause_ratio = pause_penalty / max(word_count, 1)
    pause_score = max(10.0, 100.0 - (pause_ratio * 25.0))

    if long_pauses:
        feedback.append(
            f"Detected {len(long_pauses)} long pause(s). "
            "Try to maintain smoother speech flow."
        )
    if very_long_pauses:
        feedback.append(
            f"Detected {len(very_long_pauses)} very long pause(s) (>2s). "
            "Practice reading the sentence continuously."
        )

    # Pause distribution score (are pauses evenly distributed or clustered?)
    dist_score = 100.0
    if len(pauses) >= 2:
        pause_positions = [p["position"] for p in pauses]
        gaps_between_pauses = [
            pause_positions[i] - pause_positions[i-1]
            for i in range(1, len(pause_positions))
        ]
        if gaps_between_pauses:
            mean_gap = sum(gaps_between_pauses) / len(gaps_between_pauses)
            if mean_gap > 0:
                cv = (np.std(gaps_between_pauses) / mean_gap) if len(gaps_between_pauses) > 1 else 0
                # High coefficient of variation = uneven pauses
                dist_score = max(40.0, 100.0 - cv * 50.0)

    # =====================================================================
    # 3. Continuity / Rhythm
    # =====================================================================
    # Speech-to-pause ratio
    total_time = audio_duration
    speech_ratio = total_speech_time / max(total_time, 0.01)

    # Penalize if less than 50% of time is actual speech
    if speech_ratio < 0.3:
        continuity_score = speech_ratio * 100.0
        feedback.append("Very low speech continuity. Try to speak without long gaps.")
    elif speech_ratio < 0.5:
        continuity_score = 50.0 + ((speech_ratio - 0.3) / 0.2) * 30.0
        feedback.append("Speech continuity is low. Reduce pauses between words.")
    elif speech_ratio < 0.7:
        continuity_score = 80.0 + ((speech_ratio - 0.5) / 0.2) * 15.0
    else:
        continuity_score = 95.0 + ((speech_ratio - 0.7) / 0.3) * 5.0

    continuity_score = min(100.0, continuity_score)

    # Word-level rhythm: consistent timing between words
    rhythm_score = 100.0
    word_durations = [
        w.get("end", 0) - w.get("start", 0)
        for w in words_data
    ]
    if len(word_durations) >= 2:
        mean_dur = sum(word_durations) / len(word_durations)
        if mean_dur > 0:
            cv_dur = np.std(word_durations) / mean_dur
            rhythm_score = max(50.0, 100.0 - cv_dur * 40.0)

    # =====================================================================
    # Combined fluency score
    # =====================================================================
    fluency_score = (
        rate_score * 0.30 +
        pause_score * 0.30 +
        (dist_score * 0.5 + continuity_score * 0.3 + rhythm_score * 0.2) * 0.40
    )

    return {
        "score": round(fluency_score, 2),
        "feedback": feedback,
        "components": {
            "rate_score": round(rate_score, 2),
            "pause_score": round(pause_score, 2),
            "distribution_score": round(dist_score, 2),
            "continuity_score": round(continuity_score, 2),
            "rhythm_score": round(rhythm_score, 2),
            "wpm": round(wpm, 1),
            "pause_count": len(pauses),
            "long_pause_count": len(long_pauses),
            "speech_ratio": round(speech_ratio, 3),
        },
    }


def generate_suggestions(scores: dict, alignment: list,
                          grammar_issues: list, fluency_feedback: list,
                          original: str, recognized: str) -> list:
    """
    Generate specific, actionable improvement suggestions
    based on detailed error analysis.
    """
    suggestions = []
    error_breakdown = categorize_alignment(alignment)

    # =========================================================================
    # Pronunciation Suggestions
    # =========================================================================
    pron_score = scores.get("pronunciation_score", 100)

    if pron_score < 50:
        # Find the most problematic words
        substituted = [a for a in alignment if a["category"] == "substituted"]
        deleted = [a for a in alignment if a["category"] == "deleted"]

        if deleted:
            missed_words = ", ".join([f"'{a['ref_word']}'" for a in deleted[:3]])
            suggestions.append(
                f"Pronunciation: You missed {len(deleted)} word(s): {missed_words}. "
                "Listen carefully to each word in the audio and practice saying them individually."
            )
        if substituted:
            wrong_words = ", ".join([
                f"'{a['ref_word']}' → '{a['hyp_word']}'"
                for a in substituted[:3]
            ])
            suggestions.append(
                f"Pronunciation: These words were mispronounced: {wrong_words}. "
                "Focus on the correct sounds - try breaking these words into syllables."
            )
    elif pron_score < 70:
        substituted = [a for a in alignment if a["category"] == "substituted"]
        if substituted:
            wrong_words = ", ".join([
                f"'{a['ref_word']}' → '{a['hyp_word']}'"
                for a in substituted[:2]
            ])
            suggestions.append(
                f"Pronunciation: Some words need work: {wrong_words}. "
                "Try shadowing the audio - repeat immediately after hearing each word."
            )
        else:
            suggestions.append(
                "Pronunciation: Some sounds could be clearer. "
                "Practice enunciating the ending sounds of words."
            )
    elif pron_score < 85:
        suggestions.append(
            "Pronunciation: Good, but can improve. "
            "Focus on stress patterns - English emphasizes certain syllables more than others."
        )

    # =========================================================================
    # Accuracy Suggestions
    # =========================================================================
    acc_score = scores.get("accuracy_score", 100)

    if acc_score < 50:
        if error_breakdown.deletions > error_breakdown.substitutions:
            suggestions.append(
                f"Accuracy: You skipped {error_breakdown.deletions} word(s). "
                "Read the sentence word by word and make sure you say every word."
            )
        elif error_breakdown.substitutions > error_breakdown.deletions:
            suggestions.append(
                f"Accuracy: {error_breakdown.substitutions} word(s) were different from the original. "
                "Listen to the audio again and compare with what you said."
            )
        if error_breakdown.insertions > 0:
            suggestions.append(
                f"Accuracy: You added {error_breakdown.insertions} extra word(s). "
                "Stick to the exact sentence without adding words."
            )
    elif acc_score < 70:
        suggestions.append(
            "Accuracy: Try to match the sentence more precisely. "
            "Read the text while listening to the audio to connect written and spoken forms."
        )
    elif acc_score < 85:
        suggestions.append(
            "Accuracy: Good match overall. "
            "Pay extra attention to small words like articles (a, an, the) and prepositions."
        )

    # =========================================================================
    # Grammar Suggestions
    # =========================================================================
    gram_score = scores.get("grammar_score", 100)

    if gram_score < 60:
        grammar_msgs = [g.get("message", "") for g in grammar_issues[:3]]
        if grammar_msgs:
            suggestions.append(
                f"Grammar: Issues found - {'; '.join(grammar_msgs)}. "
                "Review English grammar rules for these patterns."
            )
        else:
            suggestions.append(
                "Grammar: Review basic English sentence structure "
                "(subject-verb-object) and practice forming simple sentences."
            )
    elif gram_score < 80:
        if grammar_issues:
            suggestions.append(
                f"Grammar: Minor issues detected. "
                "Pay attention to subject-verb agreement and article usage (a/an/the)."
            )
        else:
            suggestions.append(
                "Grammar: Fair. Review common English grammar patterns "
                "like verb tenses and prepositions."
            )
    elif gram_score < 90:
        suggestions.append(
            "Grammar: Mostly correct. Keep practicing to make good grammar automatic."
        )

    # =========================================================================
    # Fluency Suggestions
    # =========================================================================
    flu_score = scores.get("fluency_score", 100)

    if flu_score < 50:
        suggestions.append(
            "Fluency: Practice reading the sentence aloud multiple times "
            "without stopping. Focus on maintaining a steady rhythm."
        )
        suggestions.append(
            "Fluency: Try the 'shadowing' technique - listen and speak "
            "simultaneously with the audio to improve timing."
        )
    elif flu_score < 70:
        if fluency_feedback:
            # Pick the most critical fluency feedback
            critical = [f for f in fluency_feedback if "slow" in f.lower() or "fast" in f.lower()]
            if critical:
                suggestions.append(f"Fluency: {critical[0]}")
            else:
                suggestions.append(
                    "Fluency: Work on reducing pauses between words. "
                    "Practice reading the sentence in one breath."
                )
        else:
            suggestions.append(
                "Fluency: Try to speak at a more natural pace. "
                "Record yourself and compare with the audio."
            )
    elif flu_score < 85:
        suggestions.append(
            "Fluency: Decent flow. Smooth out the transitions between words "
            "for a more natural speaking rhythm."
        )

    # =========================================================================
    # Overall encouragement
    # =========================================================================
    overall = scores.get("overall_score", 0)

    if overall >= 85:
        suggestions.insert(0, "Excellent work! Your English speaking is strong. "
                            "Keep challenging yourself with more complex sentences.")
    elif overall >= 70:
        suggestions.insert(0, "Good job! You're on the right track. "
                            "Consistent practice will help you reach the next level.")
    elif overall >= 50:
        suggestions.insert(0, "Keep going! Regular practice is the key to improvement. "
                            "Focus on one area at a time.")
    else:
        suggestions.insert(0, "Don't get discouraged! Every practice session helps. "
                            "Start with easier sentences and work your way up.")

    # Ensure we don't overwhelm - return top 5 suggestions
    return suggestions[:5]


def compute_overall_score(pronunciation: float, accuracy: float,
                           grammar: float, fluency: float) -> float:
    """Calculate weighted overall score."""
    overall = (
        pronunciation * 0.40 +
        accuracy * 0.30 +
        grammar * 0.15 +
        fluency * 0.15
    )
    return round(overall, 2)


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="ok",
        model=MODEL_SIZE,
        device=DEVICE,
        model_loaded=_whisper_model is not None,
        grammar_tool_available=GRAMMAR_TOOL_AVAILABLE
    )


@app.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(file: UploadFile = File(...)):
    """
    Transcribe uploaded audio using Faster-Whisper.
    Accepts: WAV, MP3, FLAC, OGG, WebM
    Returns: transcription text with word-level timestamps and confidence.
    """
    if not file:
        raise HTTPException(status_code=400, detail="No audio file provided")

    allowed_extensions = {'.wav', '.mp3', '.flac', '.ogg', '.webm', '.m4a', '.aac'}
    ext = Path(file.filename).suffix.lower() if file.filename else '.wav'

    safe_basename = Path(file.filename).name if file.filename else 'audio'
    temp_path = UPLOAD_DIR / f"temp_{int(time.time())}_{safe_basename}"

    try:
        contents = await file.read()
        with open(temp_path, "wb") as f:
            f.write(contents)

        print(f"[INFO] Transcribing: {temp_path} ({len(contents)} bytes)")

        model = get_whisper_model()
        segments, info = model.transcribe(
            str(temp_path),
            beam_size=5,
            word_timestamps=True,
            language="en",
            vad_filter=True,
        )

        all_segments = []
        all_words = []
        full_text = []
        total_duration = 0.0

        for segment in segments:
            all_segments.append({
                "start": round(segment.start, 3),
                "end": round(segment.end, 3),
                "text": segment.text.strip(),
                "avg_logprob": round(segment.avg_logprob, 3),
            })
            full_text.append(segment.text.strip())
            total_duration = max(total_duration, segment.end)

            if segment.words:
                for word in segment.words:
                    all_words.append({
                        "word": word.word.strip(),
                        "start": round(word.start, 3),
                        "end": round(word.end, 3),
                        "probability": round(word.probability, 3),
                    })

        recognized_text = " ".join(full_text).strip()
        print(f"[INFO] Transcription complete: '{recognized_text}'")
        print(f"[INFO] Language: {info.language}, Duration: {total_duration:.2f}s")

        return TranscribeResponse(
            success=True,
            text=recognized_text,
            segments=all_segments,
            words=all_words,
            language=info.language,
            duration=round(total_duration, 2),
        )

    except Exception as e:
        print(f"[ERROR] Transcription failed: {e}")
        import traceback
        traceback.print_exc()
        return TranscribeResponse(
            success=False,
            error=str(e)
        )
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except Exception:
                pass


@app.post("/evaluate", response_model=EvaluationResponse)
async def evaluate_speech(request: EvaluationRequest):
    """
    Evaluate transcribed speech against the original sentence.
    Calculates pronunciation, accuracy, grammar, and fluency scores
    with detailed error analysis.
    """
    original = request.original_sentence.strip()
    recognized = request.transcribed_text.strip()

    if not original:
        raise HTTPException(status_code=400, detail="Original sentence is required")
    if not recognized:
        return EvaluationResponse(
            success=True,
            original_sentence=original,
            recognized_text="(no speech detected)",
            scores=DetailedScores(
                pronunciation_score=0.0,
                accuracy_score=0.0,
                grammar_score=0.0,
                fluency_score=0.0,
                overall_score=0.0,
            ),
            feedback=["No speech was detected. Please try recording again."],
            suggestions=["Ensure your microphone is working and try speaking clearly."],
            grammar_issues=[],
            wer=1.0,
            word_count_original=len(original.split()),
            word_count_recognized=0,
        )

    words_data = request.words or []
    audio_duration = request.audio_duration or 0.0
    segments = request.segments or []

    # =========================================================================
    # Word Alignment (foundation for pronunciation & accuracy)
    # =========================================================================
    original_words = original.split()
    recognized_words = recognized.split()
    alignment = align_words(original_words, recognized_words)

    # =========================================================================
    # 1. Pronunciation Score
    # =========================================================================
    pron_result = compute_pronunciation_score(words_data, original, alignment)
    pronunciation_score = pron_result["score"]

    # =========================================================================
    # 2. Accuracy Score
    # =========================================================================
    acc_result = compute_accuracy_score(original, recognized, alignment)
    accuracy_score = acc_result["score"]
    wer = acc_result["wer"]

    # =========================================================================
    # 3. Grammar Score
    # =========================================================================
    gram_result = compute_grammar_score(recognized)
    grammar_score = gram_result["score"]
    grammar_issues = gram_result["issues"]
    grammar_source = gram_result.get("source", "unknown")

    # =========================================================================
    # 4. Fluency Score
    # =========================================================================
    flu_result = compute_fluency_score(words_data, audio_duration, alignment)
    fluency_score = flu_result["score"]
    fluency_feedback = flu_result["feedback"]

    # =========================================================================
    # 5. Overall Score
    # =========================================================================
    overall_score = compute_overall_score(
        pronunciation_score, accuracy_score, grammar_score, fluency_score
    )

    # =========================================================================
    # 6. Error Breakdown
    # =========================================================================
    error_breakdown = categorize_alignment(alignment)

    # =========================================================================
    # 7. Feedback
    # =========================================================================
    feedback = []
    feedback.append(f"Pronunciation: {pronunciation_score}/100")
    feedback.append(f"Accuracy: {accuracy_score}/100 (WER: {wer:.2%})")
    feedback.append(
        f"Grammar: {grammar_score}/100"
        + (f" (via {grammar_source})" if grammar_source != "languagetool" else "")
    )
    feedback.append(f"Fluency: {fluency_score}/100")

    # Add specific fluency feedback
    for fb in fluency_feedback[:3]:
        feedback.append(fb)

    # Add error summary
    if error_breakdown.total_errors > 0:
        feedback.append(
            f"Errors: {error_breakdown.substitutions} substituted, "
            f"{error_breakdown.deletions} deleted, "
            f"{error_breakdown.insertions} inserted"
        )

    # =========================================================================
    # 8. Improvement Suggestions
    # =========================================================================
    scores = {
        "pronunciation_score": pronunciation_score,
        "accuracy_score": accuracy_score,
        "grammar_score": grammar_score,
        "fluency_score": fluency_score,
        "overall_score": overall_score,
    }
    suggestions = generate_suggestions(
        scores, alignment, grammar_issues, fluency_feedback,
        original, recognized
    )

    # =========================================================================
    # 9. Build word analysis for frontend
    # =========================================================================
    word_analysis = []
    for a in alignment:
        confidence = 0.0
        if a["hyp_word"] and words_data:
            # Find matching word in Whisper output
            for w in words_data:
                if w.get("word", "").strip().lower() == a["hyp_word"].lower():
                    confidence = w.get("probability", 0.0)
                    break
        word_analysis.append({
            "reference_word": a["ref_word"],
            "recognized_word": a["hyp_word"],
            "category": a["category"],
            "confidence": round(confidence, 3),
        })

    print(f"[INFO] Evaluation complete - Overall: {overall_score}/100")
    print(f"  Pronunciation: {pronunciation_score}, Accuracy: {accuracy_score}")
    print(f"  Grammar: {grammar_score} ({grammar_source}), Fluency: {fluency_score}")
    print(f"  Errors: S={error_breakdown.substitutions} D={error_breakdown.deletions} I={error_breakdown.insertions}")

    return EvaluationResponse(
        success=True,
        original_sentence=original,
        recognized_text=recognized,
        scores=DetailedScores(
            pronunciation_score=pronunciation_score,
            accuracy_score=accuracy_score,
            grammar_score=grammar_score,
            fluency_score=fluency_score,
            overall_score=overall_score,
        ),
        feedback=feedback,
        suggestions=suggestions,
        grammar_issues=grammar_issues,
        wer=round(wer, 4),
        word_count_original=len(original.split()),
        word_count_recognized=len(recognized.split()),
        word_analysis=word_analysis,
        error_breakdown=error_breakdown,
        seg_count=len(segments),
        seg_duration=round(audio_duration, 2),
        pronunciation_details=pron_result.get("per_word", []),
    )


# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("English Speaking Assessment - Python FastWhisper Service")
    print(f"Model: {MODEL_SIZE} | Device: {DEVICE} | Compute: {COMPUTE_TYPE}")
    print("=" * 60)
    # Preload model
    get_whisper_model()
    uvicorn.run(app, host="0.0.0.0", port=5001, log_level="info")