# Known Limitations, False Positives, and Bias in AI Text Detectors

Source ID: DOC-LIMIT-02

## Why Detector Scores Are Never Proof of Authorship
Academic evaluations consistently demonstrate that automated AI detectors are probabilistic indicators with non-trivial error rates:

1. **Bias Against Non-Native English Writers (Liang et al., 2023)**:
   - Empirical studies showed multiple commercial and open detectors misclassify TOEFL essays written by non-native English speakers at substantially higher false-positive rates than native-speaker essays because both share lower lexical diversity and lower perplexity.

2. **Short-Text Unreliability**:
   - Paragraphs under 40–50 words contain insufficient statistical signal for reliable classification. Uncertainty intervals must widen sharply on short passages, headings, lists, or abstracts.

3. **Adversarial & Benign Editing (Sadasivan et al., 2023)**:
   - Light human editing, grammar-checking tools, translation, or automated paraphrasing significantly alters surface token distributions and reduces detector recall.
   - Conversely, heavily templated human documents (business memos, standard disclosures, boilerplate abstracts) can trigger elevated AI-associated scores.

4. **Domain & Generator Shift**:
   - Detectors trained on one set of generators (e.g., GPT-3.5) often experience degraded calibration on newer or unseen model families, or on specialized domains (source code, poetry, clinical notes).

## Operational Guidance
- Never take disciplinary, academic, or legal action solely from an automated detector output.
- Always treat flagged passages as prompts for human review, version-history inspection, or author discussion.
