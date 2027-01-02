import React from 'react';
import { Link } from 'react-router-dom';
import {
  AppWindow, Bell, BookOpen, Building2, ChevronRight, CreditCard, KeyRound, Paintbrush, Receipt, Shield, Users,
} from 'lucide-react';
import { Tag } from '../arbeit/ui';

export const SECTION_ICON = {
  about_me: Building2,
  services_areas: Paintbrush,
  invoice_details: Receipt,
  team: Users,
  notifications: Bell,
  plan: CreditCard,
  account: KeyRound,
  privacy: Shield,
};

/** The label key of each section in the list. */
export const SECTION_LABEL = {
  about_me: 'rse_nav_betrieb',
  services_areas: 'rse_nav_gewerk',
  invoice_details: 'rse_nav_rechnung',
  team: 'b5st_staff',
  notifications: 'rse_nav_notif',
  plan: 'rse_nav_abo',
  account: 'rse_nav_konto',
  privacy: 'rse_nav_privacy',
};

/**
 * The section list on the left (desktop). Each entry is a link to
 * /settings?tab=<key>, so the address bar always says where one is and the
 * old deep links land on the same entry. `tradePending` shows the design's
 * "Antrag" tag on Gewerk while a trade change waits for the admin.
 */
export default function SettingsNav({ t, sections, active, hrefFor, tradePending, showRechner }) {
  return (
    <nav className="rse-nav flex flex-col gap-0.5 sticky top-[156px]" aria-label={t('side_settings')}
         data-testid="rse-nav">
      {sections.map((k) => {
        const Icon = SECTION_ICON[k];
        return (
          <Link key={k} to={hrefFor(k)} replace aria-current={active === k ? 'page' : undefined}
                data-testid={`pro-settings-tab-${k}`}>
            <Icon size={18} aria-hidden="true" />
            <span className="min-w-0">{t(SECTION_LABEL[k])}</span>
            {k === 'services_areas' && tradePending && (
              <Tag tone="warn" className="ml-auto !h-5 !text-[12px]" testid="rse-nav-trade-pending">{t('rse_nav_request')}</Tag>
            )}
          </Link>
        );
      })}
      {showRechner && (
        <>
          <hr className="my-2 border-0 h-px" style={{ background: '#e6d6b8' }} />
          <Link to="/settings/anfragen-rechner" data-testid="rse-nav-rechner">
            <AppWindow size={18} aria-hidden="true" />
            <span className="min-w-0">{t('rch_settings_card_title')}</span>
            <ChevronRight size={16} className="ml-auto" aria-hidden="true" />
          </Link>
          <Link to="/settings/artikelkataloge" data-testid="rse-nav-kataloge">
            <BookOpen size={18} aria-hidden="true" />
            <span className="min-w-0">{t('b5da_title')}</span>
            <ChevronRight size={16} className="ml-auto" aria-hidden="true" />
          </Link>
        </>
      )}
    </nav>
  );
}
