"""Evidence extraction and attribution. Pure functions of (PDF bytes, registry): no database."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .forensic import RasterDetector
from .tokens import TRACKING_RE, parse_tokens, sha256_hex
from .validation import PDF_LOCK, open_validated

CONFIDENCE_METHOD = (
    "Heuristic evidence score, NOT a probability of guilt or a calibrated likelihood. "
    "Exact SHA-256 match with an issued copy = 0.99. Otherwise: HMAC token in one channel = 0.70, "
    "in both metadata and page text = 0.75; dot pattern = 0.55 + 0.30*min(1, max(0, z-6)/14) where z "
    "is its correlation against unregistered decoy patterns; printed tracking code = 0.35. "
    "Agreeing sources combine as 1 - product(1 - c), capped at 0.97. The tracking code is not "
    "combined when a token or pattern exists. Conflicting sources give 0 and no attribution."
)

BASE_LIMITATIONS = [
    "A match identifies which issued copy the material derives from, not who leaked it.",
    "Tokens and tracking codes can be copied onto another document by a capable adversary.",
    "The dot pattern can be destroyed by deliberate background cleanup, redrawing or retyping.",
    "Camera photographs, strong perspective distortion and 90/180 degree rotation are not supported.",
    "Colluding centres who compare or merge copies may defeat or confuse the fingerprint.",
]


@dataclass(frozen=True)
class Candidate:
    fingerprint_id: str
    fingerprint_code: str
    tracking_code: str
    paper_id: str
    exam_id: str
    centre_id: str
    output_sha256: str
    page_count: int


class VerificationEngine:
    def __init__(self, secret: bytes, *, max_bytes: int = 25 * 1024 * 1024,
                 max_pages: int = 200, max_raster_pages: int = 3):
        self.secret = secret
        self.max_bytes, self.max_pages, self.max_raster_pages = max_bytes, max_pages, max_raster_pages
        self.detector = RasterDetector(secret)

    def analyse(self, data: bytes, candidates: list[Candidate], *, use_raster: bool = True) -> dict:
        with PDF_LOCK:
            doc = open_validated(data, self.max_bytes, self.max_pages)
            try:
                return self._analyse(doc, data, candidates, use_raster)
            finally:
                doc.close()

    def _analyse(self, doc, data: bytes, candidates: list[Candidate], use_raster: bool) -> dict:
        by_code = {c.fingerprint_code: c for c in candidates}
        by_tracking = {c.tracking_code: c for c in candidates}
        digest = sha256_hex(data)
        exact = next((c for c in candidates if c.output_sha256 == digest), None)

        meta_codes, invalid = parse_tokens(self.secret, " ".join(str(v) for v in (doc.metadata or {}).values()))
        text = "\n".join(page.get_text() for page in doc)
        text_codes, invalid_text = parse_tokens(self.secret, text)
        invalid += invalid_text
        token_codes = meta_codes | text_codes
        tracking = set(TRACKING_RE.findall(text)) | set(TRACKING_RE.findall((doc.metadata or {}).get("subject") or ""))

        pages, raster_codes = [], set()
        if use_raster and candidates:
            # A token narrows the search to the same paper, never to the single claimed centre:
            # otherwise a transplanted token could not be contradicted.
            papers = {by_code[c].paper_id for c in token_codes if c in by_code}
            pool = [c.fingerprint_code for c in candidates if not papers or c.paper_id in papers]
            n, k = doc.page_count, min(doc.page_count, self.max_raster_pages)
            indexes = sorted({round(i * (n - 1) / max(k - 1, 1)) for i in range(k)})
            for i in indexes:
                result = self.detector.detect_page(doc[i], pool)
                pages.append(result)
                if result.code:
                    raster_codes.add(result.code)

        tracking_codes = {by_tracking[t].fingerprint_code for t in tracking if t in by_tracking}
        known_tokens = token_codes & by_code.keys()
        unknown_tokens = token_codes - by_code.keys()
        strong = known_tokens | raster_codes
        sources = strong | tracking_codes | ({exact.fingerprint_code} if exact else set())

        match: Candidate | None = None
        confidence, quality, methods = 0.0, "none", []
        if len(sources) > 1 or (unknown_tokens and sources):
            outcome, quality = "conflict", "conflicting"
        elif sources:
            match = by_code[next(iter(sources))]
            code = match.fingerprint_code
            parts = []
            if code in known_tokens:
                channels = [name for name, found in (("metadata_token", meta_codes),
                                                     ("hidden_text_token", text_codes)) if code in found]
                methods += channels
                parts.append(0.75 if len(channels) == 2 else 0.70)
            if code in raster_codes:
                z = max(p.z_score for p in pages if p.code == code)
                methods.append("forensic_dot_pattern")
                parts.append(0.55 + 0.30 * min(1.0, max(0.0, z - 6) / 14))
            if code in tracking_codes:
                methods.append("printed_tracking_code")
                if not parts:
                    parts.append(0.35)
            miss = 1.0
            for p in parts:
                miss *= 1 - p
            confidence = min(0.97, 1 - miss) if parts else 0.0
            if exact:
                methods.insert(0, "exact_document_hash")
                confidence, quality, outcome = 0.99, "exact_copy", "attributed"
            elif code in raster_codes and code in known_tokens:
                quality, outcome = "strong", "attributed"
            elif code in raster_codes or code in known_tokens:
                quality, outcome = "moderate", "attributed"
            else:
                quality, outcome = "weak", "weak_lead"
        elif unknown_tokens:
            outcome = "unknown_fingerprint"
        else:
            outcome = "inconclusive"

        observations = []
        if invalid:
            observations.append("token with invalid authentication code found (forged or corrupted); ignored")
        if match and not exact:
            observations.append("file bytes differ from the issued copy")
            if match.fingerprint_code not in meta_codes:
                observations.append("metadata token missing")
            if match.fingerprint_code not in text_codes:
                observations.append("page text token missing (removed or rasterised)")
            if use_raster and match.fingerprint_code not in raster_codes:
                observations.append("dot pattern not detected")
            if doc.page_count != match.page_count:
                observations.append(f"page count {doc.page_count} differs from issued {match.page_count}")
        if outcome == "conflict":
            observations.append("evidence points to more than one source (splicing, transplanting or collusion)")

        limitations = list(BASE_LIMITATIONS)
        if doc.page_count > len(pages):
            limitations.append(f"dot pattern analysed on {len(pages)} of {doc.page_count} pages")

        return {
            "outcome": outcome,
            "detected_fingerprint": match.fingerprint_code if match else (
                next(iter(unknown_tokens)) if outcome == "unknown_fingerprint" else None),
            "fingerprint_id": match.fingerprint_id if match else None,
            "paper_id": match.paper_id if match else None,
            "exam_id": match.exam_id if match else None,
            "centre_id": match.centre_id if match else None,
            "detection_method": methods,
            "evidence_quality": quality,
            "confidence_score": round(confidence, 3),
            "confidence_method": CONFIDENCE_METHOD,
            "integrity": {"status": "unmodified" if exact else ("modified" if match else "unknown"),
                          "uploaded_sha256": digest, "observations": observations},
            "conflicting_candidates": sorted(by_code[c].fingerprint_id for c in sources) if outcome == "conflict" else [],
            "page_analysis": [vars(p) | {"code": by_code[p.code].fingerprint_id if p.code else None} for p in pages],
            "candidates_compared": len(candidates),
            "verification_timestamp": datetime.now(timezone.utc).isoformat(),
            "limitations": limitations,
        }
