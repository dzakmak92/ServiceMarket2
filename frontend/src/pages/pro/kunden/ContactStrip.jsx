import React from 'react';
import { Mail, Phone, MapPin, MessageCircle, Plus } from 'lucide-react';
import { mapsHref } from './contact';

/**
 * Four ways to reach a customer, then "Kalkulation": the foot of a card in
 * the phone list and the head of the customer page on the phone. The washes
 * are 14 % so that the action at the end stays the strongest thing in it.
 */
export default function ContactStrip({ c, t, onEstimate, className = '' }) {
  const ways = [
    { I: Phone, label: t('phone'), href: c.phone ? `tel:${c.phone}` : undefined, cls: 'bg-green-pos/[.14] text-green-text' },
    { I: MessageCircle, label: t('contacts_message'), href: c.phone ? `sms:${c.phone}` : undefined, cls: 'bg-teal/[.14] text-teal-deep' },
    { I: Mail, label: t('email'), href: c.email ? `mailto:${c.email}` : undefined, cls: 'bg-navy/[.14] text-navy' },
    { I: MapPin, label: t('contacts_route'), href: mapsHref(c), cls: 'bg-red-warn/[.14] text-[#8f2f3b]', blank: true },
  ];
  return (
    <div className={`flex items-center gap-2 ${className}`}>
      {ways.map(({ I, label, href, cls, blank }) => (
        <a key={label} href={href} aria-disabled={!href} aria-label={label}
           target={blank ? '_blank' : undefined} rel={blank ? 'noreferrer' : undefined}
           className={`tap-44 grid h-9 w-9 shrink-0 place-items-center rounded-full ${cls}
                       ${href ? '' : 'pointer-events-none opacity-40'}`}>
          <I size={15} />
        </a>
      ))}
      <button type="button" onClick={() => onEstimate(c)} data-testid={`customer-to-estimate-${c.id}`}
              className="tap-44 ml-auto inline-flex h-9 items-center gap-1 rounded-full bg-teal/[.14] px-2.5
                         text-[12px] font-extrabold text-teal whitespace-nowrap">
        <Plus size={13} /> {t('contacts_to_estimate')}
      </button>
    </div>
  );
}
