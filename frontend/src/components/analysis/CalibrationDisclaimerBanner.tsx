import { AlertTriangle } from "lucide-react";

interface Props {
  textModelStatus: string;
  imageModelStatus: string;
}

export function CalibrationDisclaimerBanner({ textModelStatus, imageModelStatus }: Props) {
  const anyUnavailable = textModelStatus === "unavailable" || imageModelStatus === "unavailable";

  return (
    <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-900 dark:text-amber-200">
      <div className="flex items-start gap-3">
        <AlertTriangle className="h-5 w-5 shrink-0 text-amber-500 mt-0.5" />
        <div className="space-y-1">
          <p className="font-semibold">
            Calibration &amp; Authorship Notice — Probabilistic Signals Are Not Proof
          </p>
          <p className="text-xs leading-relaxed opacity-90">
            Automated detectors identify statistical patterns associated with synthetic or human text/imagery;
            false positives (including on non-native English or templated prose) and false negatives occur.
            Observable container metadata is separated from inferred conclusions.
            {anyUnavailable && (
              <>
                {" "}
                <strong>Active Model Notice:</strong>{" "}
                {textModelStatus === "unavailable" && "Text ML weights are not loaded (stylometrics-only mode). "}
                {imageModelStatus === "unavailable" && "Image ML weights are not loaded (CV signal forensics-only mode). "}
                No fabricated AI probabilities are displayed.
              </>
            )}
          </p>
        </div>
      </div>
    </div>
  );
}
