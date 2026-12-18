import React, { useEffect, useState } from "react";
import { api } from "../api/client";

export default function AuthChartImage({ chartType, version, alt }) {
  const [src, setSrc] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    let createdUrl = null;
    setLoading(true);
    setError("");

    api
      .fetchChartBlobUrl(chartType, version)
      .then((blobUrl) => {
        createdUrl = blobUrl;
        if (active) {
          setSrc(blobUrl);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err.message || "Failed to load chart.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [chartType, version]);

  if (loading) {
    return <div className="chart-placeholder">Rendering chart...</div>;
  }
  if (error) {
    return <div className="alert alert-error">{error}</div>;
  }
  return <img className="chart-img" src={src} alt={alt} />;
}
