import React from "react";

export default function PageBanner({ title, subtitle }) {
  return (
    <div className="page-banner">
      <h1>{title}</h1>
      <p>{subtitle}</p>
    </div>
  );
}
