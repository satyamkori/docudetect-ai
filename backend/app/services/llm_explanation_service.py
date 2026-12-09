import json
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings
from app.core.logging_config import logger


SYSTEM_INSTRUCTION = """You are a senior document forensics and AI detection analyst.
You MUST follow strict epistemic rules:
1. Never invent evidence, model scores, or citations.
2. Only cite `chunk_id` values present in the provided RETRIEVED_SOURCES list.
3. Never state or imply that an AI detector score or metadata anomaly proves human or AI authorship.
4. If text_model_status or image_model_status is "unavailable", state clearly that trained classifier weights were not loaded and explain only the observable stylometric, CV signal, and metadata findings.
5. Return strictly valid JSON with keys:
   - "summary": string
   - "why_flagged": string
   - "influencing_features": array of strings
   - "supporting_evidence": array of strings
   - "what_model_cannot_determine": array of strings
   - "why_not_proof": string
   - "cited_chunk_ids": array of strings
"""


class LlmExplanationService:
    """Generates grounded, evidence-based explanations via Gemini, OpenAI, Ollama, or strict deterministic fallback."""

    def _build_prompt(
        self,
        text_result: Dict[str, Any],
        image_result: Dict[str, Any],
        forensics: Dict[str, Any],
        retrieved_chunks: List[Dict[str, Any]],
    ) -> str:
        flagged = [
            {
                "paragraph_index": p["paragraph_index"],
                "classification": p["classification"],
                "ai_probability": p["ai_probability"],
                "word_count": p["word_count"],
                "stylometrics": p["stylometrics_json"],
            }
            for p in text_result.get("paragraphs", [])[:12]
        ]
        evidence_payload = {
            "text_model_status": text_result.get("model_status"),
            "text_overall_label": text_result.get("overall_label"),
            "text_calibrated_ai_prob": text_result.get("calibrated_ai_prob"),
            "text_uncertainty_band": text_result.get("uncertainty_band"),
            "text_summary": text_result.get("summary"),
            "sample_paragraphs": flagged,
            "image_model_status": image_result.get("model_status"),
            "image_summary": image_result.get("summary"),
            "forensics_inferred_observations": forensics.get("inferred_observations", []),
            "retrieved_sources": [
                {
                    "chunk_id": c["chunk_id"],
                    "source_title": c["source_title"],
                    "excerpt": c["content"],
                }
                for c in retrieved_chunks
            ],
        }
        return (
            "Analyze the following forensic evidence and retrieved research sources. "
            "Produce a calibrated, non-accusatory JSON explanation grounded exclusively in these facts:\n\n"
            + json.dumps(evidence_payload, indent=2)
        )

    def _call_gemini(self, prompt: str) -> Optional[Dict[str, Any]]:
        if not settings.GEMINI_API_KEY:
            return None
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            return json.loads(response.text)
        except Exception as exc:
            logger.warning("Gemini explanation call failed: %s", exc)
            return None

    def _call_openai(self, prompt: str) -> Optional[Dict[str, Any]]:
        if not settings.OPENAI_API_KEY:
            return None
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": settings.OPENAI_MODEL,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTION},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(content)
        except Exception as exc:
            logger.warning("OpenAI explanation call failed: %s", exc)
            return None

    def _call_ollama(self, prompt: str) -> Optional[Dict[str, Any]]:
        try:
            resp = httpx.post(
                f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": SYSTEM_INSTRUCTION},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            return json.loads(resp.json()["message"]["content"])
        except Exception as exc:
            logger.warning("Ollama explanation call failed: %s", exc)
            return None

    def _deterministic_fallback(
        self,
        text_result: Dict[str, Any],
        image_result: Dict[str, Any],
        forensics: Dict[str, Any],
        retrieved_chunks: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        t_status = text_result.get("model_status")
        i_status = image_result.get("model_status")
        t_sum = text_result.get("summary", {})
        paras = text_result.get("paragraphs", [])

        influencing: List[str] = []
        if paras:
            cvs = [p["stylometrics_json"].get("sentence_len_cv", 0.0) for p in paras]
            ttrs = [p["stylometrics_json"].get("type_token_ratio", 0.0) for p in paras]
            influencing.append(
                f"Observed sentence-length burstiness (CV) across {len(paras)} paragraph(s) ranged from "
                f"{min(cvs):.2f} to {max(cvs):.2f} (mean {sum(cvs)/len(cvs):.2f})."
            )
            influencing.append(
                f"Observed type-token lexical diversity ranged from {min(ttrs):.2f} to {max(ttrs):.2f}."
            )
        if forensics.get("inferred_observations"):
            influencing.append(
                f"Container forensics noted {len(forensics['inferred_observations'])} observable structural/metadata item(s)."
            )

        if t_status == "calibrated_model_ready":
            flagged_paras = [p["paragraph_index"] + 1 for p in paras if p["classification"] == "ai_associated"]
            why_flagged = (
                f"Calibrated text ensemble classified the document as '{text_result.get('overall_label')}' "
                f"(weighted signal {text_result.get('calibrated_ai_prob')}). "
                + (
                    f"Paragraph(s) {flagged_paras} exceeded the 0.70 AI-associated signal threshold."
                    if flagged_paras
                    else "No individual paragraph exceeded the 0.70 AI-associated threshold."
                )
            )
        else:
            why_flagged = (
                "No paragraphs were classified as AI-written because trained text detector weights are unavailable in this runtime. "
                "Only deterministic stylometric features (sentence burstiness, lexical diversity, discourse markers) were computed."
            )

        supporting = [
            f"Text summary: {t_sum.get('total_paragraphs', 0)} paragraphs, {t_sum.get('total_words', 0)} words.",
            f"Image pipeline status: {i_status} ({image_result.get('summary', {}).get('total_images', 0)} image(s) inspected).",
        ]
        for c in retrieved_chunks[:3]:
            supporting.append(f"[{c['chunk_id']}] {c['source_title']}: {c['content'][:220]}...")

        cannot_determine = [
            "Whether any passage was drafted by a specific LLM vs edited by a human or grammar assistant.",
            "Authorship intent, intellectual ownership, or whether a non-native writer's formal prose triggered stylometric regularity.",
            "Origin of images if they were recompressed, resized, or produced by generators outside training coverage.",
        ]

        return {
            "llm_status": "unavailable_grounded_fallback",
            "llm_provider": settings.LLM_PROVIDER,
            "summary": (
                f"Forensic inspection completed for {t_sum.get('total_paragraphs', 0)} text paragraph(s) and "
                f"{image_result.get('summary', {}).get('total_images', 0)} image(s). "
                f"Text detector status: {t_status}; Image detector status: {i_status}."
            ),
            "why_flagged": why_flagged,
            "influencing_features": influencing,
            "supporting_evidence": supporting,
            "what_model_cannot_determine": cannot_determine,
            "why_not_proof": (
                "Automated AI text and image detectors measure statistical similarity to training distributions and can produce "
                "false positives (including on non-native English or templated prose) and false negatives (on edited or unseen-generator outputs). "
                "Results must be treated as decision-support signals alongside human review, never as proof of authorship."
            ),
            "cited_chunk_ids": [c["chunk_id"] for c in retrieved_chunks],
            "retrieved_sources": retrieved_chunks,
        }

    def generate_explanation(
        self,
        text_result: Dict[str, Any],
        image_result: Dict[str, Any],
        forensics: Dict[str, Any],
        retrieved_bundle: Dict[str, Any],
    ) -> Dict[str, Any]:
        chunks = retrieved_bundle.get("chunks", [])
        prompt = self._build_prompt(text_result, image_result, forensics, chunks)

        provider = settings.LLM_PROVIDER.lower()
        parsed: Optional[Dict[str, Any]] = None
        if provider == "gemini":
            parsed = self._call_gemini(prompt)
        elif provider == "openai":
            parsed = self._call_openai(prompt)
        elif provider == "ollama":
            parsed = self._call_ollama(prompt)

        if not parsed:
            fallback = self._deterministic_fallback(text_result, image_result, forensics, chunks)
            fallback["retrieval_backend"] = retrieved_bundle.get("retrieval_backend")
            return fallback

        # Strictly filter cited_chunk_ids to retrieved chunks so LLM cannot hallucinate citations
        valid_ids = {c["chunk_id"] for c in chunks}
        cited = [cid for cid in parsed.get("cited_chunk_ids", []) if cid in valid_ids]
        if not cited:
            cited = [c["chunk_id"] for c in chunks]

        return {
            "llm_status": "generated",
            "llm_provider": provider,
            "retrieval_backend": retrieved_bundle.get("retrieval_backend"),
            "summary": str(parsed.get("summary", "")),
            "why_flagged": str(parsed.get("why_flagged", "")),
            "influencing_features": [str(x) for x in parsed.get("influencing_features", [])],
            "supporting_evidence": [str(x) for x in parsed.get("supporting_evidence", [])],
            "what_model_cannot_determine": [str(x) for x in parsed.get("what_model_cannot_determine", [])],
            "why_not_proof": str(parsed.get("why_not_proof", "")),
            "cited_chunk_ids": cited,
            "retrieved_sources": chunks,
        }


llm_explanation_service = LlmExplanationService()
