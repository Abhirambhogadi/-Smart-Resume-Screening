import React from "react";

export default function EligibilityBadge({ status }) {
  if (status === "ELIGIBLE") {
    return <span className="badge badge-eligible">ELIGIBLE</span>;
  }
  if (status === "NOT ELIGIBLE") {
    return <span className="badge badge-not-eligible">NOT ELIGIBLE</span>;
  }
  return <span className="badge badge-review">NEEDS MANUAL REVIEW</span>;
}
