import React from "react";

export default function SkillPills({ items, variant = "neutral", emptyText = "None" }) {
  if (!items || items.length === 0) {
    return <p className="muted-caption">{emptyText}</p>;
  }
  return (
    <div className="pills-wrap">
      {items.map((skill, idx) => (
        <span key={`${skill}-${idx}`} className={`pill pill-${variant}`}>
          {skill}
        </span>
      ))}
    </div>
  );
}
