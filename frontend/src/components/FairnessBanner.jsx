import React from "react";

export default function FairnessBanner() {
  return (
    <div className="fairness-banner">
      <strong>Human-in-the-Loop &amp; Fairness Guardrail:</strong> Similarity scores and ML
      predictions are decision-support indicators only. No candidate is automatically rejected based
      solely on AI scores; recruiters review and finalize all decisions on{" "}
      <em>Candidate Profile</em>.
    </div>
  );
}
