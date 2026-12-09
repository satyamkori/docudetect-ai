# AI Text Detection Methodology & Hybrid Feature Signals

Source ID: DOC-METHOD-01

## Overview of Detection Approaches
Modern automated AI-text detection relies on combining statistical linguistic signals with supervised neural representations:

1. **Zero-Shot Likelihood & Curvature Signals**:
   - **Perplexity**: Measures how predictable a sequence of tokens is under a reference causal language model (e.g., GPT-2). Language-model text often exhibits lower perplexity than human prose, though formal technical writing, boilerplate legal text, and non-native English can also have low perplexity.
   - **Burstiness (Sentence-Length & Structural Variance)**: Human writing tends to alternate between short, punchy sentences and longer complex clauses. Uniform sentence length and low coefficient of variation (CV) are associated with smooth autoregressive sampling, though edited AI text or outline-driven human prose can blur this boundary.
   - **Probability Curvature (DetectGPT, Mitchell et al., 2023; Binoculars, Hans et al., 2024)**: Compares log-probability under a scoring model against local perturbations or cross-model perplexity ratios.

2. **Supervised Fine-Tuned Encoders & Meta-Classifiers**:
   - Fine-tuned transformer encoders (**RoBERTa**, **DeBERTa-v3**, **DistilBERT**) capture syntactic and semantic regularities beyond surface word counts.
   - Combining encoder logits with **TF-IDF n-grams**, **Sentence-Transformer embeddings**, and **stylometric features** inside a gradient-boosted meta-classifier (**XGBoost**) improves robustness across topics when calibrated properly.

3. **Mixed Human-AI Content**:
   - Real documents frequently contain human-authored sections alongside AI-assisted paragraphs (e.g., AI-drafted introductions with human experimental sections).
   - Paragraph-level segmentation evaluates local signals independently and measures cross-paragraph variance instead of collapsing the entire document into a single unweighted average.
