import React from 'react';

/* A person's name with their colour. The colour helps to find somebody in
   the calendar; the name is always beside it, never the colour alone. */
export default function Person({ name, color, muted, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1.5 min-w-0 ${muted ? 'text-ink-muted' : 'text-ink'} ${className}`}>
      <i className="w-2.5 h-2.5 rounded-full flex-none" style={{ background: color || '#334155', opacity: muted ? 0.45 : 1 }}
         aria-hidden="true" />
      <span className="truncate">{name}</span>
    </span>
  );
}
