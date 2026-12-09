# AI-Generated Image Forensics & Unseen-Generator Generalization

Source ID: DOC-IMAGE-04

## Observable Visual & Signal Forensics
Computer vision forensics inspects both learned visual features and deterministic signal statistics:

1. **Error Level Analysis (ELA)**:
   - Re-saves an image at a known JPEG quality (e.g., Q=90) and measures pixel-level compression residual differences. Localized anomalies can indicate spliced edits, though uniform residuals occur in both clean photographs and clean synthetic PNGs.
2. **Frequency-Domain (2D FFT) Spectrum**:
   - Early GANs and certain diffusion upsamplers leave characteristic high-frequency periodic peaks or radial roll-off differences (Corvi et al., 2023). Modern latent diffusion models and post-processing blur can suppress these traces.
3. **Noise Floor & Color-Channel Correlation**:
   - Camera sensor pipelines (demosaicing / PRNU) create specific local noise residuals and inter-channel correlations, whereas synthetic images may exhibit smoother micro-textures.

## Deep Learning Classifiers & Limitations
- Fine-tuned backbones (**EfficientNet**, **Vision Transformer / ViT**, **ResNet CNN**) achieve strong in-distribution accuracy when trained with realistic augmentations (random JPEG recompression, cropping, resizing).
- **Critical Limitation (Ojha et al., 2023; Corvi et al., 2023)**: Classifiers trained only on specific generators (e.g., Stable Diffusion v1.5 or Midjourney v5) frequently drop in accuracy on **unseen generators**, heavily recompressed social-media uploads, or scanned-then-printed images.
- Image detection results must therefore be communicated with explicit generator-generalization caveats and never presented as infallible proof.
