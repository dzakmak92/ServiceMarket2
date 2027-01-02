import React from 'react';
import { ChevronDown } from 'lucide-react';
import { useLang } from '../../contexts/LangContext';
import Footer from '../../components/Footer';

/**
 * Shared layout for static legal pages.
 * Long-form prose, narrow column, sticky table of contents on the side at lg+.
 */
export default function LegalPageLayout({ title, version, lastUpdated, children, toc = [] }) {
  const { t, lang } = useLang();
  return (
    <div className="min-h-screen bg-cream flex flex-col" data-testid="legal-page-layout">
      <div className="flex-1">
        <div className="page-container py-10 max-w-6xl">
          <header className="mb-8">
            <h1 className="text-3xl sm:text-4xl font-headings font-bold text-ink">{title}</h1>
            <p className="text-xs text-ink-muted mt-2 font-mono">
              {t('legal_version')} {version} · {t('legal_updated')}{' '}
              {/* Formatted for the reader, not written out in English. The date
                  read "28 February 2026" under a Turkish heading, which is the
                  same half-translated seam the rest of this work removed. */}
              {new Date(lastUpdated).toLocaleDateString(lang, {
                year: 'numeric', month: 'long', day: 'numeric',
              })}
            </p>
          </header>

          {toc.length > 0 && (
            <details className="lg:hidden mb-5 rounded-[14px] border border-sm-border bg-paper" data-testid="legal-toc-phone">
              <summary className="min-h-[48px] px-4 flex items-center justify-between font-semibold text-ink cursor-pointer list-none">
                {t('legal_contents')} <ChevronDown size={18} className="text-ink-muted" aria-hidden="true" />
              </summary>
              <nav aria-label={t('legal_toc')} className="px-4 pb-2 border-t border-sm-border">
                {toc.map((item) => (
                  <a key={item.id} href={`#${item.id}`} onClick={(e) => { e.currentTarget.closest('details').open = false; }}
                     className="flex items-center min-h-[44px] py-1.5 text-[14px] leading-5 text-teal border-b border-sm-border last:border-b-0">
                    {item.label}
                  </a>
                ))}
              </nav>
            </details>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-[1fr_220px] gap-8">
            {/* Main content */}
            <article className="card-lg legal-prose max-w-none">
              {children}
            </article>

            {/* TOC */}
            {toc.length > 0 && (
              <nav className="hidden lg:block sticky top-24 self-start text-xs space-y-1.5" aria-label={t('legal_toc')}>
                <p className="font-semibold uppercase tracking-wider text-ink-muted mb-2">{t('legal_contents')}</p>
                {toc.map((item) => (
                  <a
                    key={item.id}
                    href={`#${item.id}`}
                    className="block text-ink-muted hover:text-teal transition-colors leading-snug"
                  >
                    {item.label}
                  </a>
                ))}
              </nav>
            )}
          </div>
        </div>
      </div>
      <Footer />
    </div>
  );
}
